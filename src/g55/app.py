"""Janela principal e ícone perto do relógio."""
import datetime
import os
import queue
import shutil
import sys
import threading
import time

import tkinter as tk
from tkinter import ttk

from . import VERSAO, audio, config, deteccao, recuperacao, registro, sinais, sistema, ui
from .assistente import Assistente
from .configuracoes import CentralConfiguracoes
from .historico import JanelaGravacoes
from .ui import px

log = sistema.log

ESTADOS = {"pronto": "Pronto", "gravando": "Gravando", "salvando": "Salvando", "pausado": "Pausado"}


def recurso(nome):
    base = getattr(sys, "_MEIPASS", config.BASE_DIR)
    return os.path.join(base, nome)


def _mmss(seg):
    seg = int(seg)
    h, r = divmod(seg, 3600)
    m, s = divmod(r, 60)
    return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def texto_automatico(cfg):
    base = _texto_detectado(cfg)
    if config.apps_para_detectar(cfg) is None:
        return base
    if cfg.get("parar_sozinho"):
        return base + " · termina sozinha"
    return base + (" · você para (com aviso)" if cfg.get("aviso_fim", True) else " · você para")


def _texto_detectado(cfg):
    apps = config.apps_para_detectar(cfg)
    if apps is None:
        return "Início manual: botão ou atalho"
    navegadores = {"chrome": "Chrome", "edge": "Edge", "firefox": "Firefox"}
    if cfg["modo"] in navegadores:
        return f"Ouvindo o softphone no {navegadores[cfg['modo']]}"
    if apps:
        return f"Ouvindo {', '.join(apps)}"
    return "Ouvindo qualquer programa"


class App:
    def __init__(self, minimizado=False):
        self.cfg = config.carregar()
        self.eventos = queue.Queue()
        self.gravador = None
        self.inicio = None
        self.pasta_tmp = None
        self.origem = ""
        self.ultima = None
        self.monitor = self._novo_monitor()
        self.avisou_fim = False
        self.sinais_antes = None
        self.cortar_final = 0
        self.pendentes = 0          # ligações aguardando ticket ou sendo salvas
        self.finalizadores = []     # funções que encerram as perguntas de ticket em aberto
        self.saindo = False
        self.configurando = False
        self.monitor_pendente = False  # Ajustes salvos durante uma gravação: detector novo depois dela
        self.janela_ticket = None
        self.ultimo_auto = 0.0
        # 6.0
        self.pre = None                 # pré-gravação (últimos segundos antes da ligação)
        self.pre_falhou_em = 0.0
        self.clip_seq = None            # área de transferência: ticket copiado
        self.clip_texto = None
        self.clip_ticket = None         # (número, instante)
        self.juntar = False             # emendar esta gravação na anterior (retorno do cliente)
        self.ultima_info = None         # {"fim", "ticket", "pronto": Event, "ok"}
        self.reuniao_vista = 0.0
        self.reuniao_ignorada = None
        self.alertas = set()            # avisos já dados nesta gravação
        self.alerta_texto = ""
        self.alerta_lado = None         # "saida" ou "mic": o aviso de som oferece trocar esse lado
        self.alerta_sugestao = None     # saída onde o softphone está tocando (troca com um clique)
        self.alerta_pausa_ate = 0.0     # depois de uma troca, espera o áudio novo antes de avisar
        self.diag_mostrado = self.diag_cand = self.diag_evento = None
        self.juntar_oferta = False
        self.diag_eventos = []
        self.diag_eventos_titulo = "Eventos da última gravação"
        self.diag_desde = 0.0
        self.reabrir_em = 0.0
        self.ultima_lgpd = time.time()  # na abertura, a verificação é feita por verificar_ao_abrir
        self.ultimo_seg = 0.0
        self.inicio_ts = 0.0
        self.ultima_limpeza = 0.0
        self.aviso_disco_em = 0.0

        ui.ativar_dpi()
        self.root = root = tk.Tk()
        root.withdraw()
        root.title("Gravador Estéreo")
        root.resizable(False, False)
        icone = recurso("icone.ico")
        root.icone_path = icone if os.path.exists(icone) else None
        if sys.platform.startswith("win") and root.icone_path:
            try:
                root.iconbitmap(icone)
            except tk.TclError:
                pass
        ui.iniciar(root, self.cfg.get("tema", "claro"))

        self.ticket = tk.StringVar()
        self.status = tk.StringVar(value="Aguardando ligação.")
        self.tempo = tk.StringVar(value="00:00")
        self.info = tk.StringVar(value=texto_automatico(self.cfg))
        self.sinal = tk.StringVar(value="")
        self.ultima_txt = tk.StringVar(value=self._texto_atalhos())
        self.estado_atual = None
        self.pausa = None  # {"motivo": str, "ate": datetime ou None, "desde": datetime}
        self.bandeja = None
        self.atalhos = sistema.GerenciadorAtalhos(self.eventos)
        sinais.leitor().palavras_reuniao = tuple(self.cfg.get("palavras_reuniao", []))
        sinais.leitor().programas_alvo = tuple(config.apps_para_detectar(self.cfg) or ())
        self._montar()
        self.ticket.trace_add("write", lambda *_: self._ticket_mudou())

        self._registrar_atalhos()
        self.bandeja = criar_bandeja(self.eventos)
        root.protocol("WM_DELETE_WINDOW", self.esconder)
        root.attributes("-topmost", self.cfg.get("manter_na_frente", True))
        if not (minimizado and self.bandeja is not None and self.cfg["assistente_concluido"]):
            root.deiconify()
        if not self.cfg["assistente_concluido"]:
            root.after(400, self.abrir_assistente)
        else:
            root.after(1500, self.verificar_ao_abrir)
        recuperacao.limpar_recente(forcar=True)
        sistema.sincronizar_inicio_windows()  # exe mudou de pasta (ex.: passou a usar o instalador)
        log.info("Gravador iniciado. Versão %s. %s", VERSAO, texto_automatico(self.cfg))

    # ------------------------------------------------------------------ tela
    def _texto_atalhos(self):
        return (f"Gravar {sistema.rotulo_atalho(self.cfg['atalho'])}  ·  Pausar "
                f"{sistema.rotulo_atalho(self.cfg.get('atalho_pausa', 'ctrl+alt+p'))}  ·  v{VERSAO}")

    def _registrar_atalhos(self):
        estado = self.atalhos.aplicar({"atalho": self.cfg["atalho"],
                                       "pausa_rapida": self.cfg.get("atalho_pausa", "ctrl+alt+p")})
        if not sys.platform.startswith("win"):
            return
        if estado.get("atalho") in ("falhou", "invalido"):
            self.ultima_txt.set("O atalho de gravar não funcionou. Escolha outro em Ajustes > Programa.")
            self.status.set("O atalho de gravar não funcionou. Escolha outro em Ajustes > Programa.")
        else:
            self.ultima_txt.set(self._texto_atalhos())

    def _caixa(self, pai, altura, estilo="TFrame"):
        """Espaço de altura fixa: o conteúdo aparece e some sem mudar o tamanho da janela."""
        caixa = ttk.Frame(pai, style=estilo, height=altura)
        caixa.pack_propagate(False)
        caixa.grid_propagate(False)
        return caixa

    def _altura_botao(self, estilo):
        teste = ttk.Button(self.root, text="Ag", style=estilo)
        altura = teste.winfo_reqheight()
        teste.destroy()
        return altura

    def _montar(self):
        """Janela principal: estado e tempo, semáforo do áudio, ticket e um botão para gravar.
        A altura acompanha o conteúdo (juntar e sugestão de ticket aparecem só quando servem)."""
        root = self.root
        f = root.fontes
        corpo = ttk.Frame(root, padding=(px(16), px(14), px(16), px(10)))
        corpo.pack(fill="both", expand=True)
        corpo.columnconfigure(0, weight=1)

        # cartão de estado: fundo suave na cor do estado (verde, vermelho, âmbar, azul)
        self.cartao = ttk.Frame(corpo, style=ui.estilo_estado(root, "pronto"),
                                padding=(px(16), px(12), px(16), px(14)))
        self.cartao.grid(row=0, column=0, sticky="ew")
        self.cartao.columnconfigure(0, weight=1)
        topo = ttk.Frame(self.cartao, style="Est.TFrame")
        topo.grid(row=0, column=0, sticky="ew")
        self.lbl_ponto = ttk.Label(topo, text="●", style="EPonto.TLabel")
        self.lbl_ponto.pack(side="left")
        self.lbl_estado = ttk.Label(topo, text="Pronto", style="E.TLabel")
        self.lbl_estado.pack(side="left", padx=(px(6), 0))
        self.lbl_origem = ttk.Label(topo, text="", style="EPequeno.TLabel")
        self.lbl_origem.pack(side="right")
        ttk.Label(self.cartao, textvariable=self.tempo, style="ECrono.TLabel").grid(row=1, column=0, sticky="w")
        ttk.Label(self.cartao, textvariable=self.status, style="ETexto.TLabel", wraplength=px(280),
                  justify="left").grid(row=2, column=0, sticky="w")
        # juntar com a ligação anterior (retorno do cliente): aparece só quando serve
        self.btn_juntar = ttk.Button(self.cartao, text="", style="Cartao.TButton", command=self._alternar_juntar)

        # semáforo do áudio: verde, amarelo ou vermelho; os detalhes ficam em Ajustes > Diagnóstico
        semaforo = ttk.Frame(corpo)
        semaforo.grid(row=1, column=0, sticky="ew", pady=(px(10), 0))
        rotulo = ttk.Label(semaforo, text="Áudio da ligação", style="Pequeno.TLabel")
        rotulo.pack(side="left")
        self.luzes = {}
        for nivel in ("erro", "instavel", "normal"):  # da direita para a esquerda: verde, amarelo, vermelho
            luz = ttk.Label(semaforo, text="●", style="Luzoff.TLabel", cursor="hand2")
            luz.pack(side="right")
            luz.bind("<Button-1>", lambda e: self.abrir_configuracoes("diagnostico"))
            self.luzes[nivel] = luz
        self.btn_resolver = ttk.Button(semaforo, text="Resolver", style="AcaoPrim.TButton",
                                       command=lambda: self.abrir_configuracoes("diagnostico"))
        ui.DicaFlutuante([rotulo, *self.luzes.values()], self._dica_semaforo)

        cab = ttk.Frame(corpo)
        cab.grid(row=2, column=0, sticky="ew", pady=(px(12), px(4)))
        ttk.Label(cab, text="Ticket", style="Negrito.TLabel").pack(side="left", anchor="s")
        self.btn_sugestao = ttk.Button(cab, text="", style="Acao.TButton", command=self._usar_sugestao)
        self.campo_ticket = ttk.Entry(corpo, textvariable=self.ticket, font=f["ticket"], style="Ticket.TEntry")
        self.campo_ticket.grid(row=3, column=0, sticky="ew")
        self.campo_ticket.bind("<Return>", lambda e: self.root.focus_set())
        self.btn = ttk.Button(corpo, text="Iniciar gravação", style="PrimarioGrande.TButton",
                              command=lambda: self.alternar("manual"))
        self.btn.grid(row=4, column=0, sticky="ew", pady=(px(10), 0))

        # detecção automática + o que está sendo ouvido (ou a pausa), num grupo arredondado
        grupo = ttk.Frame(corpo, style="Grupo.TFrame", padding=(px(12), px(8), px(12), px(10)))
        grupo.grid(row=5, column=0, sticky="ew", pady=(px(12), 0))
        linha_auto = ttk.Frame(grupo)
        linha_auto.pack(fill="x")
        self.var_auto = tk.BooleanVar(value=self._auto_ativa())
        ttk.Checkbutton(linha_auto, text="Detecção automática", variable=self.var_auto,
                        command=self._trocar_auto).pack(side="left")
        self.btn_mais = ttk.Button(linha_auto, text="+15 min", style="Acao.TButton",
                                   command=lambda: self.estender_pausa(15))
        self.lbl_info = ttk.Label(grupo, textvariable=self.info, style="Pequeno.TLabel",
                                  wraplength=px(330), justify="left")
        self.lbl_info.pack(anchor="w", pady=(px(2), 0))

        acoes = ttk.Frame(corpo)
        acoes.grid(row=6, column=0, sticky="ew", pady=(px(12), 0))
        acoes.columnconfigure((0, 1, 2), weight=1, uniform="a")
        self.btn_pausa = ttk.Button(acoes, text="Pausar", command=self.clique_pausa)
        self.btn_pausa.grid(row=0, column=0, sticky="ew")
        ttk.Button(acoes, text="Gravações", command=self.abrir_lista).grid(row=0, column=1, sticky="ew",
                                                                              padx=px(6))
        ttk.Button(acoes, text="Ajustes", command=self.abrir_configuracoes).grid(row=0, column=2, sticky="ew")

        # barra inferior numa linha: sinal ao vivo e detectar agora (atalhos ficam nos Ajustes)
        barra = ttk.Frame(root, style="Barra.TFrame", padding=(px(12), px(5)))
        barra.pack(fill="x", side="bottom")
        barra.columnconfigure(0, weight=1)
        ttk.Label(barra, textvariable=self.sinal, style="Barra.TLabel").grid(row=0, column=0, sticky="w")
        self.btn_detectar = ttk.Button(barra, text="Detectar agora", style="Link.TButton",
                                       command=self.forcar_deteccao)
        self.btn_detectar.grid(row=0, column=1, sticky="e")

        self._atualizar_pausa_ui()
        self._diag_parado("pronto")
        ttk.Frame(corpo, width=px(316), height=0).grid(row=20, column=0)  # largura mínima
        root.resizable(False, False)

    def _bip(self, tipo):
        if self.cfg.get("sons", True):
            sistema.bip(tipo)

    def _notificar(self, texto):
        if self.cfg.get("notificacoes", True) and self.bandeja is not None:
            try:
                self.bandeja.notify(texto, "Gravador Estéreo")
            except Exception:
                pass

    # ------------------------------------------------- durante a gravação (6.0)
    def _ticket_mudou(self):
        if self.gravador and self.pasta_tmp:
            recuperacao.atualizar_ticket(self.pasta_tmp, audio.limpar_ticket(self.ticket.get()))
        if self.ticket.get().strip():
            self._lembrete(False)
            self.btn_sugestao.pack_forget()

    def _extras_gravando(self, mostrar):
        """Começo e fim da gravação: semáforo, eventos, juntar, lembrete e sugestão."""
        if mostrar:
            self.diag_evento = None
            self.diag_mostrado = None
            self.diag_eventos = []  # mudanças de luz desta gravação (Ajustes > Diagnóstico)
            self.diag_eventos_titulo = f"Eventos da gravação das {datetime.datetime.now():%H:%M}"
            self._diag_propor(self._diag_normal(self.gravador, "Verificando o áudio: "), time.time(), ja=True)
        else:
            self.juntar_oferta = False
            self.btn_juntar.grid_remove()
            self._lembrete(False)
            self.btn_sugestao.pack_forget()

    # ----------------------------------------------- diagnóstico do áudio (6.4)
    DIAG_ATRASO = 3  # segundos: uma situação nova só aparece se continuar por 3 s (sem piscar)

    def _diag_parado(self, estado):
        """Fora da gravação: luzes apagadas; os eventos da última gravação continuam na aba Diagnóstico."""
        self.diag_mostrado = self.diag_cand = None
        for luz in self.luzes.values():
            luz.configure(style="Luzoff.TLabel")
        self.btn_resolver.pack_forget()
        self._icone_bandeja()

    def _diag_mostrar(self, cand):
        nivel, texto, acao, chave = cand
        self.diag_mostrado, self.diag_cand = cand, None
        for n, luz in self.luzes.items():
            luz.configure(style=f"Luz{n}.TLabel" if n == nivel else "Luzoff.TLabel")
        # no erro, um botão leva direto às ações (Ajustes > Diagnóstico)
        if nivel == "erro":
            self.btn_resolver.pack(side="right", padx=(0, px(8)))
        else:
            self.btn_resolver.pack_forget()
        self.alerta_lado, self.alerta_sugestao = (acao or (None, None))
        self.diag_eventos.append((datetime.datetime.now(), nivel, texto))
        del self.diag_eventos[:-30]
        self._icone_bandeja()
        if chave and chave not in self.alertas:  # registra e notifica uma vez por gravação
            self.alertas.add(chave)
            (log.warning if nivel == "erro" else log.info)("Diagnóstico %s: %s", nivel, texto)
            if nivel == "erro":
                self._notificar(texto)

    def _dica_semaforo(self):
        if not self.gravador or not self.diag_mostrado:
            return "As luzes acendem durante a gravação. Clique para ver o diagnóstico."
        return self.diag_mostrado[1] + " Clique para ver os detalhes."

    def _icone_bandeja(self):
        """Ícone da bandeja na cor do estado, com selo âmbar ou vermelho quando o áudio tem problema."""
        if not getattr(self, "bandeja", None):
            return
        nivel = self.diag_mostrado[0] if (self.gravador and self.diag_mostrado) else None
        alerta = nivel if nivel in ("instavel", "erro") else None
        try:
            self.bandeja.icon = ui.imagem_bandeja(self.estado_atual, alerta)
            self.bandeja.title = ("Gravador Estéreo · " + self.diag_mostrado[1]) if alerta else "Gravador Estéreo"
        except Exception:
            pass

    def estado_diagnostico(self):
        """Tudo o que a aba Ajustes > Diagnóstico mostra, lido a cada segundo enquanto ela está aberta."""
        g = self.gravador
        agora = time.time()
        d = {"gravando": bool(g), "nivel": None, "texto": "", "sugestao": None,
             "eventos": list(self.diag_eventos), "titulo_eventos": self.diag_eventos_titulo}
        if not g:
            d["texto"] = ("Nenhuma gravação em andamento. As luzes e os detalhes aparecem quando a gravação "
                          "começa.")
            return d
        if self.diag_mostrado:
            d["nivel"], d["texto"] = self.diag_mostrado[0], self.diag_mostrado[1]
            d["sugestao"] = self.alerta_sugestao
        disp = g.dispositivos or {}
        la, lc = g.ultima_voz_analista(), g.ultimo_som_saida()

        def situacao(ultimo):
            if ultimo is None:
                return "sem som desde o início"
            seg = int(agora - ultimo)
            return "com som" if seg < 5 else f"sem som há {seg} s"
        d["microfone"] = (disp.get("microfone") or "padrão do Windows", situacao(la))
        d["saida"] = (disp.get("saida") or "padrão do Windows", situacao(lc))
        onde = [x["nome"] for x in sorted(sinais.leitor().saidas() or [], key=lambda x: -x["programa"])
                if x["programa"] > 0.005 and x["nome"]]
        d["onde_toca"] = ", ".join(onde) if onde else "sem som agora (ou o Windows não informou)"
        d["niveis"] = g.niveis()
        return d

    def _diag_propor(self, cand, agora, ja=False):
        """Mostra a situação só depois de ela se manter por 3 s; ja=True mostra na hora."""
        if self.diag_mostrado and cand[:3] == self.diag_mostrado[:3]:
            self.diag_cand = None
            return
        if ja:
            self._diag_mostrar(cand)
        elif self.diag_cand is None or cand[:3] != self.diag_cand[:3]:
            self.diag_cand, self.diag_desde = cand, agora
        elif agora - self.diag_desde >= self.DIAG_ATRASO:
            self._diag_mostrar(cand)

    def _diag_normal(self, g, prefixo=""):
        d = (g.dispositivos or {}) if g else {}
        mic = self._nome_curto(d.get("microfone", "") or "padrão", 24)
        saida = self._nome_curto(d.get("saida", "") or "padrão", 24)
        texto = (f"{prefixo}microfone {mic} e saída {saida}." if prefixo
                 else f"Tudo certo: gravando o microfone {mic} e a saída {saida}.")
        return ("normal", texto, None, None)

    def _diagnosticar(self, g, agora, decorrido):
        """Situação do áudio agora: (nível, texto, ação, chave do aviso)."""
        if agora < self.alerta_pausa_ate:
            return self._diag_normal(g, "Verificando o áudio novo: ")
        if self.diag_evento and agora < self.diag_evento[0]:
            return self.diag_evento[1]
        falhando = g.sem_dados(1)
        if falhando:
            return ("instavel", f"Instável: cortes curtos no áudio {'do microfone' if 'microfone' in falhando else 'da saída'}"
                    ". A gravação continua.", None, "falha")
        if not self.cfg.get("alerta_canal_mudo", True):
            return self._diag_normal(g)
        if decorrido <= 20:
            return self._diag_normal(g, "Verificando o áudio: ")
        la, lc = g.ultima_voz_analista(), g.ultimo_som_saida()
        pico_mic, pico_saida = g.pico_recente(20)
        voce_falou = la is not None and agora - la < 5
        cliente_falou = lc is not None and agora - lc < 5
        mudo_cliente = (lc is None or agora - lc > 20) and voce_falou
        mudo_voce = (la is None or agora - la > 20) and cliente_falou
        baixo_cliente = not mudo_cliente and lc is not None and agora - lc < 20 and pico_saida < audio.NIVEL_BAIXO
        baixo_voce = not mudo_voce and la is not None and agora - la < 20 and pico_mic < audio.NIVEL_BAIXO
        # o softphone tocando numa saída diferente da que está sendo gravada
        atual = (g.dispositivos or {}).get("saida", "")
        outra = next((d["nome"] for d in sorted(sinais.leitor().saidas() or [], key=lambda d: -d["programa"])
                      if d["programa"] > 0.005 and d["nome"] and d["nome"] != atual), None)
        if outra and (mudo_cliente or baixo_cliente):
            return ("erro", f"Erro: o softphone toca em {self._nome_curto(outra, 22)}, mas a gravação ouve "
                    f"{self._nome_curto(atual, 22)}.",
                    ("saida", outra), "cliente")
        if mudo_cliente:
            return ("erro", "Erro: sem som do cliente há 20 s. Confira o fone ou troque a saída.",
                    ("saida", None), "cliente")
        if mudo_voce:
            return ("erro", "Erro: microfone sem som há 20 s. Confira se está ligado e sem mudo, ou troque.",
                    ("mic", None), "voce")
        if baixo_cliente:
            return ("instavel", "Instável: som do cliente baixo. O volume é equilibrado ao salvar.",
                    ("saida", None), "baixo_saida")
        if baixo_voce:
            return ("instavel", "Instável: microfone baixo. Aproxime-o ou aumente o volume no Windows.",
                    ("mic", None), "baixo_mic")
        return self._diag_normal(g)

    @staticmethod
    def _nome_curto(nome, limite=26):
        """'FxSound Speakers (FxSound Audio Enhancer)' -> 'FxSound Speakers'."""
        curto = nome.split(" (")[0] if " (" in nome else nome
        return curto if len(curto) <= limite else curto[: limite - 1] + "…"

    def _menu_dispositivos(self, lado, ancora):
        """Lista os dispositivos do lado ("mic" ou "saida") abaixo do botão `ancora`; a saída onde o
        softphone toca vem marcada. Usado pela aba Ajustes > Diagnóstico."""
        try:
            mics, saidas, _pm, _ps = audio.listar_microfones_e_saidas()
        except Exception as e:
            log.exception("Não consegui listar os dispositivos")
            self._diag_propor(("erro", f"Erro: não consegui listar os dispositivos ({e}).",
                               ("saida", None), None), time.time(), ja=True)
            return
        nomes = mics if lado == "mic" else saidas
        g = self.gravador
        atual = (g.dispositivos or {}).get("microfone" if lado == "mic" else "saida", "") if g else ""
        tocando = {d["nome"] for d in (sinais.leitor().saidas() or []) if d["programa"] > 0.005 or d["pico"] > 0.01}
        menu = tk.Menu(self.root, tearoff=0)
        if not nomes:
            menu.add_command(label="Nenhum dispositivo encontrado", state="disabled")
        for nome in nomes:
            rotulo = nome + ("   · em uso" if nome == atual else "") + \
                ("   · com som agora" if lado == "saida" and nome in tocando and nome != atual else "")
            menu.add_command(label=rotulo, command=lambda n=nome: self._trocar_dispositivo(lado, n),
                             state="disabled" if nome == atual else "normal")
        x = ancora.winfo_rootx()
        y = ancora.winfo_rooty() + ancora.winfo_height()
        try:
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()

    def _trocar_dispositivo(self, lado, nome):
        g = self.gravador
        if not g:
            return
        try:
            novo = g.trocar(microfone=nome) if lado == "mic" else g.trocar(saida=nome)
        except Exception:
            log.exception("Troca de dispositivo falhou")
            self._diag_propor(("erro", f"Erro: não consegui usar {self._nome_curto(nome)}. A gravação continua "
                               "no dispositivo anterior.", (lado, None), None), time.time(), ja=True)
            return
        log.info("Dispositivo trocado pelo analista durante a gravação: %s = %s", lado, novo)
        self.alertas.discard("cliente" if lado == "saida" else "voce")
        self.alertas.discard("baixo_" + lado)
        self.alerta_pausa_ate = time.time() + 20  # dá tempo ao áudio novo antes de avisar de novo
        self.diag_evento = None
        self._diag_propor(self._diag_normal(g, "Verificando o áudio novo: "), time.time(), ja=True)
        self.status.set(f"{'Microfone trocado' if lado == 'mic' else 'Saída trocada'} para "
                        f"{self._nome_curto(novo, 24)}. Para usar sempre: Ajustes > Áudio.")

    def _lembrete(self, ligar):
        """Lembrete do ticket: só a borda âmbar do campo."""
        self.campo_ticket.configure(style="Lembrete.TEntry" if ligar else "Ticket.TEntry")

    def _oferecer_juntar(self):
        info = self.ultima_info
        janela = self.cfg.get("juntar_janela_seg", 60)
        if (not self.cfg.get("juntar_retorno", True) or not info or info.get("ok") is False
                or (datetime.datetime.now() - info["fim"]).total_seconds() > janela):
            return
        self.juntar = False
        self.juntar_oferta = True
        self._texto_juntar()
        self.btn_juntar.grid(row=3, column=0, sticky="w", pady=(px(8), 0))

    def _texto_juntar(self):
        info = self.ultima_info
        if self.juntar:
            self.btn_juntar.configure(text=f"Juntada à ligação das {info['inicio']:%H:%M} · desfazer",
                                      style="CartaoPrim.TButton")
        else:
            self.btn_juntar.configure(text=f"Juntar com a ligação das {info['inicio']:%H:%M}",
                                      style="Cartao.TButton")

    def _alternar_juntar(self):
        info = self.ultima_info
        if not info:
            return
        self.juntar = not self.juntar
        if self.juntar and not self.ticket.get().strip() and info.get("ticket"):
            self.ticket.set(info["ticket"])
        self._texto_juntar()

    def _usar_sugestao(self):
        if self.clip_ticket:
            self.ticket.set(self.clip_ticket[0])
            self.btn_sugestao.pack_forget()

    def _verificar_clipboard(self):
        """Guarda o número de ticket copiado (por exemplo, de um sistema de tickets) para sugerir no campo."""
        if not self.cfg.get("sugerir_ticket_copiado", True):
            return
        seq = sistema.sequencia_clipboard()
        if seq is not None:
            if seq == self.clip_seq:
                return
            primeira = self.clip_seq is None
            self.clip_seq = seq
            if primeira:
                return  # o que já estava copiado ao abrir o programa não conta
        try:
            texto = self.root.clipboard_get()
        except tk.TclError:
            return
        if seq is None:  # fora do Windows: compara o texto
            if texto == self.clip_texto:
                return
            primeira = self.clip_texto is None
            self.clip_texto = texto
            if primeira:
                return
        numero = registro.extrair_ticket(texto)
        if numero:
            self.clip_ticket = (numero, time.time())

    def _verificar_gravando(self, agora):
        """A cada segundo durante a gravação: headset, canal mudo, lembrete e sugestão de ticket."""
        g = self.gravador
        decorrido = agora - self.inicio_ts
        # headset desconectado: continua no dispositivo padrão, sem perder a ligação
        mortos = g.sem_dados(3)
        if mortos and agora >= self.reabrir_em:
            self.reabrir_em = agora + 5
            try:
                desc = g.reabrir()
                log.warning("Áudio parou (%s). Gravação continua em: %s", ", ".join(mortos), desc)
                self.diag_evento = (agora + 30, ("instavel", "Instável: o fone desconectou e a gravação seguiu no "
                                                 "dispositivo padrão do Windows.",
                                                 ("saida", None), "troca"))
                self._notificar("Headset desconectado. A gravação continua no dispositivo padrão.")
            except Exception:
                log.exception("Não consegui reabrir o áudio")
                self.diag_evento = (agora + 10, ("erro", "Erro: o áudio parou e não voltou. Confira o headset ou "
                                                 "troque o dispositivo.", ("saida", None), "reabrir"))
            self._diag_propor(self.diag_evento[1], agora, ja=True)
            return
        # diagnóstico: normal, instável ou erro (só muda depois de 3 s na mesma situação)
        sinais.leitor().pedir_saidas(5)  # em que saída o softphone está tocando (para sugerir a troca)
        self._diag_propor(self._diagnosticar(g, agora, decorrido), agora)
        vazio = not self.ticket.get().strip()
        # lembrete de ticket depois de 1 minuto
        if self.cfg.get("lembrar_ticket", True) and vazio and decorrido > 60:
            self._lembrete(True)
        # sugestão de ticket copiado (até 10 min antes do início)
        c = self.clip_ticket
        if vazio and c and c[1] >= self.inicio_ts - 600 and not self.btn_sugestao.winfo_ismapped():
            self.btn_sugestao.configure(text=f"Usar o copiado: {c[0]}")
            self.btn_sugestao.pack(side="right")

    def _gerenciar_pre(self, agora):
        """Liga a pré-gravação enquanto aguarda uma ligação; desliga quando não faz sentido."""
        deve = (self.cfg.get("pre_gravacao") and self._auto_ativa() and not self.pausa and not self.gravador
                and not self.configurando and not self.saindo)
        if deve and self.pre is not None and not self.pre.vivo():
            log.warning("Pré-gravação parou de receber áudio; reabrindo.")
            self.pre.parar()
            self.pre = None
        if deve and self.pre is None and agora - self.pre_falhou_em > 60:
            try:
                self.pre = audio.PreGravador(self.cfg, self.cfg.get("pre_gravacao_seg", 5))
            except Exception:
                self.pre_falhou_em = agora
                log.exception("Pré-gravação indisponível")
        elif not deve and self.pre is not None:
            self.pre.parar()
            self.pre = None

    def _verificar_reuniao(self, agora):
        """Pausa sozinho enquanto houver uma reunião aberta (Meet, Teams, Zoom) e retoma quando fechar."""
        if not self.cfg.get("pausa_reuniao", True) or not self._auto_ativa():
            return
        titulo = sinais.leitor().reuniao()
        if titulo:
            self.reuniao_vista = agora
            if not self.pausa and titulo != self.reuniao_ignorada:
                self.pausar("Reunião", None, automatica=True, titulo=titulo)
        else:
            self.reuniao_ignorada = None
            if self.pausa and self.pausa.get("auto") and agora - self.reuniao_vista > 10:
                self.retomar(automatico=True)

    def _espaco_ok(self):
        livres = sistema.espaco_livre_mb(self.cfg["pasta"])
        dados = sistema.espaco_livre_mb(config.PASTA_DADOS)
        menor = min(x for x in (livres, dados, 10 ** 9) if x is not None)
        if menor < 100:
            self.status.set(f"Disco quase cheio ({menor} MB livres). Libere espaço para gravar.")
            self._notificar("Disco quase cheio: a gravação não foi iniciada.")
            log.error("Gravação não iniciada: só %d MB livres.", menor)
            return False
        if menor < 1024 and time.time() - self.aviso_disco_em > 3600:
            self.aviso_disco_em = time.time()
            horas = menor / (self.cfg["mp3_kbps"] * 2 * 3600 / 8 / 1024 + 0.5)
            self._notificar(f"Pouco espaço em disco: {menor} MB livres.")
            log.warning("Pouco espaço em disco: %d MB livres (cerca de %.0f h).", menor, horas)
        return True

    # ------------------------------------------------- ao abrir: recuperar e LGPD
    def verificar_ao_abrir(self):
        try:
            achadas = recuperacao.interrompidas(ativa=self.pasta_tmp)
        except Exception:
            log.exception("Falha ao procurar gravações interrompidas")
            achadas = []
        if achadas:
            self.perguntar_recuperacao(achadas)
        else:
            self.verificar_lgpd()

    def perguntar_recuperacao(self, achadas):
        win, q = self._dialogo("Gravação não salva", 400, 200)
        if len(achadas) == 1:
            a = achadas[0]
            texto = (f"A gravação de {a['inicio']:%d/%m às %H:%M} ({_mmss(a['duracao'])}) não foi salva. "
                     "O programa fechou antes de terminar.")
        else:
            texto = f"{len(achadas)} gravações não foram salvas porque o programa fechou antes de terminar."
        ttk.Label(q, text="Recuperar gravação?", style="Negrito.TLabel").pack(anchor="w")
        ttk.Label(q, text=texto, style="Suave.TLabel", wraplength=px(360), justify="left").pack(anchor="w",
                                                                                         pady=(px(4), 0))
        linha = ttk.Frame(q)
        linha.pack(fill="x", side="bottom")

        def escolher(acao):
            win.destroy()
            if acao == "recuperar":
                for a in achadas:
                    self._recuperar(a)
            elif acao == "descartar":
                for a in achadas:
                    shutil.rmtree(a["pasta"], ignore_errors=True)
                log.info("Gravações interrompidas descartadas pelo usuário: %d", len(achadas))
            self.verificar_lgpd()

        ttk.Button(linha, text="Recuperar", style="Primario.TButton",
                   command=lambda: escolher("recuperar")).pack(side="right")
        ttk.Button(linha, text="Descartar", command=lambda: escolher("descartar")).pack(side="right", padx=px(6))
        ttk.Button(linha, text="Depois", command=lambda: escolher("depois")).pack(side="left")
        win.protocol("WM_DELETE_WINDOW", lambda: escolher("depois"))

    def _recuperar(self, a):
        self.pendentes += 1
        self._estado_ocioso()
        self.status.set("Recuperando a gravação...")

        def trabalho():
            try:
                if not recuperacao.preparar_para_recuperar(a["pasta"]):
                    raise RuntimeError("sem áudio aproveitável")
                arquivo, _avisos = audio.finalizar_gravacao(
                    a["pasta"], self.cfg, a["info"].get("ticket", ""), a["inicio"], a["fim"], {}, "recuperada",
                    notas=("Recuperada depois de o programa fechar.",))
                self.ultima = arquivo
                self.eventos.put(("status", f"Recuperada: {os.path.basename(arquivo)}"))
                log.info("Gravação recuperada: %s", arquivo)
            except Exception as e:
                log.exception("Falha ao recuperar %s", a["pasta"])
                self.eventos.put(("status", f"Não consegui recuperar a gravação ({e}). Os arquivos continuam em "
                                            f"{a['pasta']}."))
            finally:
                self.eventos.put(("salvo", None))
        threading.Thread(target=trabalho, daemon=True).start()

    def verificar_lgpd(self, perguntar=True):
        """Prazo de guarda: exclui sozinho ou pergunta, conforme Ajustes > LGPD."""
        self.ultima_lgpd = time.time()
        modo, dias = self.cfg.get("retencao_modo", "perguntar"), self.cfg.get("retencao_dias", 90)
        if modo == "desligado":
            return
        try:
            lista = registro.vencidas(self.cfg, dias)
        except OSError:
            log.exception("Falha ao verificar o prazo de guarda")
            return
        if not lista:
            return
        tamanho = registro.tamanho_legivel(sum(t for _c, _d, t in lista))
        if modo == "automatico":
            self._excluir_vencidas(lista, dias)
            return
        hoje = datetime.date.today().isoformat()
        if not perguntar or self.cfg.get("retencao_adiada_ate", "") > hoje:  # adiado até amanhã: pergunta de novo amanhã
            return
        win, q = self._dialogo("Prazo de guarda (LGPD)", 420, 210)
        ttk.Label(q, text=f"{len(lista)} gravações passaram de {dias} dias", style="Negrito.TLabel").pack(anchor="w")
        ttk.Label(q, text=f"Somam {tamanho}. A mais antiga é de {lista[0][1]:%d/%m/%Y}. A exclusão é definitiva "
                  "(não passa pela Lixeira) e fica anotada no registro.", style="Suave.TLabel",
                  wraplength=px(380), justify="left").pack(anchor="w", pady=(px(4), 0))
        linha = ttk.Frame(q)
        linha.pack(fill="x", side="bottom")

        def escolher(acao):
            win.destroy()
            if acao == "excluir":
                self._excluir_vencidas(lista, dias)
            elif acao == "depois":
                self.cfg["retencao_adiada_ate"] = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
                try:
                    config.salvar(self.cfg)
                except OSError:
                    pass

        ttk.Button(linha, text="Excluir agora", style="Perigo.TButton",
                   command=lambda: escolher("excluir")).pack(side="right")
        ttk.Button(linha, text="Lembrar amanhã", command=lambda: escolher("depois")).pack(side="right", padx=px(6))
        win.protocol("WM_DELETE_WINDOW", lambda: escolher("depois"))

    def _excluir_vencidas(self, lista, dias):
        feitas, total, erros = registro.excluir(self.cfg, lista, dias)
        msg = f"{feitas} gravações com mais de {dias} dias excluídas ({registro.tamanho_legivel(total)})."
        log.info("Prazo de guarda: %s Erros: %s", msg, erros or "nenhum")
        self.status.set(msg + (f" {len(erros)} não puderam ser excluídas." if erros else ""))
        if feitas:
            self._notificar(msg)

    def abrir_lista(self):
        def mudou(antigo, novo):
            if self.ultima and os.path.normcase(self.ultima) == os.path.normcase(antigo):
                self.ultima = novo
        self.janela_lista = JanelaGravacoes(self.root, self.cfg, ao_mudar=mudou)

    # ----------------------------------------------------------------- pausa
    def _texto_pausa(self):
        p = self.pausa
        if p.get("auto"):
            return "Pausado: reunião aberta. Volta quando ela fechar."
        if not p["ate"]:
            return f"Pausado ({p['motivo']}) até retomar"
        faltam = max(0, int((p["ate"] - datetime.datetime.now()).total_seconds()))
        if faltam >= 3600:
            resto = f"{faltam // 3600} h {faltam % 3600 // 60:02d} min"
        elif faltam >= 60:
            resto = f"{(faltam + 59) // 60} min"
        else:
            resto = f"{faltam} s"
        return f"Pausado ({p['motivo']}) até {p['ate']:%H:%M} · faltam {resto}"

    def _atualizar_pausa_ui(self):
        sem_auto = config.apps_para_detectar(self.cfg) is None
        if self.pausa:
            self.info.set(self._texto_pausa())
            self.lbl_info.configure(style="AlertaCor.TLabel")
            self.btn_pausa.configure(text="Retomar", style="Primario.TButton")
            self.btn_pausa.state(["!disabled"])
            if self.pausa["ate"]:
                self.btn_mais.pack(side="right")  # na linha da chave
            else:
                self.btn_mais.pack_forget()
        else:
            self.info.set(texto_automatico(self.cfg))
            self.lbl_info.configure(style="Pequeno.TLabel")
            self.btn_pausa.configure(text="Pausar", style="TButton")
            self.btn_pausa.state(["disabled"] if sem_auto else ["!disabled"])
            self.btn_mais.pack_forget()
        if hasattr(self, "btn_detectar"):
            self.btn_detectar.state(["disabled"] if sem_auto else ["!disabled"])
        if hasattr(self, "var_auto"):
            self.var_auto.set(self._auto_ativa())
        self._estado_ocioso()

    def clique_pausa(self):
        if self.pausa:
            self.retomar()
        else:
            self.janela_pausa = PainelPausa(self.root, self.pausar)

    def forcar_deteccao(self):
        """Botão Detectar agora: tira a pausa, reinicia a detecção e, se o softphone
        estiver tocando, já começa a gravar."""
        if config.apps_para_detectar(self.cfg) is None:
            self.status.set("A detecção automática está desligada. Ligue a chave no topo da janela.")
            return
        if self.gravador:
            self.status.set("Já está gravando.")
            return
        if self.pausa:
            self.retomar()
        self.monitor.reiniciar()
        agora = time.time()
        _t, apps, som = sinais.leitor().agora()
        self.monitor.atualizar(agora, apps, som)
        log.info("Detecção reiniciada pelo usuário (botão Detectar agora).")
        if som is None:
            self.status.set("O Windows não informou o som dos programas. Use Iniciar gravação.")
        elif self.monitor.tocando_agora(agora, 3):
            log.info("Ligação detectada: forçada pelo usuário (softphone tocando).")
            self.iniciar("automático")
        else:
            self.status.set("Detecção reiniciada. A gravação começa assim que o softphone tocar som.")

    def estender_pausa(self, minutos):
        if self.pausa and self.pausa["ate"]:
            self.pausa["ate"] += datetime.timedelta(minutes=minutos)
            log.info("Pausa estendida em %d min (até %s).", minutos, f"{self.pausa['ate']:%H:%M}")
            self._atualizar_pausa_ui()

    def pausar(self, motivo, minutos, automatica=False, titulo=""):
        if config.apps_para_detectar(self.cfg) is None:
            self.status.set("A gravação automática já está desligada.")
            return
        agora = datetime.datetime.now()
        ate = agora + datetime.timedelta(minutes=minutos) if minutos else None
        self.pausa = {"motivo": motivo, "ate": ate, "desde": agora, "auto": automatica, "titulo": titulo}
        log.info("Pausa: %s (%s).", motivo, f"reunião aberta: {titulo}" if automatica else
                 (f"até {ate:%H:%M}" if ate else "até retomar"))
        if automatica:
            self._notificar("Reunião aberta: gravação automática pausada até ela fechar.")
        self.status.set("Gravação automática pausada. Ligações não serão gravadas sozinhas.")
        self._atualizar_pausa_ui()
        if self.gravador and self.origem == "automático":
            self._perguntar_gravacao_em_andamento(motivo)

    def retomar(self, automatico=False):
        if not self.pausa:
            return
        motivo = self.pausa["motivo"]
        minutos = int((datetime.datetime.now() - self.pausa["desde"]).total_seconds() // 60)
        if self.pausa.get("auto") and not automatico:
            # retomada à mão durante a reunião: não pausar de novo por causa da mesma janela
            self.reuniao_ignorada = sinais.leitor().reuniao()
        self.pausa = None
        # volta a detectar do zero, sem bloqueio: a próxima ligação já é gravada
        self.monitor.reiniciar()
        log.info("Pausa encerrada (%s, %d min, %s).", motivo, minutos,
                 "tempo esgotado" if automatico else "retomada pelo usuário")
        self.status.set(f"Gravação automática retomada (fim da pausa: {motivo})." if automatico
                        else "Gravação automática retomada.")
        self._bip("inicio")
        if automatico:
            self._notificar(f"Fim da pausa ({motivo}). As ligações voltam a ser gravadas.")
            if self.status.get().startswith("Gravação automática retomada (fim da pausa: Reunião"):
                self.status.set("Reunião encerrada: gravação automática retomada.")
        self._atualizar_pausa_ui()

    def _dialogo(self, titulo, largura, altura):
        win = ui.janela(self.root, titulo, largura, altura, topo=True)  # perguntas: sempre à vista
        quadro = ttk.Frame(win, padding=px(16))
        quadro.pack(fill="both", expand=True)
        return win, quadro

    def _perguntar_gravacao_em_andamento(self, motivo):
        win, q = self._dialogo("Gravação em andamento", 380, 170)
        ttk.Label(q, text="Há uma gravação automática em andamento", style="Negrito.TLabel").pack(anchor="w")
        ttk.Label(q, text=f"Se ela começou por causa da pausa ({motivo.lower()}), descarte. "
                  "Se é uma ligação de cliente, continue gravando.", style="Suave.TLabel",
                  wraplength=px(340), justify="left").pack(anchor="w", pady=(px(4), 0))
        linha = ttk.Frame(q)
        linha.pack(fill="x", side="bottom")

        def escolher(descartar):
            if win.winfo_exists():
                win.destroy()
            if descartar and self.gravador and self.origem == "automático":
                self.descartar_gravacao()

        ttk.Button(linha, text="Continuar gravando", style="Primario.TButton",
                   command=lambda: escolher(False)).pack(side="right")
        ttk.Button(linha, text="Descartar", command=lambda: escolher(True)).pack(side="right", padx=px(6))
        win.protocol("WM_DELETE_WINDOW", lambda: escolher(False))

    def descartar_gravacao(self):
        g = self.gravador
        if not g:
            return
        pasta = self.pasta_tmp
        self.monitor.parou(manual=True)
        self.gravador = self.inicio = None
        if self.monitor_pendente:
            self._aplicar_monitor_novo()
        try:
            g.parar()
        except Exception:
            log.exception("Erro ao parar a gravação")
        shutil.rmtree(pasta, ignore_errors=True)
        self._extras_gravando(False)
        if self.janela_ticket is not None:
            try:
                if self.janela_ticket.winfo_exists():
                    self.janela_ticket.destroy()
            except Exception:
                pass
            self.janela_ticket = None
        self._bip("fim")
        self.ticket.set("")
        log.info("Gravação em andamento descartada pelo usuário (pausa).")
        self.status.set("Gravação descartada.")
        self._estado_ocioso()

    def definir_estado(self, nome):
        if nome == "gravando":
            self.btn.configure(text="Parar gravação", style="PerigoGrande.TButton")
            if self.inicio:
                self.lbl_origem.configure(text=self.origem)
        else:
            self.btn.configure(text="Iniciar gravação", style="PrimarioGrande.TButton")
            self.lbl_origem.configure(text="")
        if nome == self.estado_atual:
            return
        self.estado_atual = nome
        self.lbl_estado.configure(text=ESTADOS[nome])
        if nome != "gravando":
            self._diag_parado(nome)
        self.cartao.configure(style=ui.estilo_estado(self.root, nome))
        if self.bandeja is not None:
            try:
                self._icone_bandeja()
                self.bandeja.title = f"Gravador Estéreo - {ESTADOS[nome]}"
            except Exception:
                pass

    def _estado_ocioso(self):
        if self.gravador:
            return
        if self.pendentes:
            self.definir_estado("salvando")
        else:
            self.definir_estado("pausado" if self.pausa else "pronto")
            self.tempo.set("00:00")

    # ------------------------------------------------------------- assistente
    def abrir_assistente(self):
        if self.configurando:
            return
        if self.gravador:
            self.status.set("Termine a gravação antes de configurar.")
            return
        self.configurando = True
        self.mostrar()

        def fechar():
            self.configurando = False

        self.janela_assistente = Assistente(self.root, self.cfg, self.aplicar_config, ao_fechar=fechar)

    def _auto_ativa(self):
        return self.cfg.get("inicio_automatico", True) and self.cfg["modo"] != "manual"

    def _trocar_auto(self):
        ligar = self.var_auto.get()
        self.cfg["inicio_automatico"] = ligar
        if ligar and self.cfg["modo"] == "manual":
            self.cfg["modo"] = "detectar"
        if ligar:
            self.monitor.reiniciar()
        else:
            self.pausa = None  # sem detecção, não há o que pausar
        try:
            config.salvar(self.cfg)
        except OSError:
            log.exception("Falha ao salvar a configuração")
        log.info("Detecção automática %s pelo usuário.", "ligada" if ligar else "desligada")
        self.status.set("A gravação começa sozinha quando o softphone tocar." if ligar else
                        "Detecção desligada. Grave pelo botão ou Ctrl+Alt+G.")
        self._atualizar_pausa_ui()

    def abrir_configuracoes(self, pagina="disparos"):
        if self.configurando:
            if getattr(self, "janela_ajustes", None) is not None and self.janela_ajustes.win.winfo_exists():
                self.janela_ajustes.ir_para(pagina)
                self.janela_ajustes.win.lift()
            return
        self.configurando = True
        self.mostrar()
        gravando = bool(self.gravador)
        estado_atalhos = dict(self.atalhos.estado)
        if not gravando:  # gravando, os atalhos seguem ativos (para parar) e a captura fica bloqueada
            self.atalhos.parar()  # libera as combinações para a captura de teclas em Programa

        def fechar():
            self.configurando = False
            self._registrar_atalhos()

        self.janela_ajustes = CentralConfiguracoes(self.root, self.cfg, self.aplicar_config, ao_fechar=fechar,
                             abrir_assistente=self.abrir_assistente, ultima_gravacao=self.ultima,
                             estado_atalhos=estado_atalhos, pagina=pagina, gravando=gravando,
                             diagnostico=self)

    def aplicar_config(self, novo, iniciar_com_windows):
        self.configurando = False
        self.cfg.clear()
        self.cfg.update(novo)
        try:
            os.makedirs(self.cfg["pasta"], exist_ok=True)
            config.salvar(self.cfg)
        except OSError as e:
            self.status.set(f"Não consegui salvar a configuração: {e}")
            log.exception("Falha ao salvar configuração")
            return
        try:
            sistema.definir_inicio_windows(iniciar_com_windows)
        except OSError:
            log.exception("Falha ao ajustar início com o Windows")
        self.root.attributes("-topmost", self.cfg.get("manter_na_frente", True))
        ui.aplicar(self.root, self.cfg.get("tema", "claro"))
        sinais.leitor().palavras_reuniao = tuple(self.cfg.get("palavras_reuniao", []))
        sinais.leitor().programas_alvo = tuple(config.apps_para_detectar(self.cfg) or ())
        if self.pre is not None:  # reabre com os dispositivos novos
            self.pre.parar()
            self.pre = None
        self._registrar_atalhos()  # sempre: os atalhos ficam suspensos enquanto os ajustes estão abertos
        if self.gravador:
            # trocar o detector agora faria perder o fim da ligação em andamento
            self.monitor_pendente = True
        else:
            self._aplicar_monitor_novo()
        if config.apps_para_detectar(self.cfg) is None:
            self.pausa = None
        self._atualizar_pausa_ui()
        self.status.set("Configuração salva. Microfone, saída e detecção valem a partir da próxima ligação."
                        if self.gravador else "Configuração salva.")
        log.info("Configuração salva: mic=%r saida=%r modo=%s apps=%s pasta=%r",
                 self.cfg["microfone"], self.cfg["saida"], self.cfg["modo"], self.cfg["apps_ligacao"],
                 self.cfg["pasta"])

    def _aplicar_monitor_novo(self):
        self.monitor_pendente = False
        self.monitor = self._novo_monitor()
        self.monitor.suprimir()  # não gravar uma ligação de teste (ou a que acabou) que ainda esteja aberta

    # --------------------------------------------------------------- gravação
    def pedir_ticket_durante(self):
        win, q = self._dialogo("Número do ticket", 320, 150)
        ttk.Label(q, text="Qual é o número do ticket?", style="Negrito.TLabel").pack(anchor="w")
        ent = ttk.Entry(q, textvariable=self.ticket, font=self.root.fontes["ticket"], style="Ticket.TEntry")
        ent.pack(fill="x", pady=px(8))
        ent.bind("<Return>", lambda e: win.destroy())
        ttk.Button(q, text="OK", style="Primario.TButton", command=win.destroy).pack(anchor="e")
        win.after(100, ent.focus_force)
        self.janela_ticket = win

    def pedir_ticket_final(self, inicio, concluir, atual="", copiado="", duracao=None):
        """Confirma o ticket depois da ligação SEM travar o programa (a próxima ligação continua sendo
        detectada): informar o ticket, usar o número copiado ou deixar sem ticket. Sem resposta no tempo
        configurado, salva com o ticket do campo (se havia) ou como 'Sem ticket'."""
        feito = {"ok": False}
        win, q = self._dialogo("Ticket da ligação", 400, 200 if copiado else 180)

        def fim(numero):
            if feito["ok"]:
                return
            feito["ok"] = True
            if fim in self.finalizadores:
                self.finalizadores.remove(fim)
            try:
                if win.winfo_exists():
                    win.destroy()
            except Exception:
                pass
            concluir(numero)

        self.finalizadores.append(fim)
        win.protocol("WM_DELETE_WINDOW", lambda: fim(""))
        espera = self.cfg.get("ticket_espera_min", 3)
        dur = f" ({audio._mmss(duracao)})" if duracao else ""
        ttk.Label(q, text=f"Ligação das {inicio:%H:%M} encerrada{dur}", style="Negrito.TLabel").pack(anchor="w")
        padrao = f"com o ticket {atual}" if atual else "sem ticket"
        ttk.Label(q, text="Confirme o ticket para salvar." +
                  (f" Sem resposta em {espera} min, salva {padrao}." if espera else ""),
                  style="Suave.TLabel", wraplength=px(360), justify="left").pack(anchor="w")
        var = tk.StringVar(value=atual)
        linha_campo = ttk.Frame(q)
        linha_campo.pack(fill="x", pady=(px(8), 0))
        ttk.Button(linha_campo, text="Salvar", style="Primario.TButton",
                   command=lambda: fim(var.get())).pack(side="right", padx=(px(6), 0))
        ent = ttk.Entry(linha_campo, textvariable=var, font=self.root.fontes["ticket"], style="Ticket.TEntry")
        ent.pack(side="left", fill="x", expand=True)
        ent.bind("<Return>", lambda e: fim(var.get()))
        linha = ttk.Frame(q)
        linha.pack(fill="x", side="bottom")
        if copiado:
            ttk.Button(linha, text=f"Usar o copiado: {copiado}",
                       command=lambda: fim(copiado)).pack(side="left")
        ttk.Button(linha, text="Deixar sem ticket", command=lambda: fim("")).pack(side="right")
        win.after(100, lambda: (ent.focus_force(), ent.icursor("end")))
        if espera:
            win.after(espera * 60_000, lambda: fim(atual))

    def iniciar(self, origem):
        if self.gravador or self.saindo:
            return
        if not self._espaco_ok():
            if origem == "automático":
                self.monitor.suprimir()
            return
        inicio = datetime.datetime.now()
        pasta = recuperacao.criar_pasta(inicio, origem)
        pre = None
        if self.pre is not None:  # os últimos segundos antes da detecção entram no começo
            pre = self.pre.parar()
            self.pre = None
        g = audio.Gravador(self.cfg)
        try:
            g.iniciar(pasta, pre=pre)
        except Exception as e:
            shutil.rmtree(pasta, ignore_errors=True)
            self.status.set(f"Não foi possível iniciar a gravação: {e}")
            log.exception("Falha ao iniciar gravação (%s)", origem)
            if origem == "automático":
                self.monitor.suprimir()  # não insistir até a ligação acabar
            return
        if g.pre_seg:
            inicio -= datetime.timedelta(seconds=g.pre_seg)
            info = recuperacao.ler_info(pasta)
            info["inicio"] = inicio.isoformat(timespec="seconds")
            recuperacao.salvar_info(pasta, info)
        self.gravador, self.pasta_tmp, self.inicio, self.origem = g, pasta, inicio, origem
        self.inicio_ts = time.time() - g.pre_seg
        self.monitor.iniciou(time.time(), origem == "automático")
        self.avisou_fim = False
        self.cortar_final = 0
        self.alertas = set()
        self.ticket.set("")
        self.definir_estado("gravando")
        self._extras_gravando(True)
        self._oferecer_juntar()
        self.status.set(f"Começou às {self.inicio:%H:%M}.")  # dispositivos: no diagnóstico
        log.info("Gravação iniciada (%s). Mic=%r Saída=%r%s", origem, g.dispositivos["microfone"],
                 g.dispositivos["saida"], f" (+{g.pre_seg:.1f} s de pré-gravação)" if g.pre_seg else "")
        self._bip("inicio")
        if self.cfg.get("pedir_ticket_inicio"):
            self.pedir_ticket_durante()

    def parar(self, automatico=False, motivo="", por_silencio=False):
        g = self.gravador
        if not g:
            return
        # parada manual: não regravar a mesma ligação
        self.monitor.parou(manual=not automatico, por_silencio=por_silencio)
        cortar = max(0, self.monitor.silencio_usado - 3) if por_silencio else 0
        descartar = self.origem == "automático" and self.cfg.get("descartar_sem_voz", True)
        fim_hora = datetime.datetime.now()
        inicio, pasta, origem = self.inicio, self.pasta_tmp, self.origem
        self.gravador = self.inicio = None
        if self.monitor_pendente:
            self._aplicar_monitor_novo()
        try:
            g.parar()
        except Exception:
            log.exception("Erro ao parar a gravação")
        self._extras_gravando(False)
        anterior = self.ultima_info if self.juntar else None
        self.juntar = False
        info = {"inicio": inicio, "fim": fim_hora, "ticket": "", "pronto": threading.Event(), "ok": None}
        self.ultima_info = info
        notas = tuple(f"Áudio continuou em {d} às {datetime.datetime.fromtimestamp(t):%H:%M} "
                      "(headset desconectado)." for t, d in g.trocas)
        if g.pre_seg:
            notas += (f"Inclui {g.pre_seg:.0f} s antes da detecção.",)
        self._bip("fim")
        log.info("Gravação parada (%s%s). Duração %s.", "automático" if automatico else "manual",
                 f": {motivo}" if motivo else "", _mmss((fim_hora - inicio).total_seconds()))
        if self.janela_ticket is not None:
            try:
                if self.janela_ticket.winfo_exists():
                    self.janela_ticket.destroy()
            except Exception:
                pass
            self.janela_ticket = None
        self.pendentes += 1
        self.definir_estado("salvando")
        self.tempo.set(_mmss((fim_hora - inicio).total_seconds()))

        def salvar(numero):
            numero = audio.limpar_ticket(numero)
            self.status.set("Salvando a gravação...")

            def trabalho():
                info["ok"] = False
                try:
                    juntar_com = None
                    if anterior is not None:
                        anterior["pronto"].wait(180)  # a anterior pode ainda estar sendo salva
                        meta = recuperacao.ler_recente()
                        if anterior.get("ok") and meta and meta.get("arquivo") == anterior.get("arquivo"):
                            juntar_com = meta
                        else:
                            log.warning("Não deu para juntar com a gravação anterior; salvando separada.")
                    arquivo, avisos = audio.finalizar_gravacao(
                        pasta, self.cfg, numero, inicio, fim_hora, g.dispositivos or {}, origem,
                        progresso=lambda m: self.eventos.put(("status", m)),
                        cortar_final_seg=cortar, descartar_sem_voz=descartar and juntar_com is None,
                        juntar_com=juntar_com, notas=notas)
                    if arquivo is None:
                        log.info("Gravação %s", avisos[0])
                        self.eventos.put(("status", "Gravação descartada: ninguém falou no microfone "
                                                    "(toque sem atendimento)."))
                        return
                    meta = recuperacao.ler_recente() or {}
                    info.update(ok=True, arquivo=meta.get("arquivo"), ticket=meta.get("ticket", numero))
                    self.ultima = arquivo
                    rotulo = f"Ticket {info['ticket']}" if info["ticket"] else "Sem ticket"
                    msg = f"Salvo: {os.path.basename(arquivo)}"
                    if juntar_com:
                        msg = f"Juntada à ligação anterior: {os.path.basename(arquivo)}"
                    if avisos:
                        msg += "\nAtenção: " + "; ".join(avisos) + "."
                    self.eventos.put(("status", msg))
                    self.eventos.put(("ultima", f"Última: {os.path.basename(arquivo)}"))
                    self.eventos.put(("notificar", f"Salvo: {rotulo} ({_mmss((fim_hora - inicio).total_seconds())})."
                                                   " Clique em Gravações para ouvir ou corrigir."))
                    log.info("Salvo: %s %s", arquivo, avisos or "")
                except Exception as e:
                    log.exception("Falha ao salvar a gravação de %s", pasta)
                    self.eventos.put(("status", f"Erro ao salvar. A gravação será oferecida para recuperação "
                                                f"na próxima abertura. ({e})"))
                finally:
                    info["pronto"].set()
                    self.eventos.put(("salvo", None))
            threading.Thread(target=trabalho, daemon=True).start()

        numero = audio.limpar_ticket(self.ticket.get())
        if not numero and anterior is not None and anterior.get("ticket"):
            numero = anterior["ticket"]  # retorno juntado: herda o ticket da anterior
        self.ticket.set("")  # campo limpo para a próxima ligação
        sem_voz = descartar and g.ultima_voz_analista() is None
        perguntar = self.cfg.get("perguntar_ticket_final", True)
        confirmar = self.cfg.get("confirmar_ticket_fim", True)
        c = self.clip_ticket  # número copiado durante a ligação ou até 10 min antes dela
        copiado = c[0] if (c and self.cfg.get("sugerir_ticket_copiado", True) and c[1] >= self.inicio_ts - 600
                           and c[0] != numero) else ""
        if self.saindo or sem_voz or not perguntar or (numero and not confirmar):
            salvar(numero)
        else:
            self.status.set("Aguardando o número do ticket...")
            self.pedir_ticket_final(inicio, salvar, atual=numero, copiado=copiado,
                                    duracao=(fim_hora - inicio).total_seconds())

    def alternar(self, origem="manual"):
        if self.gravador:
            self.parar()
        else:
            self.iniciar(origem)

    # ----------------------------------------------------------------- janela
    def abrir_gravacoes(self):
        if self.ultima and os.path.exists(self.ultima):
            sistema.mostrar_arquivo(self.ultima)
        else:
            os.makedirs(self.cfg["pasta"], exist_ok=True)
            sistema.abrir_no_explorer(self.cfg["pasta"])

    def mostrar(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def esconder(self):
        if self.bandeja is None:
            self.sair()
            return
        self.root.withdraw()

    def sair(self):
        self.saindo = True
        if self.pre is not None:
            self.pre.parar()
            self.pre = None
        if self.gravador:
            self.parar()
        for fim in list(self.finalizadores):
            fim("")

    # ------------------------------------------------------------------ ciclo
    def ciclo(self):
        try:
            self._processar_eventos()
            if self.saindo and not self.gravador and self.pendentes == 0:
                self.atalhos.parar()
                if self.bandeja is not None:
                    try:
                        self.bandeja.stop()
                    except Exception:
                        pass
                log.info("Gravador encerrado.")
                self.root.destroy()
                return
            if self.gravador and self.inicio:
                self.tempo.set(_mmss((datetime.datetime.now() - self.inicio).total_seconds()))
                # ponto "ao vivo": pisca a cada meio segundo enquanto grava
                ui.ponto_piscar(self.root, int(time.time() * 2) % 2 == 0)
            agora_s = time.time()
            if agora_s - self.ultimo_seg >= 1:
                self.ultimo_seg = agora_s
                if self.gravador and self.inicio:
                    self._verificar_gravando(agora_s)
                self._verificar_clipboard()
                self._gerenciar_pre(agora_s)
                self._verificar_reuniao(agora_s)
                if agora_s - self.ultima_limpeza > 60:
                    self.ultima_limpeza = agora_s
                    recuperacao.limpar_recente(10)
                if agora_s - self.ultima_lgpd > 6 * 3600 and self.cfg["assistente_concluido"]:
                    self.verificar_lgpd()
            if self.pausa and self.pausa["ate"] and datetime.datetime.now() >= self.pausa["ate"]:
                self.retomar(automatico=True)
            elif self.pausa:
                self.info.set(self._texto_pausa())
            self._verificar_automatico()
        except Exception:
            # um erro aqui não pode parar a detecção das próximas ligações
            log.exception("Erro no ciclo principal")
        self.root.after(250, self.ciclo)

    def _processar_eventos(self):
        while True:
            try:
                item = self.eventos.get_nowait()
            except queue.Empty:
                return
            if item == "atalho":
                self.alternar("atalho")
            elif item == "mostrar":
                self.mostrar()
            elif item == "pasta":
                self.abrir_gravacoes()
            elif item == "sair":
                self.sair()
            elif item == "pausa_rapida":
                if self.pausa:
                    self.retomar()
                else:
                    self.pausar("Outro", self.cfg.get("pausa_atalho_min", 0) or None)
            elif item == "retomar":
                self.retomar()
            elif item == "detectar":
                self.forcar_deteccao()
            elif isinstance(item, tuple) and item[0] == "pausar":
                self.pausar(*item[1])
            else:
                tipo, valor = item
                if tipo == "status":
                    self.status.set(valor)
                elif tipo == "ultima":
                    self.ultima_txt.set(valor)
                elif tipo == "notificar":
                    self._notificar(valor)
                elif tipo == "salvo":
                    self.pendentes = max(0, self.pendentes - 1)
                    self._estado_ocioso()

    def _novo_monitor(self):
        limiar, segundos = config.SENSIBILIDADES.get(self.cfg.get("sensibilidade", "normal"),
                                                     config.SENSIBILIDADES["normal"])
        return deteccao.MonitorLigacao(
            config.apps_para_detectar(self.cfg) or [],
            segura_microfone=self.cfg.get("segura_microfone"),
            espera_fim_seg=self.cfg["espera_fim_seg"],
            silencio_fim_seg=self.cfg["silencio_fim_seg"],
            silencio_fim_ativo_seg=max(60, self.cfg["silencio_fim_seg"] * 2),
            parar_sozinho=self.cfg.get("parar_sozinho", False),
            limite_seguranca_seg=self.cfg.get("limite_seguranca_min", 10) * 60,
            limiar_som=limiar, segundos_com_som=segundos,
            iniciar_pelo_microfone=self.cfg.get("iniciar_pelo_microfone", True),
            aviso_fim_seg=self.cfg.get("aviso_fim_seg", 90))

    def _verificar_automatico(self):
        agora = time.time()
        if agora - self.ultimo_auto < 1:
            return
        self.ultimo_auto = agora
        # com os Ajustes abertos a detecção para, exceto durante uma gravação (o fim continua valendo)
        if config.apps_para_detectar(self.cfg) is None or (self.configurando and not self.gravador) or self.saindo:
            self.sinal.set("" if not self.configurando else "Detecção parada durante a configuração")
            return
        lido_em, apps, som = sinais.leitor().ultimo()
        if not lido_em:
            return  # primeira leitura ainda não chegou
        g = self.gravador
        decisao = self.monitor.atualizar(
            agora, apps, som,
            ultima_voz_analista=g.ultima_voz_analista() if g else None,
            ultimo_som_saida=g.ultimo_som_saida() if g else None)
        m = self.monitor

        # registra no log só quando algum sinal muda (para diagnóstico)
        com_som = sum(m.historico_som) >= m.segundos_com_som
        estado_sinais = (m.mic_aberto, com_som, m.sessao_ativa, som is None)
        if estado_sinais != self.sinais_antes:
            log.info("Sinais: microfone do softphone %s; som do softphone %s; saída de áudio %s%s. "
                     "Programas no microfone: %s",
                     "aberto" if m.mic_aberto else "fechado", "tocando" if com_som else "em silêncio",
                     "aberta" if m.sessao_ativa else "fechada",
                     " (som dos programas indisponível)" if som is None else "",
                     [deteccao.nome_programa(a) for a in apps])
            self.sinais_antes = estado_sinais
        # o que o gravador está ouvindo agora (linha de diagnóstico na janela)
        if som is None:
            self.sinal.set("Som dos programas indisponível nesta máquina")
        else:
            alvo = ", ".join(config.apps_para_detectar(self.cfg) or []) or "qualquer programa"
            estado = "● tocando" if m.tocando_agora(agora, 2) else "○ em silêncio"
            extra = " · aguardando fim" if m.suprimido and not self.gravador else ""
            self.sinal.set(f"{alvo}: {estado}{extra}")
        if m.mudou_segura:
            m.mudou_segura = False
            log.info("O softphone mantém o microfone aberto o tempo todo. Passando a usar o som da ligação.")
            self.cfg["segura_microfone"] = True
            try:
                config.salvar(self.cfg)
            except OSError:
                pass

        # a pausa só impede gravações novas; a que está em andamento termina normalmente
        if (self.gravador and self.origem == "automático" and not m.parar_sozinho
                and self.cfg.get("aviso_fim", True) and m.parece_encerrada and not self.avisou_fim):
            self.avisou_fim = True
            log.info("A ligação parece ter terminado (%s); aguardando o analista parar.", m.motivo_fim or "sinais")
            self.status.set("A ligação parece ter terminado. Clique em Parar gravação (Ctrl+Alt+G).")
            self._bip("fim")
            self._notificar("A ligação parece ter terminado. Pare a gravação para salvar.")
        elif self.gravador and not m.parece_encerrada:
            self.avisou_fim = False
        if decisao == "iniciar" and not self.gravador and not self.pausa:
            log.info("Ligação detectada: %s.", m.motivo)
            self.iniciar("automático")
        elif decisao == "parar" and self.gravador and self.origem == "automático":
            self.parar(automatico=True, motivo=m.motivo, por_silencio=m.silencio_usado > 0)

    def executar(self):
        self.root.after(250, self.ciclo)
        self.root.mainloop()


# ------------------------------------------------------------------ painel de pausa
OPCOES_PAUSA = (
    # motivo, tempo sugerido (min; None = até retomar)
    ("Reunião", 60),
    ("Intervalo", 15),
    ("Almoço", 60),
    ("Outro", 30),
)
DURACOES_PAUSA = (("15 min", 15), ("30 min", 30), ("1 h", 60), ("2 h", 120), ("Até retomar", None))


class PainelPausa:
    """Motivo e tempo da pausa, com o horário de volta já calculado."""

    def __init__(self, master, ao_pausar):
        self.ao_pausar = ao_pausar
        self.win = win = ui.janela(master, "Pausar gravação automática", 420, 250)
        q = ttk.Frame(win, padding=px(16))
        q.pack(fill="both", expand=True)
        win.bind("<Escape>", lambda e: win.destroy())
        win.bind("<Return>", lambda e: self.confirmar())
        ttk.Label(q, text="Ligações não serão gravadas sozinhas até a pausa acabar.",
                  style="Suave.TLabel").pack(anchor="w")
        ttk.Label(q, text="Motivo", style="Negrito.TLabel").pack(anchor="w", pady=(px(12), px(4)))
        self.var_motivo = tk.StringVar(value="Reunião")
        ui.segmentos(q, self.var_motivo, [m for m, _ in OPCOES_PAUSA], self._motivo).pack(anchor="w")
        ttk.Label(q, text="Por quanto tempo?", style="Negrito.TLabel").pack(anchor="w", pady=(px(12), px(4)))
        self.var_tempo = tk.StringVar()
        ui.segmentos(q, self.var_tempo, [r for r, _ in DURACOES_PAUSA], self._resumo).pack(anchor="w")
        self.lbl_resumo = ttk.Label(q, text="", style="Suave.TLabel")
        self.lbl_resumo.pack(anchor="w", pady=(px(10), 0))
        linha = ttk.Frame(q)
        linha.pack(fill="x", side="bottom")
        ttk.Button(linha, text="Pausar", style="Primario.TButton", command=self.confirmar).pack(side="right")
        ttk.Button(linha, text="Cancelar", command=win.destroy).pack(side="right", padx=px(6))
        self._motivo()
        win.after(100, win.focus_force)

    def _motivo(self):
        sugerido = dict(OPCOES_PAUSA)[self.var_motivo.get()]
        self.var_tempo.set(next(r for r, mi in DURACOES_PAUSA if mi == sugerido))
        self._resumo()

    def _minutos(self):
        return dict(DURACOES_PAUSA)[self.var_tempo.get()]

    def _resumo(self):
        minutos = self._minutos()
        if minutos is None:
            texto = "Volta quando você clicar em Retomar."
        else:
            volta = datetime.datetime.now() + datetime.timedelta(minutes=minutos)
            texto = f"Volta sozinha às {volta:%H:%M}."
        self.lbl_resumo.configure(text=texto)

    def confirmar(self):
        motivo, minutos = self.var_motivo.get(), self._minutos()
        self.win.destroy()
        self.ao_pausar(motivo, minutos)


# ---------------------------------------------------------------------- bandeja
def criar_bandeja(eventos):
    try:
        import pystray
        menu = pystray.Menu(
            pystray.MenuItem("Abrir", lambda icon, item: eventos.put("mostrar"), default=True),
            pystray.MenuItem("Gravar / Parar", lambda icon, item: eventos.put("atalho")),
            pystray.MenuItem("Pausar gravação automática", pystray.Menu(
                pystray.MenuItem("Reunião (1 hora)", lambda icon, item: eventos.put(("pausar", ("Reunião", 60)))),
                pystray.MenuItem("Intervalo (15 min)",
                                 lambda icon, item: eventos.put(("pausar", ("Intervalo", 15)))),
                pystray.MenuItem("Almoço (1 hora)", lambda icon, item: eventos.put(("pausar", ("Almoço", 60)))),
                pystray.MenuItem("Até eu retomar", lambda icon, item: eventos.put(("pausar", ("Outro", None)))),
            )),
            pystray.MenuItem("Retomar gravação automática", lambda icon, item: eventos.put("retomar")),
            pystray.MenuItem("Detectar ligação agora", lambda icon, item: eventos.put("detectar")),
            pystray.MenuItem("Abrir gravações", lambda icon, item: eventos.put("pasta")),
            pystray.MenuItem("Sair", lambda icon, item: eventos.put("sair")),
        )
        icone = pystray.Icon("GravadorEstereo", ui.imagem_bandeja("pronto"),
                             "Gravador Estéreo - Pronto", menu)
        icone.run_detached()
        return icone
    except Exception:
        log.exception("Ícone da bandeja indisponível")
        return None


def main():
    sistema.iniciar_log()
    if sistema.ja_esta_aberto():
        sistema.aviso("O Gravador Estéreo já está aberto. Procure o ícone perto do relógio.")
        return
    App(minimizado="--minimizado" in sys.argv).executar()
