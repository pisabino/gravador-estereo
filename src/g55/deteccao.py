"""Decide quando a ligação começa e termina.

Sinais usados (lidos a cada segundo):
- microfone: quais programas estão com o microfone aberto (registro do Windows);
- som: quanto som cada programa está tocando (sessões de áudio do Windows);
- voz do analista: último instante em que o microfone gravado teve fala.

Dois tipos de softphone:
- "solta o microfone": abre o microfone só durante a ligação. Início e fim pelo microfone.
- "segura o microfone": deixa o microfone aberto o tempo todo (comum em extensões
  do Chrome). Início pelo som que o softphone toca no fone; fim pelo silêncio.
"""
from collections import deque


def nome_programa(caminho):
    return caminho.replace("/", "\\").rstrip("\\").split("\\")[-1].lower()


LIMIAR_SOM = 0.005          # pico do programa (0..1) a partir do qual há som tocando
SEGUNDOS_COM_SOM = 2        # quantos dos últimos 3 s precisam ter som para começar
SEGURA_APOS_SEG = 90        # microfone aberto sem ligação por esse tempo = "segura o microfone"
ESPERA_SAIDA_FECHADA_SEG = 45  # saída do softphone fechada por esse tempo (e ninguém falando) = fim
AVISO_FIM_SEG = 90             # "manter gravando": silêncio para avisar que a ligação parece ter acabado


class MonitorLigacao:
    def __init__(self, apps_filtro, segura_microfone=None, espera_fim_seg=4,
                 silencio_fim_seg=20, silencio_fim_ativo_seg=60, parar_sozinho=True,
                 limite_seguranca_seg=600, limiar_som=LIMIAR_SOM, segundos_com_som=SEGUNDOS_COM_SOM,
                 iniciar_pelo_microfone=True, aviso_fim_seg=AVISO_FIM_SEG):
        self.apps_filtro = [a.lower() for a in (apps_filtro or [])]
        # None = descobrir sozinho; True/False = definido no assistente
        self.segura_microfone = segura_microfone
        self.espera_fim_seg = espera_fim_seg
        self.silencio_fim_seg = silencio_fim_seg
        self.silencio_fim_ativo_seg = silencio_fim_ativo_seg
        # False = "manter gravando": a gravação automática só começa sozinha; o fim é manual
        self.parar_sozinho = parar_sozinho
        self.limite_seguranca_seg = limite_seguranca_seg  # 0 = sem limite
        self.limiar_som = limiar_som
        self.segundos_com_som = max(1, min(3, segundos_com_som))
        self.iniciar_pelo_microfone = iniciar_pelo_microfone
        self.aviso_fim_seg = aviso_fim_seg
        self.parece_encerrada = False
        self.motivo_fim = ""

        self.mic_aberto = None      # None = ainda não observado
        self.mic_abriu_em = None
        self.abriu_de_verdade = False  # vimos o microfone passar de fechado para aberto
        self.mic_fechou_em = None
        self.historico_som = deque(maxlen=3)
        self.ultimo_som_app = None
        self.sessao_ativa = False
        self.gravando = False
        self.gravacao_auto = False
        self.suprimido = False
        self.motivo = ""
        self.mudou_segura = False  # avisa o app para registrar no log/config
        self.inicio_gravacao = None
        self.silencio_usado = 0
        self.sessao_fechou_em = None
        self.sessao_abriu_em = None
        self.sessao_ja_aberta = False
        self.mic_na_gravacao = False

    # ------------------------------------------------------------ sinais
    def _apps_do_mic(self, apps_no_mic):
        if self.apps_filtro:
            return [a for a in apps_no_mic if any(f in a for f in self.apps_filtro)]
        return list(apps_no_mic)

    def _som_do_softphone(self, som, nomes_mic):
        if not som:
            return 0.0, False
        alvos = {nome_programa(f) for f in self.apps_filtro} if self.apps_filtro else nomes_mic
        pico, ativo = 0.0, False
        for nome, info in som.items():
            if nome in alvos:
                pico = max(pico, info.get("pico", 0.0))
                ativo = ativo or info.get("ativo", False)
        return pico, ativo

    # ----------------------------------------------------------- decisão
    def atualizar(self, agora, apps_no_mic, som, ultima_voz_analista=None, ultimo_som_saida=None):
        """Retorna "iniciar", "parar" ou None.
        som: None se o Windows não informou o som dos programas.
        ultima_voz_analista / ultimo_som_saida: instantes com som nas faixas que estão
        sendo gravadas (só durante a gravação)."""
        apps = self._apps_do_mic(apps_no_mic)
        mic = bool(apps)
        primeira_leitura_aberta = False
        if self.mic_aberto is None:  # primeira leitura: o microfone já pode estar aberto
            self.mic_abriu_em = agora if mic else None
            self.abriu_de_verdade = False
            primeira_leitura_aberta = mic
        elif mic and not self.mic_aberto:
            self.mic_abriu_em = agora
            self.abriu_de_verdade = True
        if not mic and self.mic_aberto:
            self.mic_fechou_em = agora
        self.mic_aberto = mic

        pico, self.sessao_ativa = self._som_do_softphone(som, {nome_programa(a) for a in apps})
        tem_som = pico >= self.limiar_som
        self.historico_som.append(tem_som)
        if tem_som:
            self.ultimo_som_app = agora
        som_continuo = sum(self.historico_som) >= self.segundos_com_som
        som_disponivel = som is not None

        # aprende que o programa segura o microfone:
        # já estava aberto, em silêncio, quando o gravador abriu...
        if self.segura_microfone is None and primeira_leitura_aberta and som_disponivel and not tem_som:
            self.segura_microfone = True
            self.mudou_segura = True
        # ...ou ficou aberto muito tempo sem ligação
        if (self.segura_microfone is None and mic and not self.gravando
                and self.mic_abriu_em is not None and agora - self.mic_abriu_em >= SEGURA_APOS_SEG):
            self.segura_microfone = True
            self.mudou_segura = True

        # saída de áudio do softphone (o Windows abre ao começar a tocar e fecha ao parar)
        if self.sessao_ativa:
            self.sessao_fechou_em = None
            if self.sessao_abriu_em is None:
                self.sessao_abriu_em = agora
        else:
            self.sessao_abriu_em = None
            if self.sessao_fechou_em is None:
                self.sessao_fechou_em = agora
        # o microfone só decide quando o programa realmente abre e solta o microfone
        usa_microfone = mic and self.segura_microfone is not True and \
            (self.segura_microfone is False or self.abriu_de_verdade)

        # libera a supressão (após parada manual ou configuração) quando a ligação acaba:
        # microfone solto, ou 5 s sem som do softphone (a saída do Chrome pode ficar aberta para sempre)
        if self.suprimido:
            sem_som_ha = agora - self.ultimo_som_app if self.ultimo_som_app is not None else None
            if (not mic and self.mic_fechou_em is not None and self.abriu_de_verdade) or \
                    (not usa_microfone and (sem_som_ha is None or sem_som_ha >= 5)):
                self.suprimido = False

        if not self.gravando:
            if self.suprimido:
                return None
            abriu_agora = (mic and self.abriu_de_verdade and self.mic_abriu_em is not None
                           and agora - self.mic_abriu_em <= 3)
            if abriu_agora and not self.segura_microfone and self.iniciar_pelo_microfone:
                self.motivo = "microfone aberto pelo softphone"
                return "iniciar"
            # pelo som: não depende do microfone (o Windows nem sempre informa quem usa o microfone)
            if som_disponivel and som_continuo:
                self.motivo = "som da ligação no softphone"
                return "iniciar"
            return None

        if not self.gravacao_auto:
            return None
        if mic:
            self.mic_na_gravacao = True
        if self.parar_sozinho:
            motivo = self._motivo_fim(agora, mic, usa_microfone, som_disponivel,
                                      ultima_voz_analista, ultimo_som_saida)
            if motivo:
                self.motivo = motivo
                return "parar"
            return None
        # "manter gravando": não para sozinha; só avisa que a ligação parece ter acabado,
        # com esperas maiores para não avisar durante uma espera do cliente
        motivo = self._motivo_fim(agora, mic, usa_microfone, som_disponivel, ultima_voz_analista,
                                  ultimo_som_saida, espera_minima=self.aviso_fim_seg)
        self.parece_encerrada = motivo is not None
        self.motivo_fim = motivo or ""
        if self.limite_seguranca_seg:
            ref_app = self.ultimo_som_app if som_disponivel else ultimo_som_saida
            silencio = min(agora - max(ref_app or self.inicio_gravacao, self.inicio_gravacao),
                           agora - max(ultima_voz_analista or self.inicio_gravacao, self.inicio_gravacao))
            if silencio >= self.limite_seguranca_seg:
                self.motivo = f"{int(self.limite_seguranca_seg // 60)} min sem ninguém falar (limite de segurança)"
                self.silencio_usado = self.limite_seguranca_seg
                return "parar"
        return None

    def _motivo_fim(self, agora, mic, usa_microfone, som_disponivel, ultima_voz_analista, ultimo_som_saida,
                    espera_minima=0):
        """Motivo para considerar a ligação encerrada, ou None."""
        # microfone liberado (programas que abrem e soltam o microfone)
        if self.mic_na_gravacao and not mic and self.mic_fechou_em is not None and \
                agora - self.mic_fechou_em >= self.espera_fim_seg:
            self.silencio_usado = 0
            return "microfone liberado pelo softphone"
        if usa_microfone:
            return None  # o fim virá pelo microfone
        espera_saida = max(self.espera_fim_seg, ESPERA_SAIDA_FECHADA_SEG, espera_minima)
        if som_disponivel:
            # saída de áudio do softphone fechada, sem som e sem fala do analista
            if (not self.sessao_ativa and self.sessao_fechou_em is not None
                    and agora - self.sessao_fechou_em >= espera_saida
                    and (self.ultimo_som_app is None or agora - self.ultimo_som_app >= espera_saida)
                    and (ultima_voz_analista is None or agora - ultima_voz_analista >= espera_saida)):
                self.silencio_usado = int(agora - max(self.sessao_fechou_em, self.inicio_gravacao))
                return "o softphone parou de tocar som (saída de áudio fechada)"
            # saída aberta por causa desta ligação: espera mais; saída que já vivia aberta
            # (aba de reunião ou vídeo) não diz nada sobre a ligação: silêncio normal
            informativa = self.sessao_ativa and not self.sessao_ja_aberta
            limite = self.silencio_fim_ativo_seg if informativa else self.silencio_fim_seg
            ref_app = self.ultimo_som_app
        else:  # sem o som por programa: usa o som da saída que está sendo gravada
            limite = self.silencio_fim_seg
            ref_app = ultimo_som_saida
        limite = max(limite, espera_minima)
        # silêncio (cliente e analista calados)
        if ref_app is None:
            ref_app = self.inicio_gravacao
        ref_voz = ultima_voz_analista if ultima_voz_analista is not None else self.inicio_gravacao
        if agora - max(ref_app, self.inicio_gravacao) >= limite and \
                agora - max(ref_voz, self.inicio_gravacao) >= limite:
            self.silencio_usado = limite
            return f"{limite} s sem som na ligação"
        return None

    # -------------------------------------------------- avisos do app
    def iniciou(self, agora, automatico):
        self.parece_encerrada = False
        self.mic_na_gravacao = bool(self.mic_aberto)
        # a saída já estava aberta bem antes do som da ligação começar?
        self.sessao_ja_aberta = (self.sessao_abriu_em is not None and self.ultimo_som_app is not None
                                 and self.ultimo_som_app - self.sessao_abriu_em > 10)
        self.gravando = True
        self.gravacao_auto = automatico
        self.inicio_gravacao = agora

    def parou(self, manual, por_silencio=False):
        self.gravando = False
        self.gravacao_auto = False
        if manual:
            self.suprimido = True
        if por_silencio and self.mic_aberto and self.segura_microfone is None:
            self.segura_microfone = True
            self.mudou_segura = True

    def suprimir(self):
        self.suprimido = True

    def reiniciar(self):
        """Volta a detectar do zero, sem bloqueios (retomar a pausa, botão Detectar agora)."""
        self.suprimido = False
        self.historico_som.clear()

    def tocando_agora(self, agora, janela=5):
        """O softphone tocou som nos últimos `janela` segundos?"""
        return self.ultimo_som_app is not None and agora - self.ultimo_som_app <= janela


# programas que tocam o som de todos os outros ou do sistema: nunca são "o softphone"
IGNORAR_SOM = {"fxsound.exe", "audiodg.exe", "explorer.exe", "gravador_estereo.exe",
               "python.exe", "pythonw.exe", "systemsettings.exe"}
NAVEGADORES = ("chrome.exe", "msedge.exe", "firefox.exe")


class DetectorLigacao:
    """Teste guiado do assistente. Chame verificar(apps_no_mic, som, agora) a cada meio segundo.
    Descobre o softphone pelo microfone (programa novo abrindo o microfone) ou pelo som
    (programa que começa a tocar a ligação). Fases: aguardando_inicio -> aguardando_fim -> concluido."""

    def __init__(self, apps_no_mic, som_inicial=None):
        self.ja_abertos = sorted(set(apps_no_mic))
        self.base = set(self.ja_abertos)
        self.fase = "aguardando_inicio"
        self.app = None
        self.segura_microfone = False
        self.pelo_som = False
        self.contagem = {}  # programa -> meios segundos seguidos com som
        # quem já estava tocando antes do teste (música, vídeo) não conta
        self.tocando_antes = {n for n, i in (som_inicial or {}).items() if i.get("pico", 0) >= LIMIAR_SOM}
        self.silencio_desde = None

    def _info(self, som, nome):
        return (som or {}).get(nome, {})

    def verificar(self, apps_no_mic, som, agora):
        atuais = set(apps_no_mic)
        if self.fase == "aguardando_inicio":
            novos = atuais - self.base
            if novos:
                self.app = sorted(novos)[0]
                self.fase = "aguardando_fim"
                return self.fase
            self.base &= atuais
            for nome, info in (som or {}).items():
                if nome in IGNORAR_SOM or nome in self.tocando_antes:
                    continue
                self.contagem[nome] = self.contagem.get(nome, 0) + 1 if info.get("pico", 0) >= LIMIAR_SOM else 0
            candidatos = [n for n, c in self.contagem.items() if c >= 4]  # 2 s de som
            if candidatos:
                candidatos.sort(key=lambda n: (n not in NAVEGADORES, -self.contagem[n]))
                self.app = candidatos[0]
                self.pelo_som = True
                # se esse programa já estava com o microfone aberto, ele "segura o microfone"
                self.segura_microfone = any(nome_programa(a) == self.app for a in self.ja_abertos) or None
                self.fase = "aguardando_fim"
        elif self.fase == "aguardando_fim":
            if not self.pelo_som:
                if self.app not in atuais:
                    self.fase = "concluido"
                return self.fase
            info = self._info(som, self.app)
            if info.get("pico", 0) >= LIMIAR_SOM or info.get("ativo"):
                self.silencio_desde = None
            elif self.silencio_desde is None:
                self.silencio_desde = agora
            elif agora - self.silencio_desde >= 4:
                self.fase = "concluido"
        return self.fase


def modo_para_programa(caminho):
    """Converte o programa detectado no modo e na lista de apps da configuração."""
    nome = nome_programa(caminho)
    if nome == "chrome.exe":
        return "chrome", []
    if nome == "msedge.exe":
        return "edge", []
    if nome == "firefox.exe":
        return "firefox", []
    return "app", [nome]
