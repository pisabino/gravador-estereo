"""Gravações interrompidas (queda do programa, Windows reiniciado) e a última gravação processada.

Cada gravação em andamento fica numa pasta própria em %APPDATA%\\GravadorEstereo\\em_andamento,
com um info.json (início, origem, ticket digitado). Se o programa fechar no meio, a pasta
continua lá e é oferecida para recuperação na próxima abertura.
"""
import datetime
import glob
import json
import os
import shutil
import tempfile
import time

from . import config


def criar_pasta(inicio, origem):
    os.makedirs(config.PASTA_ANDAMENTO, exist_ok=True)
    pasta = tempfile.mkdtemp(prefix=f"{inicio:%Y%m%d-%H%M%S}_", dir=config.PASTA_ANDAMENTO)
    salvar_info(pasta, {"inicio": inicio.isoformat(timespec="seconds"), "origem": origem, "ticket": "",
                        "pid": os.getpid()})
    return pasta


def salvar_info(pasta, info):
    try:
        caminho = os.path.join(pasta, "info.json")
        tmp = caminho + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(info, f, ensure_ascii=False)
        os.replace(tmp, caminho)
    except OSError:
        pass


def ler_info(pasta):
    try:
        with open(os.path.join(pasta, "info.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def atualizar_ticket(pasta, ticket):
    info = ler_info(pasta)
    if info.get("ticket") != ticket:
        info["ticket"] = ticket
        salvar_info(pasta, info)


def consertar_wav(caminho):
    """Corrige o cabeçalho de um WAV que não foi fechado (o tamanho fica 0 até o fechamento)."""
    try:
        with open(caminho, "r+b") as f:
            f.seek(0, 2)
            tamanho = f.tell()
            if tamanho < 44:
                return False
            f.seek(0)
            cab = f.read(44)
            if cab[:4] != b"RIFF" or cab[8:12] != b"WAVE" or cab[36:40] != b"data":
                return False
            canais = int.from_bytes(cab[22:24], "little")
            largura = int.from_bytes(cab[34:36], "little") // 8
            quadro = max(1, canais * largura)
            dados = tamanho - 44
            dados -= dados % quadro
            f.seek(4)
            f.write((36 + dados).to_bytes(4, "little"))
            f.seek(40)
            f.write(dados.to_bytes(4, "little"))
            f.truncate(44 + dados)
        return dados > 0
    except OSError:
        return False


def _duracao_wav(caminho):
    try:
        with open(caminho, "rb") as f:
            cab = f.read(44)
        taxa = int.from_bytes(cab[24:28], "little")
        canais = int.from_bytes(cab[22:24], "little")
        largura = int.from_bytes(cab[34:36], "little") // 8
        return (os.path.getsize(caminho) - 44) / max(1, taxa * canais * largura)
    except (OSError, ValueError):
        return 0


def interrompidas(ativa=None):
    """Pastas de gravações que não foram salvas. Retorna [dict(pasta, inicio, fim, duracao, info)]."""
    candidatas = glob.glob(os.path.join(config.PASTA_ANDAMENTO, "*"))
    # versões anteriores à 6.0 gravavam na pasta temporária do Windows
    candidatas += glob.glob(os.path.join(tempfile.gettempdir(), "gravador_estereo_*"))
    saida = []
    for pasta in candidatas:
        if not os.path.isdir(pasta) or (ativa and os.path.normcase(pasta) == os.path.normcase(ativa)):
            continue
        brutos = sorted(glob.glob(os.path.join(pasta, "_bruto_analista*.wav")))
        if not brutos:
            shutil.rmtree(pasta, ignore_errors=True)  # pasta vazia: nada a recuperar
            continue
        info = ler_info(pasta)
        try:
            inicio = datetime.datetime.fromisoformat(info["inicio"])
        except (KeyError, ValueError):
            inicio = datetime.datetime.fromtimestamp(os.path.getctime(pasta))
        fim = datetime.datetime.fromtimestamp(max(os.path.getmtime(b) for b in brutos))
        duracao = sum(_duracao_wav(b) for b in brutos)
        saida.append({"pasta": pasta, "inicio": inicio, "fim": fim, "duracao": duracao, "info": info})
    saida.sort(key=lambda x: x["inicio"])
    return saida


def preparar_para_recuperar(pasta):
    """Conserta os WAVs da pasta. Retorna True se há áudio aproveitável."""
    ok = False
    for wav in glob.glob(os.path.join(pasta, "_bruto_*.wav")):
        ok = consertar_wav(wav) or ok
    return ok


# ------------------------------------------------------------------ última gravação (juntar retorno)
def guardar_recente(analista, cliente, meta, taxa):
    """Guarda as faixas já processadas da última gravação por alguns minutos."""
    import wave

    import numpy as np
    os.makedirs(config.PASTA_RECENTE, exist_ok=True)
    for nome, faixa in (("analista", analista), ("cliente", cliente)):
        with wave.open(os.path.join(config.PASTA_RECENTE, f"{nome}.wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(taxa)
            w.writeframes(np.clip(np.round(faixa), -32768, 32767).astype(np.int16).tobytes())
    meta = dict(meta, guardado=time.time())
    with open(os.path.join(config.PASTA_RECENTE, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False)


def ler_recente():
    try:
        with open(os.path.join(config.PASTA_RECENTE, "meta.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def limpar_recente(minutos=10, forcar=False):
    """Apaga a última gravação processada depois de alguns minutos (ou na hora)."""
    meta = ler_recente()
    if meta is None and not os.path.isdir(config.PASTA_RECENTE):
        return
    if forcar or meta is None or time.time() - meta.get("guardado", 0) > minutos * 60:
        shutil.rmtree(config.PASTA_RECENTE, ignore_errors=True)
