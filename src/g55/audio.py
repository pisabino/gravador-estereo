"""Captura, monitor de nível, separação das vozes e gravação do MP3."""
import csv
import datetime
import os
import queue
import shutil
import threading
import time
import wave

import numpy as np

try:
    import pyaudiowpatch as pyaudio  # PyAudio com suporte a loopback WASAPI
except ImportError:  # permite testar fora do Windows
    pyaudio = None

TAXA_SAIDA = 16000          # suficiente para voz de telefonia
LIMIAR_SILENCIO = 300       # pico int16 abaixo disso = faixa sem áudio útil
LIMIAR_VOZ = 1000           # pico int16 a partir do qual consideramos que há fala/som
MESES = ("", "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho",
         "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro")


# --------------------------------------------------------------------------- #
# Dispositivos
# --------------------------------------------------------------------------- #
def listar_dispositivos_wasapi(pa):
    wasapi = pa.get_host_api_info_by_type(pyaudio.paWASAPI)
    devs = []
    for i in range(pa.get_device_count()):
        d = pa.get_device_info_by_index(i)
        if d["hostApi"] == wasapi["index"]:
            devs.append(d)
    return wasapi, devs



def listar_microfones_e_saidas():
    """Nomes dos microfones e das saídas WASAPI. Retorna (mics, saidas, padrao_mic, padrao_saida)."""
    if pyaudio is None:
        return [], [], "", ""
    pa = pyaudio.PyAudio()
    try:
        wasapi, devs = listar_dispositivos_wasapi(pa)
        mics = [d["name"] for d in devs if d["maxInputChannels"] > 0 and not d.get("isLoopbackDevice")]
        saidas = [d["name"] for d in devs if d["maxOutputChannels"] > 0 and not d.get("isLoopbackDevice")]
        pm = pa.get_device_info_by_index(wasapi["defaultInputDevice"])["name"] if wasapi["defaultInputDevice"] >= 0 else ""
        ps = pa.get_device_info_by_index(wasapi["defaultOutputDevice"])["name"] if wasapi["defaultOutputDevice"] >= 0 else ""
        return mics, saidas, pm, ps
    finally:
        pa.terminate()


def _escolher(devs, nome, entrada):
    """Acha o dispositivo pelo nome exato; se não houver, por parte do nome."""
    chave = "maxInputChannels" if entrada else "maxOutputChannels"
    candidatos = [d for d in devs if d[chave] > 0 and not d.get("isLoopbackDevice")]
    for d in candidatos:
        if d["name"] == nome:
            return d
    for d in candidatos:
        if nome.lower() in d["name"].lower():
            return d
    return None


def encontrar_dispositivos(pa, nome_mic="", nome_saida=""):
    wasapi, devs = listar_dispositivos_wasapi(pa)
    saida = _escolher(devs, nome_saida, False) if nome_saida else None
    if saida is None:
        if nome_saida:
            raise RuntimeError(f"A saída '{nome_saida}' não está conectada. Confira o headset ou "
                               "escolha outra em Configurar.")
        saida = pa.get_device_info_by_index(wasapi["defaultOutputDevice"])
    loopback = None
    for lb in pa.get_loopback_device_info_generator():
        if saida["name"] in lb["name"]:
            loopback = lb
            break
    if loopback is None:
        raise RuntimeError(f"Não consegui capturar o som da saída '{saida['name']}'.")
    mic = _escolher(devs, nome_mic, True) if nome_mic else None
    if mic is None:
        if nome_mic:
            raise RuntimeError(f"O microfone '{nome_mic}' não está conectado. Confira o headset ou "
                               "escolha outro em Configurar.")
        mic = pa.get_device_info_by_index(wasapi["defaultInputDevice"])
    return mic, loopback, saida


class CanalGravacao:
    """Grava um dispositivo de entrada em WAV (int16, formato nativo) via fila."""

    def __init__(self, pa, dispositivo, caminho):
        self.canais = max(1, int(dispositivo["maxInputChannels"]))
        self.taxa = int(dispositivo["defaultSampleRate"])
        self.fila = queue.Queue()
        self.wf = wave.open(caminho, "wb")
        self.wf.setnchannels(self.canais)
        self.wf.setsampwidth(2)
        self.wf.setframerate(self.taxa)
        self.stream = pa.open(
            format=pyaudio.paInt16, channels=self.canais, rate=self.taxa, input=True,
            input_device_index=dispositivo["index"], frames_per_buffer=int(self.taxa * 0.05),
            stream_callback=self._callback, start=False,
        )
        self.ultimo_som = None  # instante (time.time) do último trecho com som
        self.thread = threading.Thread(target=self._escrever, daemon=True)
        self.thread.start()

    def _callback(self, dados, n, info, status):
        self.fila.put(dados)
        x = np.frombuffer(dados, dtype=np.int16)
        if x.size and int(np.abs(x.astype(np.int32)).max()) >= LIMIAR_VOZ:
            self.ultimo_som = time.time()
        return (None, pyaudio.paContinue)

    def _escrever(self):
        while True:
            dados = self.fila.get()
            if dados is None:
                break
            self.wf.writeframes(dados)

    def iniciar(self):
        self.stream.start_stream()

    def parar(self):
        try:
            self.stream.stop_stream()
            self.stream.close()
        finally:
            self.fila.put(None)
            self.thread.join(timeout=10)
            self.wf.close()


class GeradorSilencio:
    """Toca silêncio na saída. Sem isso o loopback WASAPI não entrega dados
    enquanto ninguém fala, e a trilha do cliente fica 'encolhida' e fora de tempo."""

    def __init__(self, pa, saida):
        canais = max(1, int(saida["maxOutputChannels"]))
        taxa = int(saida["defaultSampleRate"])
        self.stream = pa.open(
            format=pyaudio.paInt16, channels=canais, rate=taxa, output=True,
            output_device_index=saida["index"], frames_per_buffer=int(taxa * 0.05),
            stream_callback=lambda i, n, t, s: (bytes(n * canais * 2), pyaudio.paContinue),
            start=False,
        )

    def iniciar(self):
        self.stream.start_stream()

    def parar(self):
        self.stream.stop_stream()
        self.stream.close()


class Gravador:
    def __init__(self, cfg):
        self.cfg = cfg
        self.pa = None
        self.canais = []
        self.silencio = None
        self.dispositivos = None

    def iniciar(self, pasta):
        if pyaudio is None:
            raise RuntimeError("Biblioteca de áudio não encontrada.")
        self.pa = pyaudio.PyAudio()
        try:
            mic, loopback, saida = encontrar_dispositivos(
                self.pa, self.cfg["microfone"], self.cfg["saida"])
            self.dispositivos = {"microfone": mic["name"], "saida": saida["name"]}
            self.silencio = GeradorSilencio(self.pa, saida)
            self.silencio.iniciar()
            self.canais = [
                CanalGravacao(self.pa, mic, os.path.join(pasta, "_bruto_analista.wav")),
                CanalGravacao(self.pa, loopback, os.path.join(pasta, "_bruto_cliente.wav")),
            ]
            for c in self.canais:
                c.iniciar()
        except Exception:
            self.parar()
            raise

    def ultima_voz_analista(self):
        return self.canais[0].ultimo_som if self.canais else None

    def ultimo_som_saida(self):
        return self.canais[1].ultimo_som if len(self.canais) > 1 else None

    def parar(self):
        for c in self.canais:
            try:
                c.parar()
            except Exception:
                pass
        self.canais = []
        if self.silencio:
            try:
                self.silencio.parar()
            except Exception:
                pass
            self.silencio = None
        if self.pa:
            self.pa.terminate()
            self.pa = None




class MonitorNivel:
    """Abre microfone e saída só para medir o volume (teste no assistente)."""

    def __init__(self, nome_mic, nome_saida):
        if pyaudio is None:
            raise RuntimeError("Biblioteca de áudio não encontrada.")
        self.nivel = {"mic": 0.0, "saida": 0.0}
        self.pa = pyaudio.PyAudio()
        self.streams = []
        try:
            mic, loopback, saida = encontrar_dispositivos(self.pa, nome_mic, nome_saida)
            self.silencio = GeradorSilencio(self.pa, saida)
            self.silencio.iniciar()
            for chave, dev in (("mic", mic), ("saida", loopback)):
                canais = max(1, int(dev["maxInputChannels"]))
                taxa = int(dev["defaultSampleRate"])
                st = self.pa.open(format=pyaudio.paInt16, channels=canais, rate=taxa, input=True,
                                  input_device_index=dev["index"], frames_per_buffer=int(taxa * 0.05),
                                  stream_callback=self._cb(chave), start=True)
                self.streams.append(st)
        except Exception:
            self.parar()
            raise

    def _cb(self, chave):
        def cb(dados, n, info, status):
            x = np.frombuffer(dados, dtype=np.int16)
            pico = float(np.abs(x.astype(np.int32)).max()) / 32768 if x.size else 0.0
            self.nivel[chave] = max(pico, self.nivel[chave] * 0.85)
            return (None, pyaudio.paContinue)
        return cb

    def parar(self):
        for st in self.streams:
            try:
                st.stop_stream()
                st.close()
            except Exception:
                pass
        self.streams = []
        if getattr(self, "silencio", None):
            try:
                self.silencio.parar()
            except Exception:
                pass
            self.silencio = None
        if self.pa:
            self.pa.terminate()
            self.pa = None


# --------------------------------------------------------------------------- #
# Conversão: bruto -> mono 16 kHz (em blocos, para não estourar memória)
# --------------------------------------------------------------------------- #
def converter_para_mono16k(origem, destino, taxa_saida=TAXA_SAIDA):
    """Retorna (amostras_gravadas, pico)."""
    pico = 0
    escritas = 0
    with wave.open(origem, "rb") as w, wave.open(destino, "wb") as out:
        canais, taxa, total = w.getnchannels(), w.getframerate(), w.getnframes()
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(taxa_saida)
        bloco = taxa * 10
        lidas = 0
        while lidas < total:
            x = np.frombuffer(w.readframes(bloco), dtype=np.int16).astype(np.float32)
            if x.size == 0:
                break
            if canais > 1:
                x = x[: (x.size // canais) * canais].reshape(-1, canais).mean(axis=1)
            n_in = x.size
            fim_saida = int(round((lidas + n_in) * taxa_saida / taxa))
            if fim_saida > escritas:
                idx = np.arange(escritas, fim_saida, dtype=np.float64)
                pos = idx * taxa / taxa_saida - lidas
                pos = np.clip(pos, 0, n_in - 1)
                y = np.interp(pos, np.arange(n_in), x)
                y = np.clip(np.round(y), -32768, 32767).astype(np.int16)
                pico = max(pico, int(np.abs(y.astype(np.int32)).max()))
                out.writeframes(y.tobytes())
                escritas = fim_saida
            lidas += n_in
    return escritas, pico


def ler_mono(caminho):
    with wave.open(caminho, "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16), w.getframerate()


def pico_arquivo(caminho):
    a, _ = ler_mono(caminho)
    return int(np.abs(a.astype(np.int32)).max()) if a.size else 0


# --------------------------------------------------------------------------- #
# Separação das vozes: remove o vazamento de uma faixa na outra
# --------------------------------------------------------------------------- #
def cancelar_vazamento(alvo, ref, taxa=TAXA_SAIDA, bloco=256, particoes=24,
                       passo=0.5, pre_atraso_ms=0, piso_db=-30.0, minimo_db=6.0):
    """Remove de `alvo` o que veio de `ref` (eco/vazamento), com filtro adaptativo
    no domínio da frequência e supressão do resíduo.

    alvo, ref: arrays int16 ou float, mesma taxa. Retorna (float32 limpo, info).
    info = {"vazamento_db": quanto de ref havia em alvo, "reducao_db": quanto foi removido}
    """
    N = bloco
    pre = int(taxa * pre_atraso_ms / 1000)  # permite pequeno desalinhamento entre capturas
    a = np.concatenate([np.zeros(pre), np.asarray(alvo, dtype=np.float64)])
    r = np.asarray(ref, dtype=np.float64)
    L = a.size
    r = np.pad(r, (0, max(0, L - r.size)))[:L]
    nb = L // N
    if nb == 0:
        return np.asarray(alvo, dtype=np.float32), {"vazamento_db": None, "reducao_db": 0.0}

    W = np.zeros((particoes, N + 1), dtype=np.complex128)
    X = np.zeros((particoes, N + 1), dtype=np.complex128)
    Sx = np.full(N + 1, 1.0)
    anterior = np.zeros(N)
    zeros_n = np.zeros(N)
    saida = np.empty(nb * N)
    piso = 10 ** (piso_db / 20)
    ganho = 1.0
    limiar_ref = 150.0 ** 2  # ref abaixo disso = silêncio

    medidas = []  # (Pd/Px, Pd/Pe) por bloco com ref ativa

    for k in range(nb):
        xb = r[k * N:(k + 1) * N]
        X = np.roll(X, 1, axis=0)
        X[0] = np.fft.rfft(np.concatenate([anterior, xb]))
        anterior = xb

        y = np.fft.irfft((W * X).sum(axis=0))[N:]
        d = a[k * N:(k + 1) * N]
        e = d - y

        Px = float(np.mean(xb * xb))
        Pd = float(np.mean(d * d))
        Pe = float(np.mean(e * e))
        Py = float(np.mean(y * y))

        if Px > limiar_ref:
            # passo menor quando o alvo tem fala própria (fala simultânea)
            confianca = min(1.0, max(0.05, Py / (Pe + 1e-9)))
            Sx = 0.9 * Sx + 0.1 * (np.abs(X[0]) ** 2)
            E = np.fft.rfft(np.concatenate([zeros_n, e]))
            G = (passo * confianca / particoes) * np.conj(X) * E / (Sx + 1e-3 * Sx.mean() + 1.0)
            g = np.fft.irfft(G, axis=1)
            g[:, N:] = 0.0
            W += np.fft.rfft(g, axis=1)

            # supressão do resíduo: se o que sobrou é menor que o eco estimado, é resto de eco
            razao = Pe / (Py + 1e-9)
            alvo_g = max(piso, min(1.0, razao)) if Py > 0.1 * Pe else 1.0
        else:
            alvo_g = 1.0
        # suavização (ataque rápido, liberação lenta)
        ganho = alvo_g if alvo_g < ganho else ganho + 0.3 * (alvo_g - ganho)
        saida[k * N:(k + 1) * N] = e * ganho

        # medições para o relatório: trechos onde só a ref fala
        if Px > limiar_ref and k * N > taxa * 3:  # ignora os 3 s iniciais (convergência)
            medidas.append((Pd / Px, Pd / (Pe + 1e-9)))

    limpo = np.concatenate([saida, a[nb * N:]])[pre:pre + np.asarray(alvo).size]
    info = {"vazamento_db": None, "reducao_db": 0.0, "aplicado": False}
    if len(medidas) >= 20:
        m = np.array(medidas)
        # percentil 80: representa os trechos em que só a outra pessoa fala
        erle = 10 * np.log10(m[:, 1] + 1e-12)
        corte = np.percentile(erle, 80)
        info["reducao_db"] = round(float(corte), 1)
        so_ref = m[erle >= corte, 0]
        info["vazamento_db"] = round(float(10 * np.log10(np.median(so_ref) + 1e-12)), 1)
    if info["reducao_db"] < minimo_db:
        # não havia vazamento relevante: devolve a faixa original, sem mexer
        return np.asarray(alvo, dtype=np.float32), info
    info["aplicado"] = True
    return limpo.astype(np.float32), info


def separar_vozes(analista, cliente):
    """1) tira do microfone o que tocou no fone (voz do cliente);
    2) tira da saída a voz do analista (retorno/sidetone), usando o microfone já limpo."""
    a_limpo, info_a = cancelar_vazamento(analista, cliente)
    c_limpo, info_c = cancelar_vazamento(cliente, a_limpo)
    return a_limpo, c_limpo, {"cliente_no_microfone": info_a, "analista_na_saida": info_c}



def _mmss(seg):
    seg = int(seg)
    h, r = divmod(seg, 3600)
    m, s = divmod(r, 60)
    return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"




# --------------------------------------------------------------------------- #
# Arquivo final: um MP3 estéreo (esquerda = analista, direita = cliente)
# --------------------------------------------------------------------------- #
def limpar_ticket(texto):
    return "".join(c for c in (texto or "") if c.isdigit())


def _para_int16(x):
    return np.clip(np.round(x), -32768, 32767).astype(np.int16)


def salvar_mp3_estereo(caminho, esquerda, direita, taxa, kbps, titulo, comentario, data_iso, artista):
    n = max(esquerda.size, direita.size)
    pcm = np.zeros(n * 2, dtype=np.int16)
    pcm[0:esquerda.size * 2:2] = _para_int16(esquerda)
    pcm[1:direita.size * 2:2] = _para_int16(direita)
    import lameenc
    enc = lameenc.Encoder()
    enc.set_in_sample_rate(taxa)
    enc.set_out_sample_rate(taxa)
    enc.set_channels(2)
    enc.set_bit_rate(kbps * 2)
    enc.set_quality(2)
    passo = taxa * 30 * 2
    tmp = caminho + ".parcial"
    with open(tmp, "wb") as f:
        for i in range(0, pcm.size, passo):
            f.write(enc.encode(pcm[i:i + passo].tobytes()))
        f.write(enc.flush())
    try:
        from mutagen.id3 import COMM, ID3, TALB, TDRC, TIT2, TPE1
        tags = ID3()
        tags.add(TIT2(encoding=3, text=titulo))
        tags.add(TPE1(encoding=3, text=artista))
        tags.add(TALB(encoding=3, text="Gravações"))
        tags.add(TDRC(encoding=3, text=data_iso))
        tags.add(COMM(encoding=3, lang="por", desc="", text=comentario))
        tags.save(tmp)
    except Exception:
        pass  # sem metadados, o áudio continua válido
    os.replace(tmp, caminho)
    return caminho


def nome_amigavel(inicio, ticket):
    """Ex.: '27-11 15h30 - Ticket 12345' dentro da pasta '2026-11 Novembro'."""
    rotulo = f"Ticket {ticket}" if ticket else "Sem ticket"
    return f"{inicio:%Y-%m} {MESES[inicio.month]}", f"{inicio:%d-%m %Hh%M} - {rotulo}"


def caminho_livre(pasta, nome, ext=".mp3"):
    caminho = os.path.join(pasta, nome + ext)
    n = 2
    while os.path.exists(caminho):
        caminho = os.path.join(pasta, f"{nome} ({n}){ext}")
        n += 1
    return caminho


def _descrever_separacao(sep):
    if sep is None:
        return ""
    partes = []
    for chave, rotulo in (("cliente_no_microfone", "voz do cliente no microfone"),
                          ("analista_na_saida", "voz do analista na saída")):
        info = sep.get(chave) or {}
        if info.get("aplicado"):
            partes.append(f"{rotulo} reduzida em {info['reducao_db']:.0f} dB")
    return ("Vazamento removido: " + "; ".join(partes) + ".") if partes else ""


def segundos_de_fala(x, taxa=TAXA_SAIDA):
    """Quantos segundos da faixa têm som acima do nível de fala (blocos de 20 ms)."""
    n = taxa // 50
    blocos = x[: (x.size // n) * n].astype(np.float32).reshape(-1, n) if x.size >= n else np.zeros((0, n))
    if not len(blocos):
        return 0.0
    rms = np.sqrt((blocos ** 2).mean(axis=1))
    return float((rms >= 500).sum()) / 50


def finalizar_gravacao(pasta_tmp, cfg, ticket, inicio, fim, dispositivos, origem,
                       progresso=lambda msg: None, cortar_final_seg=0, descartar_sem_voz=False):
    """Converte, separa as vozes, grava o MP3 estéreo e o registro. Retorna (arquivo, avisos).
    arquivo = None quando a gravação é descartada (toque sem atendimento, sem fala do analista)."""
    ticket = limpar_ticket(ticket)
    faixas = {}
    for papel in ("analista", "cliente"):
        tmp16 = os.path.join(pasta_tmp, f"_{papel}_16k.wav")
        converter_para_mono16k(os.path.join(pasta_tmp, f"_bruto_{papel}.wav"), tmp16)
        faixas[papel], _ = ler_mono(tmp16)

    if descartar_sem_voz and segundos_de_fala(faixas["analista"]) < 0.5:
        shutil.rmtree(pasta_tmp, ignore_errors=True)
        return None, ["descartada: o analista não falou (toque sem atendimento ou som de outro programa)"]

    if cortar_final_seg > 0:  # tira o silêncio do fim (quando a ligação terminou pelo silêncio)
        corte = int(cortar_final_seg * TAXA_SAIDA)
        for papel in faixas:
            manter = max(TAXA_SAIDA * 2, faixas[papel].size - corte)
            faixas[papel] = faixas[papel][:manter]
        fim = fim - datetime.timedelta(seconds=cortar_final_seg)
    picos = {p: (int(np.abs(f.astype(np.int32)).max()) if f.size else 0) for p, f in faixas.items()}

    analista = faixas["analista"].astype(np.float32)
    cliente = faixas["cliente"].astype(np.float32)
    sep = None
    if cfg["limpar_vazamento"] and min(picos.values()) >= LIMIAR_SILENCIO:
        progresso("Separando as vozes...")
        n = min(analista.size, cliente.size)
        a_limpo, c_limpo, sep = separar_vozes(analista[:n], cliente[:n])
        analista = np.concatenate([a_limpo, analista[n:]])
        cliente = np.concatenate([c_limpo, cliente[n:]])
    duracao = max(analista.size, cliente.size) / TAXA_SAIDA

    avisos = []
    if picos["analista"] < LIMIAR_SILENCIO:
        avisos.append("o microfone (analista) ficou sem áudio")
    if picos["cliente"] < LIMIAR_SILENCIO:
        avisos.append("a saída (cliente) ficou sem áudio")

    progresso("Salvando o MP3...")
    nome_pasta, nome = nome_amigavel(inicio, ticket)
    pasta_mes = os.path.join(cfg["pasta"], nome_pasta)
    os.makedirs(pasta_mes, exist_ok=True)
    arquivo = caminho_livre(pasta_mes, nome)
    titulo_ticket = f"ticket {ticket}" if ticket else "ligação sem ticket informado"
    frase = (f"Áudio gravado do {titulo_ticket} em {inicio:%d/%m/%Y} às {inicio:%H:%M:%S}, "
             f"duração {_mmss(duracao)}. Esquerda: Analista. Direita: Cliente.")
    observacoes = " ".join(x for x in [_descrever_separacao(sep),
                                       ("Atenção: " + "; ".join(avisos) + ".") if avisos else ""] if x)
    salvar_mp3_estereo(arquivo, analista, cliente, TAXA_SAIDA, cfg["mp3_kbps"],
                       titulo=f"{'Ticket ' + ticket if ticket else 'Sem ticket'} - {inicio:%d/%m/%Y %H:%M}",
                       comentario=(frase + " " + observacoes).strip(),
                       data_iso=f"{inicio:%Y-%m-%d}",
                       artista=f"Ticket {ticket}" if ticket else "Sem ticket")

    usuario = os.environ.get("USERNAME", "")
    csv_path = os.path.join(cfg["pasta"], "registro_gravacoes.csv")
    novo = not os.path.exists(csv_path)
    with open(csv_path, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        if novo:
            w.writerow(["Ticket", "Data", "Início", "Fim", "Duração", "Usuário",
                        "Início da gravação", "Arquivo", "Observações"])
        w.writerow([ticket, f"{inicio:%d/%m/%Y}", f"{inicio:%H:%M:%S}", f"{fim:%H:%M:%S}",
                    _mmss(duracao), usuario, origem, os.path.relpath(arquivo, cfg["pasta"]), observacoes])

    shutil.rmtree(pasta_tmp, ignore_errors=True)
    return arquivo, avisos
