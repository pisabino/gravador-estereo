"""Testes da 6.0: gravação em partes, volume, SHA-256, juntar retorno, correção de ticket,
prazo de guarda (LGPD), recuperação, ticket copiado e reunião aberta.

Uso: python teste_melhorias.py <pasta do código>
"""
import csv
import datetime
import os
import shutil
import sys
import tempfile
import wave

sys.path.insert(0, sys.argv[1])
os.environ["APPDATA"] = tempfile.mkdtemp()
os.environ["USERNAME"] = "teste"
import numpy as np  # noqa: E402

from g55 import audio, config, recuperacao, registro, sistema  # noqa: E402

ok = True


def confere(nome, cond, detalhe=""):
    global ok
    ok &= bool(cond)
    print(("OK   " if cond else "FALHA"), nome, detalhe)


def wav(caminho, x, taxa=48000, canais=2):
    with wave.open(caminho, "wb") as w:
        w.setnchannels(canais)
        w.setsampwidth(2)
        w.setframerate(taxa)
        dados = np.repeat(x.astype(np.int16)[:, None], canais, axis=1).ravel()
        w.writeframes(dados.tobytes())


def voz(seg, taxa=48000, amp=2000, freq=220):
    t = np.arange(int(seg * taxa)) / taxa
    return (amp * np.sin(2 * np.pi * freq * t) * (0.6 + 0.4 * np.sin(2 * np.pi * 3 * t))).astype(np.float32)


cfg = config.carregar()
cfg["pasta"] = tempfile.mkdtemp()
cfg["limpar_vazamento"] = False


def gravacao(seg_partes, inicio):
    pasta = recuperacao.criar_pasta(inicio, "automático")
    for i, seg in enumerate(seg_partes, 1):
        suf = "" if i == 1 else f"_{i}"
        wav(os.path.join(pasta, f"_bruto_analista{suf}.wav"), voz(seg, amp=900))
        wav(os.path.join(pasta, f"_bruto_cliente{suf}.wav"), voz(seg, amp=300, freq=330))
    return pasta


# 1) gravação em duas partes (headset trocado no meio), volume ajustado, SHA-256 no CSV
ini = datetime.datetime(2026, 12, 7, 10, 0, 0)
pasta = gravacao([4, 3], ini)
arq, avisos = audio.finalizar_gravacao(pasta, cfg, "12345", ini, ini + datetime.timedelta(seconds=7), {}, "automático")
linhas = registro.ler(cfg)
confere("MP3 salvo com o ticket", arq and arq.endswith("07-12 10h00 - Ticket 12345.mp3"), arq)
confere("duas partes emendadas (7 s)", linhas[0]["Duração"] == "00:07", linhas[0]["Duração"])
confere("SHA-256 no registro confere com o arquivo", linhas[0]["SHA-256"] == registro.hash_arquivo(arq))
confere("volume ajustado anotado", "Volume ajustado" in linhas[0]["Observações"], linhas[0]["Observações"])
confere("pasta de trabalho apagada", not os.path.exists(pasta))

# 2) juntar retorno: a segunda gravação emenda na primeira
ini2 = ini + datetime.timedelta(seconds=40)
pasta = gravacao([5], ini2)
meta = recuperacao.ler_recente()
arq2, _ = audio.finalizar_gravacao(pasta, cfg, "", ini2, ini2 + datetime.timedelta(seconds=5), {}, "automático",
                                   juntar_com=meta)
linhas = registro.ler(cfg)
confere("retorno juntado no mesmo arquivo", arq2 == arq and len(linhas) == 1, arq2)
confere("duração soma as duas (7 + 1 + 5 s)", linhas[0]["Duração"] == "00:13", linhas[0]["Duração"])
confere("ticket herdado da anterior", linhas[0]["Ticket"] == "12345")
confere("observação do retorno", "Inclui o retorno das 10:00" in linhas[0]["Observações"])

# 3) correção de ticket: renomeia, ajusta etiquetas e o CSV
novo = registro.corrigir_ticket(cfg, arq2, "12346")
linhas = registro.ler(cfg)
confere("arquivo renomeado", novo.endswith("07-12 10h00 - Ticket 12346.mp3") and not os.path.exists(arq2), novo)
confere("CSV atualizado", linhas[0]["Ticket"] == "12346" and "antes: 12345" in linhas[0]["Observações"])
confere("hash atualizado", linhas[0]["SHA-256"] == registro.hash_arquivo(novo))
from mutagen.id3 import ID3  # noqa: E402
confere("etiquetas do MP3", str(ID3(novo)["TPE1"]) == "Ticket 12346"
        and "ticket 12346" in str(ID3(novo).getall("COMM")[0]))
hoje = registro.do_periodo(cfg, 1, hoje=datetime.date(2026, 12, 7))
confere("lista do dia", len(hoje) == 1 and hoje[0]["Ticket"] == "12346")

# 4) CSV antigo (9 colunas) é convertido sem perder linhas
cfg2 = dict(cfg, pasta=tempfile.mkdtemp())
with open(registro.caminho_csv(cfg2), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f, delimiter=";")
    w.writerow(registro.COLUNAS[:-1])
    w.writerow(["1234", "01/09/2026", "09:00:00", "09:05:00", "05:00", "teste", "manual", "x.mp3", ""])
registro.acrescentar(cfg2, {"Ticket": "5678", "Arquivo": "y.mp3"})
with open(registro.caminho_csv(cfg2), encoding="utf-8-sig") as f:
    cab = f.readline().strip().split(";")
confere("CSV antigo convertido", cab == registro.COLUNAS and len(registro.ler(cfg2)) == 2)

# 5) prazo de guarda (LGPD)
cfg3 = dict(cfg, pasta=tempfile.mkdtemp())
for nome_pasta, nome in (("2026-08 Agosto", "15-08 09h00 - Ticket 1"), ("2026-11 Novembro", "20-11 09h00 - Ticket 2")):
    os.makedirs(os.path.join(cfg3["pasta"], nome_pasta))
    open(os.path.join(cfg3["pasta"], nome_pasta, nome + ".mp3"), "wb").write(b"x" * 2048)
    registro.acrescentar(cfg3, {"Ticket": nome[-1], "Arquivo": os.path.join(nome_pasta, nome + ".mp3")})
venc = registro.vencidas(cfg3, 90, hoje=datetime.date(2026, 12, 7))
confere("só a de 15/08 passou de 90 dias", len(venc) == 1 and venc[0][1] == datetime.date(2026, 8, 15))
feitas, total, erros = registro.excluir(cfg3, venc, 90)
confere("excluída e anotada no CSV", feitas == 1 and not erros
        and "excluído" in registro.ler(cfg3)[0]["Observações"])
confere("pasta do mês vazia removida", not os.path.exists(os.path.join(cfg3["pasta"], "2026-08 Agosto")))

# 6) recuperação: WAV que não foi fechado (cabeçalho com tamanho 0)
ini3 = datetime.datetime(2026, 12, 7, 11, 0, 0)
pasta = gravacao([3], ini3)
recuperacao.atualizar_ticket(pasta, "777777")
for papel in ("analista", "cliente"):
    c = os.path.join(pasta, f"_bruto_{papel}.wav")
    with open(c, "r+b") as f:  # simula queda: o wave só grava o tamanho ao fechar
        f.seek(4)
        f.write((36).to_bytes(4, "little"))
        f.seek(40)
        f.write((0).to_bytes(4, "little"))
achadas = [a for a in recuperacao.interrompidas() if a["pasta"] == pasta]
confere("gravação interrompida encontrada", len(achadas) == 1 and achadas[0]["info"]["ticket"] == "777777")
confere("cabeçalho consertado", recuperacao.preparar_para_recuperar(pasta))
arq3, _ = audio.finalizar_gravacao(pasta, cfg, "777777", ini3, achadas[0]["fim"], {}, "recuperada")
confere("gravação recuperada salva (3 s)", arq3 and registro.ler(cfg)[-1]["Duração"] == "00:03", arq3)

# 7) pré-gravação: trechos alinhados pelo fim
from collections import deque  # noqa: E402
bufs = {"analista": {"nome": "m", "canais": 1, "taxa": 48000, "partes": deque([b"\0" * 96000 * 5]), "bytes": 480000},
        "cliente": {"nome": "s", "canais": 2, "taxa": 48000, "partes": deque([b"\0" * 192000 * 3]), "bytes": 576000}}
pre = audio.alinhar_pre(bufs)
confere("pré-gravação alinhada em 3 s", len(pre["analista"]["dados"]) == 96000 * 3
        and len(pre["cliente"]["dados"]) == 192000 * 3)

# 8) volume: ganho limitado e sem estouro; passa-alta tira o DC
x = voz(3, 16000, amp=400) + 0
y, g = audio.normalizar(audio.passa_alta(x + 3000))
confere("passa-alta tira o deslocamento", abs(float(audio.passa_alta(x + 3000)[2000:-2000].mean())) < 30)
confere("voz baixa ganha volume (limite +20 dB)", 12 <= g <= 20.1, f"{g} dB")
# voz de telefone baixa com chiado de fundo: o ganho para antes de o chiado passar de 450 de RMS
rng = np.random.default_rng(1)
fala = np.concatenate([voz(1, 16000, amp=300), rng.normal(0, 60, 16000).astype(np.float32)] * 3)
yr, gr = audio.normalizar(fala)
ruido_depois = float(np.sqrt((yr[16000:32000] ** 2).mean()))
confere("chiado não vira barulho (teto pelo ruído)", gr < 20 and ruido_depois <= 470,
        f"{gr} dB, chiado {ruido_depois:.0f}")
_, g3 = audio.normalizar(voz(3, 16000, amp=50))
confere("ruído de fundo não é amplificado", g3 == 0.0, f"{g3} dB")
z, g2 = audio.normalizar(voz(3, 16000, amp=30000))
confere("sem estouro", float(np.abs(z).max()) <= 32000, f"pico {np.abs(z).max():.0f}")

# 9) ticket copiado
casos = {"12345": "12345", " #12345 ": "12345", "Ticket 12345 - Boleto": "12345",
         "https://tickets.exemplo.com/Ticket/Edit/12345": "12345", "12": None, "texto qualquer": None,
         "Telefone 11 99999-0000": None}
confere("ticket copiado", all(registro.extrair_ticket(k) == v for k, v in casos.items()),
        {k: registro.extrair_ticket(k) for k in casos})

# 10) reunião aberta
titulos = ["Meet - abc-defg-hij - Google Chrome", "Reunião com Ana | Microsoft Teams", "Zoom Meeting",
           "Chat | Microsoft Teams", "Softphone - Google Chrome", "Planilha.xlsx - Excel"]
achou = [t for t in titulos if sistema.reuniao_aberta([t])]
confere("reuniões reconhecidas", achou == titulos[:3], achou)
confere("palavra extra", sistema.reuniao_aberta(["Webex - Sala 3"], ["webex"]) == "Webex - Sala 3")

# arquivo preso por outro programa (player): erro claro e nada muda no CSV
alvo = [l for l in registro.ler(cfg) if l["Arquivo"].endswith(".mp3")][-1]
caminho_alvo = os.path.join(cfg["pasta"], alvo["Arquivo"])
original_replace = os.replace
def preso(*a, **k):
    raise PermissionError(13, "O arquivo já está sendo usado por outro processo")
os.replace = preso
try:
    registro.corrigir_ticket(cfg, caminho_alvo, "888888")
    preso_ok = False
except OSError as e:
    preso_ok = "aberto em outro programa" in registro.motivo_erro(e)
finally:
    os.replace = original_replace
confere("arquivo preso: mensagem clara", preso_ok)
confere("arquivo preso: CSV sem mudança", any(l["Arquivo"] == alvo["Arquivo"] for l in registro.ler(cfg)))

# exclusão pelo usuário: anotação própria
feitas, _t, erros = registro.excluir(cfg, [(caminho_alvo, None, os.path.getsize(caminho_alvo))],
                                     nota="Áudio excluído pelo usuário em 08/12/2026.")
linha = next(l for l in registro.ler(cfg) if l["Arquivo"] == alvo["Arquivo"])
confere("exclusão pelo usuário", feitas == 1 and not os.path.exists(caminho_alvo)
        and "excluído pelo usuário" in linha["Observações"], erros)

# gravação sem áudio (parada logo ao iniciar): descarta sem erro e sem linha no CSV
n_antes = len(registro.ler(cfg))
pasta = recuperacao.criar_pasta(datetime.datetime(2026, 12, 7, 12, 0, 0), "manual")
wav(os.path.join(pasta, "_bruto_analista.wav"), np.zeros(0, dtype=np.float32))
wav(os.path.join(pasta, "_bruto_cliente.wav"), np.zeros(0, dtype=np.float32))
arq_v, av_v = audio.finalizar_gravacao(pasta, cfg, "", datetime.datetime(2026, 12, 7, 12, 0, 0),
                                       datetime.datetime(2026, 12, 7, 12, 0, 0), {}, "manual")
confere("gravação vazia descartada sem erro", arq_v is None and "sem áudio" in av_v[0], av_v)
confere("gravação vazia fora do CSV", len(registro.ler(cfg)) == n_antes)

shutil.rmtree(os.environ["APPDATA"], ignore_errors=True)
print("TUDO OK" if ok else "HÁ FALHAS")
sys.exit(0 if ok else 1)
