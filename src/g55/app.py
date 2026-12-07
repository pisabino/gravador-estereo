"""Janela principal e ícone perto do relógio."""
import datetime
import os
import queue
import shutil
import sys
import tempfile
import threading
import time

import customtkinter as ctk

from . import VERSAO, audio, config, deteccao, sessoes, sistema, tema
from .assistente import Assistente
from .configuracoes import CentralConfiguracoes

log = sistema.log

CINZA_TXT = tema.TEXTO_SUAVE
# estado -> (cor da pílula, texto)
ESTADOS = {
    "pronto": ("cinza", "Pronto"),
    "gravando": ("vermelho", "● Gravando"),
    "salvando": ("laranja", "Salvando"),
    "pausado": ("azul", "⏸ Pausado"),
}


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
        self.janela_ticket = None
        self.ultimo_auto = 0.0

        tema.aplicar_tema(self.cfg.get("tema", "claro"))
        ctk.set_default_color_theme("blue")
        self.root = root = ctk.CTk(fg_color=tema.FUNDO)
        root.title("Gravador Estéreo")
        root.geometry("400x624")
        root.resizable(False, False)
        icone = recurso("icone.ico")
        if sys.platform.startswith("win") and os.path.exists(icone):
            root.after(250, lambda: root.iconbitmap(icone))

        self.ticket = ctk.StringVar()
        self.status = ctk.StringVar(value="Aguardando ligação.")
        self.tempo = ctk.StringVar(value="00:00")
        self.info = ctk.StringVar(value=texto_automatico(self.cfg))
        self.sinal = ctk.StringVar(value="")
        self.ultima_txt = ctk.StringVar(value=self._texto_atalhos())
        self.pausa = None  # {"motivo": str, "ate": datetime ou None, "desde": datetime}
        self.bandeja = None
        self._montar()

        self._registrar_atalhos()
        self.bandeja = criar_bandeja(self.eventos)
        root.protocol("WM_DELETE_WINDOW", self.esconder)
        root.attributes("-topmost", self.cfg.get("manter_na_frente", True))
        if minimizado and self.bandeja is not None and self.cfg["assistente_concluido"]:
            root.withdraw()
        if not self.cfg["assistente_concluido"]:
            root.after(400, self.abrir_assistente)
        log.info("Gravador iniciado. Versão %s. %s", VERSAO, texto_automatico(self.cfg))

    # ------------------------------------------------------------------ tela
    def _texto_atalhos(self):
        return (f"Gravar {self.cfg['atalho'].upper()}  ·  Pausar "
                f"{self.cfg.get('atalho_pausa', 'ctrl+alt+p').upper()}  ·  v{VERSAO}")

    def _registrar_atalhos(self):
        ok = sistema.registrar_atalho(self.cfg["atalho"], self.eventos)
        sistema.registrar_atalho(self.cfg.get("atalho_pausa", "ctrl+alt+p"), self.eventos,
                                 evento="pausa_rapida", ident=2)
        if sys.platform.startswith("win") and not ok:
            self.ultima_txt.set("Atalho de gravar indisponível. Troque em Ajustes > Programa.")

    def _montar(self):
        """Janela enxuta no estilo do Painel de Status: gravar, informar o ticket e seguir."""
        root = self.root

        # cabeçalho: logo, nome e estado
        topo = ctk.CTkFrame(root, fg_color="transparent")
        topo.pack(fill="x", padx=18, pady=(16, 14))
        ctk.CTkLabel(topo, text="", image=tema.logo_ctk(40)).pack(side="left")
        nomes = ctk.CTkFrame(topo, fg_color="transparent")
        nomes.pack(side="left", padx=(12, 0))
        tema.rotulo(nomes, "Gravador Estéreo", 17, True, height=22).pack(anchor="w")
        tema.rotulo(nomes, "Equipe de Suporte", 12, suave=True, height=18).pack(anchor="w")
        self.pilula = tema.Pilula(topo, "Pronto", "cinza", 12)
        self.pilula.pack(side="right")
        tema.separador(root).pack(fill="x")

        # rodapé: o que o gravador está ouvindo + detectar agora
        rodape = ctk.CTkFrame(root, fg_color=tema.FUNDO_SUAVE, corner_radius=0)
        rodape.pack(fill="x", side="bottom")
        tema.separador(rodape).pack(fill="x")
        linha = ctk.CTkFrame(rodape, fg_color="transparent")
        linha.pack(fill="x", padx=16, pady=(8, 0))
        ctk.CTkLabel(linha, textvariable=self.sinal, font=tema.fonte(11), text_color=CINZA_TXT,
                     anchor="w").pack(side="left")
        self.btn_detectar = tema.botao_link(linha, "Detectar agora", self.forcar_deteccao)
        self.btn_detectar.pack(side="right")
        ctk.CTkLabel(rodape, textvariable=self.ultima_txt, font=tema.fonte(11), text_color=CINZA_TXT,
                     wraplength=340, anchor="w", justify="left").pack(fill="x", padx=16, pady=(0, 10))

        corpo = ctk.CTkFrame(root, fg_color="transparent")
        corpo.pack(fill="both", expand=True, padx=16, pady=(14, 0))

        # chave principal: começar sozinho quando o softphone tocar som
        faixa = tema.cartao(corpo)
        faixa.pack(fill="x")
        textos = ctk.CTkFrame(faixa, fg_color="transparent")
        textos.pack(side="left", padx=14, pady=10)
        tema.rotulo(textos, "Detecção automática", 13, True, height=20).pack(anchor="w")
        self.lbl_auto = tema.rotulo(textos, "", 11, suave=True, height=16)
        self.lbl_auto.pack(anchor="w")
        self.var_auto = ctk.BooleanVar(value=self._auto_ativa())
        self.sw_auto = tema.chave(faixa, "", self.var_auto, self._trocar_auto)
        self.sw_auto.pack(side="right", padx=(0, 6))

        # cartão da chamada
        card = tema.cartao(corpo)
        card.pack(fill="x", pady=(12, 0))
        cab = ctk.CTkFrame(card, fg_color="transparent")
        cab.pack(fill="x", padx=16, pady=(14, 0))
        tema.rotulo(cab, "Chamada", 14, True).pack(side="left")
        self.pilula_hora = tema.Pilula(cab, "", "cinza")
        ctk.CTkLabel(card, textvariable=self.tempo, font=tema.fonte(42, True), text_color=tema.TEXTO,
                     height=54).pack(pady=(4, 0))
        ctk.CTkLabel(card, textvariable=self.status, font=tema.fonte(12), text_color=CINZA_TXT,
                     wraplength=330, justify="center").pack(padx=16)
        tema.rotulo(card, "Ticket", 12, True).pack(fill="x", padx=16, pady=(12, 4))
        self.campo_ticket = tema.campo(card, self.ticket, justify="center", font=tema.fonte(18, True))
        self.campo_ticket.pack(fill="x", padx=16)
        self.btn = tema.botao_primario(card, "Iniciar gravação", lambda: self.alternar("manual"),
                                       height=46, font=tema.fonte(14, True))
        self.btn.pack(fill="x", padx=16, pady=(12, 16))

        # faixa de informação: modo automático ou pausa (fica destacada durante a pausa)
        self.faixa_info = ctk.CTkFrame(corpo, fg_color="transparent", corner_radius=10, border_width=0)
        self.faixa_info.pack(fill="x", pady=(10, 0))
        self.lbl_info = ctk.CTkLabel(self.faixa_info, textvariable=self.info, font=tema.fonte(12),
                                     text_color=CINZA_TXT, anchor="w", justify="left", wraplength=270)
        self.lbl_info.pack(side="left", padx=10, pady=6)
        self.btn_mais = tema.botao_secundario(self.faixa_info, "+15 min", lambda: self.estender_pausa(15),
                                              width=64, height=26, font=tema.fonte(11, True))

        # ações secundárias
        acoes = ctk.CTkFrame(corpo, fg_color="transparent")
        acoes.pack(fill="x", pady=(10, 14))
        acoes.grid_columnconfigure((0, 1, 2), weight=1, uniform="a")
        self.btn_pausa = tema.botao_secundario(acoes, "⏸  Pausar", self.clique_pausa)
        self.btn_pausa.grid(row=0, column=0, sticky="ew")
        tema.botao_secundario(acoes, "📂  Gravações", self.abrir_gravacoes).grid(row=0, column=1, sticky="ew",
                                                                                padx=8)
        tema.botao_secundario(acoes, "⚙  Ajustes", self.abrir_configuracoes).grid(row=0, column=2, sticky="ew")

        self._atualizar_pausa_ui()

    def _bip(self, tipo):
        if self.cfg.get("sons", True):
            sistema.bip(tipo)

    def _notificar(self, texto):
        if self.cfg.get("notificacoes", True) and self.bandeja is not None:
            try:
                self.bandeja.notify(texto, "Gravador Estéreo")
            except Exception:
                pass

    # ----------------------------------------------------------------- pausa
    def _texto_pausa(self):
        p = self.pausa
        if not p["ate"]:
            return f"⏸  {p['motivo']} · até você retomar"
        faltam = max(0, int((p["ate"] - datetime.datetime.now()).total_seconds()))
        if faltam >= 3600:
            resto = f"{faltam // 3600} h {faltam % 3600 // 60:02d} min"
        elif faltam >= 60:
            resto = f"{(faltam + 59) // 60} min"
        else:
            resto = f"{faltam} s"
        return f"⏸  {p['motivo']} · volta às {p['ate']:%H:%M} (faltam {resto})"

    def _atualizar_pausa_ui(self):
        sem_auto = config.apps_para_detectar(self.cfg) is None
        if self.pausa:
            self.info.set(self._texto_pausa())
            self.faixa_info.configure(fg_color=tema.DESTAQUE["laranja"], border_width=1,
                                      border_color=tema.PILULAS["laranja"][2])
            self.lbl_info.configure(text_color=tema.PILULAS["laranja"][1])
            self.btn_pausa.configure(text="▶  Retomar", fg_color=tema.PRIMARIO, hover_color=tema.PRIMARIO_HOVER,
                                     text_color=tema.TEXTO_PRIMARIO, border_width=0, state="normal")
            if self.pausa["ate"]:
                self.btn_mais.pack(side="right", padx=8)
            else:
                self.btn_mais.pack_forget()
        else:
            self.info.set(texto_automatico(self.cfg))
            self.faixa_info.configure(fg_color="transparent", border_width=0)
            self.lbl_info.configure(text_color=CINZA_TXT)
            self.btn_pausa.configure(text="⏸  Pausar", fg_color=tema.FUNDO, hover_color=tema.HOVER,
                                     text_color=tema.TEXTO, border_width=1,
                                     state="disabled" if sem_auto else "normal")
            self.btn_mais.pack_forget()
        if hasattr(self, "btn_detectar"):
            self.btn_detectar.configure(state="disabled" if sem_auto else "normal")
        if hasattr(self, "sw_auto"):
            if self._auto_ativa():
                self.var_auto.set(True)
                self.lbl_auto.configure(text="Pausada no momento" if self.pausa else
                                        "Começa sozinha quando o softphone tocar")
            else:
                self.var_auto.set(False)
                self.lbl_auto.configure(text="Desligada: você inicia a gravação")
        self._estado_ocioso()

    def clique_pausa(self):
        if self.pausa:
            self.retomar()
        else:
            PainelPausa(self.root, self.pausar)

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
        som = sessoes.som_dos_programas()
        self.monitor.atualizar(agora, sistema.outros_apps_no_microfone(), som)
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

    def pausar(self, motivo, minutos):
        if config.apps_para_detectar(self.cfg) is None:
            self.status.set("A gravação automática já está desligada.")
            return
        agora = datetime.datetime.now()
        ate = agora + datetime.timedelta(minutes=minutos) if minutos else None
        self.pausa = {"motivo": motivo, "ate": ate, "desde": agora}
        log.info("Pausa: %s (%s).", motivo, f"até {ate:%H:%M}" if ate else "até retomar")
        self.status.set("Gravação automática pausada. Ligações não serão gravadas sozinhas.")
        self._atualizar_pausa_ui()
        if self.gravador and self.origem == "automático":
            self._perguntar_gravacao_em_andamento(motivo)

    def retomar(self, automatico=False):
        if not self.pausa:
            return
        motivo = self.pausa["motivo"]
        minutos = int((datetime.datetime.now() - self.pausa["desde"]).total_seconds() // 60)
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
        self._atualizar_pausa_ui()

    def _dialogo(self, titulo, largura, altura):
        """Janela pequena no estilo do painel, centralizada sobre a principal."""
        win = ctk.CTkToplevel(self.root, fg_color=tema.FUNDO)
        win.title(titulo)
        win.geometry(self._posicao_janela(largura, altura))
        win.resizable(False, False)
        win.attributes("-topmost", True)
        return win

    def _perguntar_gravacao_em_andamento(self, motivo):
        win = self._dialogo("Gravação em andamento", 380, 196)
        tema.rotulo(win, "Há uma gravação automática em andamento", 15, True).pack(
            anchor="w", padx=20, pady=(18, 4))
        tema.rotulo(win, f"Se ela começou por causa da pausa ({motivo.lower()}), descarte.\n"
                    "Se é uma ligação de cliente, continue gravando.", 12, suave=True).pack(anchor="w", padx=20)
        linha = ctk.CTkFrame(win, fg_color="transparent")
        linha.pack(fill="x", padx=20, pady=18, side="bottom")

        def escolher(descartar):
            if win.winfo_exists():
                win.destroy()
            if descartar and self.gravador and self.origem == "automático":
                self.descartar_gravacao()
            # continuar: a gravação segue e termina como as outras

        tema.botao_primario(linha, "Continuar gravando", lambda: escolher(False), width=170,
                            height=36).pack(side="right")
        tema.botao_secundario(linha, "Descartar", lambda: escolher(True), width=110,
                              text_color=tema.PERIGO).pack(side="right", padx=8)
        win.protocol("WM_DELETE_WINDOW", lambda: escolher(False))

    def descartar_gravacao(self):
        g = self.gravador
        if not g:
            return
        pasta = self.pasta_tmp
        self.monitor.parou(manual=True)
        self.gravador = self.inicio = None
        try:
            g.parar()
        except Exception:
            log.exception("Erro ao parar a gravação")
        shutil.rmtree(pasta, ignore_errors=True)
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
        tipo, texto = ESTADOS[nome]
        self.pilula.configurar(texto, tipo)
        if nome == "gravando":
            self.btn.configure(text="■  Parar gravação", fg_color=tema.PERIGO, hover_color=tema.PERIGO_HOVER,
                               text_color="#ffffff")
            if self.inicio:
                self.pilula_hora.configurar(f"{self.origem.capitalize()} · {self.inicio:%H:%M}",
                                            "verde" if self.origem == "automático" else "azul")
                self.pilula_hora.pack(side="right")
        else:
            self.btn.configure(text="●  Iniciar gravação", fg_color=tema.PRIMARIO, hover_color=tema.PRIMARIO_HOVER,
                               text_color=tema.TEXTO_PRIMARIO)
            self.pilula_hora.pack_forget()
        if self.bandeja is not None:
            try:
                self.bandeja.icon = tema.imagem_bandeja(nome)
                self.bandeja.title = f"Gravador Estéreo - {texto.replace('● ', '').replace('⏸ ', '')}"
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

        Assistente(self.root, self.cfg, self.aplicar_config, ao_fechar=fechar)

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

    def abrir_configuracoes(self):
        if self.configurando:
            return
        if self.gravador:
            self.status.set("Termine a gravação antes de mudar as configurações.")
            return
        self.configurando = True
        self.mostrar()

        def fechar():
            self.configurando = False

        CentralConfiguracoes(self.root, self.cfg, self.aplicar_config, ao_fechar=fechar,
                             abrir_assistente=self.abrir_assistente, ultima_gravacao=self.ultima)

    def _posicao_janela(self, largura, altura):
        """Centraliza um aviso sobre a janela principal; se ela estiver escondida, no meio da tela."""
        self.root.update_idletasks()
        if self.root.winfo_viewable():
            x = self.root.winfo_rootx() + (self.root.winfo_width() - largura) // 2
            y = self.root.winfo_rooty() + 120
        else:
            x = (self.root.winfo_screenwidth() - largura) // 2
            y = (self.root.winfo_screenheight() - altura) // 3
        return f"{largura}x{altura}+{max(0, x)}+{max(0, y)}"

    def aplicar_config(self, novo, iniciar_com_windows):
        self.configurando = False
        atalhos_antes = (self.cfg["atalho"], self.cfg.get("atalho_pausa"))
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
        tema.aplicar_tema(self.cfg.get("tema", "claro"))
        if (self.cfg["atalho"], self.cfg.get("atalho_pausa")) != atalhos_antes:
            self.ultima_txt.set(self._texto_atalhos())
            self._registrar_atalhos()
        self.monitor = self._novo_monitor()
        self.monitor.suprimir()  # não gravar uma ligação de teste que ainda esteja aberta
        if config.apps_para_detectar(self.cfg) is None:
            self.pausa = None
        self._atualizar_pausa_ui()
        self.status.set("Configuração salva.")
        log.info("Configuração salva: mic=%r saida=%r modo=%s apps=%s pasta=%r",
                 self.cfg["microfone"], self.cfg["saida"], self.cfg["modo"], self.cfg["apps_ligacao"],
                 self.cfg["pasta"])

    # --------------------------------------------------------------- gravação
    def pedir_ticket_durante(self):
        win = self._dialogo("Número do ticket", 340, 200)
        tema.rotulo(win, "Gravando a ligação", 15, True).pack(anchor="w", padx=20, pady=(18, 2))
        tema.rotulo(win, "Qual é o número do ticket?", 12, suave=True).pack(anchor="w", padx=20)
        ent = tema.campo(win, self.ticket, justify="center", font=tema.fonte(18, True))
        ent.pack(fill="x", padx=20, pady=12)
        ent.bind("<Return>", lambda e: win.destroy())
        tema.botao_primario(win, "OK", win.destroy, height=36).pack(fill="x", padx=20)
        win.after(200, lambda: ent._entry.focus_force())
        self.janela_ticket = win

    def pedir_ticket_final(self, inicio, concluir):
        """Pergunta o ticket depois da ligação SEM travar o programa: a próxima ligação
        continua sendo detectada. Sem resposta no tempo configurado, salva como 'Sem ticket'."""
        feito = {"ok": False}
        win = self._dialogo("Número do ticket", 360, 220)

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
        tema.rotulo(win, f"Ligação das {inicio:%H:%M} encerrada", 15, True).pack(anchor="w", padx=20,
                                                                                pady=(18, 2))
        espera = self.cfg.get("ticket_espera_min", 3)
        extra = f" Sem resposta em {espera} min, salva sem ticket." if espera else ""
        tema.rotulo(win, "Deseja informar o ticket antes de salvar?" + extra, 12, suave=True,
                    wraplength=320).pack(anchor="w", padx=20)
        var = ctk.StringVar()
        ent = tema.campo(win, var, justify="center", font=tema.fonte(18, True))
        ent.pack(fill="x", padx=20, pady=12)
        ent.bind("<Return>", lambda e: fim(var.get()))
        linha = ctk.CTkFrame(win, fg_color="transparent")
        linha.pack(fill="x", padx=20)
        tema.botao_primario(linha, "Salvar", lambda: fim(var.get()), width=120, height=36).pack(side="right")
        tema.botao_secundario(linha, "Salvar sem ticket", lambda: fim(""), width=140).pack(side="right", padx=8)
        win.after(200, lambda: ent._entry.focus_force())
        if espera:
            win.after(espera * 60_000, lambda: fim(""))

    def iniciar(self, origem):
        if self.gravador or self.saindo:
            return
        inicio = datetime.datetime.now()
        pasta = tempfile.mkdtemp(prefix="gravador_estereo_")
        g = audio.Gravador(self.cfg)
        try:
            g.iniciar(pasta)
        except Exception as e:
            shutil.rmtree(pasta, ignore_errors=True)
            self.status.set(f"Não foi possível iniciar a gravação: {e}")
            log.exception("Falha ao iniciar gravação (%s)", origem)
            if origem == "automático":
                self.monitor.suprimir()  # não insistir até a ligação acabar
            return
        self.gravador, self.pasta_tmp, self.inicio, self.origem = g, pasta, inicio, origem
        self.monitor.iniciou(time.time(), origem == "automático")
        self.avisou_fim = False
        self.cortar_final = 0
        self.ticket.set("")
        self.definir_estado("gravando")
        self.status.set(f"Microfone: {g.dispositivos['microfone']}\nSaída: {g.dispositivos['saida']}")
        log.info("Gravação iniciada (%s). Mic=%r Saída=%r", origem, g.dispositivos["microfone"],
                 g.dispositivos["saida"])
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
        try:
            g.parar()
        except Exception:
            log.exception("Erro ao parar a gravação")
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
                try:
                    arquivo, avisos = audio.finalizar_gravacao(
                        pasta, self.cfg, numero, inicio, fim_hora, g.dispositivos or {}, origem,
                        progresso=lambda m: self.eventos.put(("status", m)),
                        cortar_final_seg=cortar, descartar_sem_voz=descartar)
                    if arquivo is None:
                        log.info("Gravação %s", avisos[0])
                        self.eventos.put(("status", "Gravação descartada: ninguém falou no microfone "
                                                    "(toque sem atendimento)."))
                        return
                    self.ultima = arquivo
                    msg = f"Salvo: {os.path.basename(arquivo)}"
                    if avisos:
                        msg += "\nAtenção: " + "; ".join(avisos) + "."
                    self.eventos.put(("status", msg))
                    self.eventos.put(("ultima", f"Última: {os.path.basename(arquivo)}"))
                    log.info("Salvo: %s %s", arquivo, avisos or "")
                except Exception as e:
                    log.exception("Falha ao salvar a gravação de %s", pasta)
                    self.eventos.put(("status", f"Erro ao salvar. Arquivos brutos em {pasta}. ({e})"))
                finally:
                    self.eventos.put(("salvo", None))
            threading.Thread(target=trabalho, daemon=True).start()

        numero = audio.limpar_ticket(self.ticket.get())
        self.ticket.set("")  # campo limpo para a próxima ligação
        sem_voz = descartar and g.ultima_voz_analista() is None
        perguntar = self.cfg.get("perguntar_ticket_final", True)
        if numero or self.saindo or sem_voz or not perguntar:
            salvar(numero)
        else:
            self.status.set("Aguardando o número do ticket...")
            self.pedir_ticket_final(inicio, salvar)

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
        if self.gravador:
            self.parar()
        for fim in list(self.finalizadores):
            fim("")

    # ------------------------------------------------------------------ ciclo
    def ciclo(self):
        try:
            self._processar_eventos()
            if self.saindo and not self.gravador and self.pendentes == 0:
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
        if config.apps_para_detectar(self.cfg) is None or self.configurando or self.saindo:
            self.sinal.set("" if not self.configurando else "Detecção parada durante a configuração")
            return
        apps = sistema.outros_apps_no_microfone()
        som = sessoes.som_dos_programas()
        g = self.gravador
        decisao = self.monitor.atualizar(
            agora, apps, som,
            ultima_voz_analista=g.ultima_voz_analista() if g else None,
            ultimo_som_saida=g.ultimo_som_saida() if g else None)
        m = self.monitor

        # registra no log só quando algum sinal muda (para diagnóstico)
        com_som = sum(m.historico_som) >= m.segundos_com_som
        sinais = (m.mic_aberto, com_som, m.sessao_ativa, som is None)
        if sinais != self.sinais_antes:
            log.info("Sinais: microfone do softphone %s; som do softphone %s; saída de áudio %s%s. "
                     "Programas no microfone: %s",
                     "aberto" if m.mic_aberto else "fechado", "tocando" if com_som else "em silêncio",
                     "aberta" if m.sessao_ativa else "fechada",
                     " (som dos programas indisponível)" if som is None else "",
                     [deteccao.nome_programa(a) for a in apps])
            self.sinais_antes = sinais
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
    # motivo, ícone, tempo sugerido (min; None = até retomar)
    ("Reunião", "📅", 60),
    ("Intervalo", "☕", 15),
    ("Almoço", "🍽", 60),
    ("Outro", "⏸", 30),
)
DURACOES_PAUSA = (("15 min", 15), ("30 min", 30), ("1 h", 60), ("2 h", 120), ("Até eu retomar", None))


class PainelPausa(ctk.CTkToplevel):
    """Escolha do motivo (cartões) e do tempo (botões), com o horário de volta já calculado."""

    def __init__(self, master, ao_pausar):
        super().__init__(master, fg_color=tema.FUNDO)
        self.ao_pausar = ao_pausar
        self.title("Pausar gravação automática")
        x = master.winfo_rootx() + 10
        y = master.winfo_rooty() + 60
        self.geometry(f"440x440+{x}+{y}")
        self.resizable(False, False)
        self.attributes("-topmost", True)
        self.bind("<Escape>", lambda e: self.destroy())
        self.bind("<Return>", lambda e: self.confirmar())

        tema.rotulo(self, "Pausar a gravação automática", 17, True).pack(anchor="w", padx=20, pady=(18, 0))
        tema.rotulo(self, "Ligações não serão gravadas sozinhas até a pausa acabar.", 12,
                    suave=True).pack(anchor="w", padx=20)
        tema.separador(self).pack(fill="x", pady=(14, 0))

        tema.rotulo(self, "Motivo", 13, True).pack(anchor="w", padx=20, pady=(14, 8))
        grade = ctk.CTkFrame(self, fg_color="transparent")
        grade.pack(fill="x", padx=20)
        grade.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="m")
        self.cartoes = {}
        for i, (motivo, icone, _min) in enumerate(OPCOES_PAUSA):
            b = ctk.CTkButton(grade, text=f"{icone}\n{motivo}", height=70, corner_radius=10,
                              font=tema.fonte(12, True), border_width=1, border_color=tema.BORDA,
                              fg_color=tema.FUNDO, text_color=tema.TEXTO, hover_color=tema.HOVER,
                              command=lambda m=motivo: self.escolher_motivo(m))
            b.grid(row=0, column=i, padx=(0 if i == 0 else 6, 0), sticky="ew")
            b.bind("<Double-Button-1>", lambda e, m=motivo: (self.escolher_motivo(m), self.confirmar()))
            self.cartoes[motivo] = b

        tema.rotulo(self, "Por quanto tempo?", 13, True).pack(anchor="w", padx=20, pady=(16, 8))
        self.var_tempo = ctk.StringVar()
        tema.segmentado(self, [r for r, _ in DURACOES_PAUSA], self.var_tempo,
                        lambda _v: self._atualizar_resumo()).pack(anchor="w", padx=20)
        self.resumo = tema.Pilula(self, "", "azul", 12)
        self.resumo.pack(anchor="w", padx=20, pady=(12, 0))

        rodape = ctk.CTkFrame(self, fg_color="transparent")
        rodape.pack(fill="x", side="bottom", padx=20, pady=18)
        tema.botao_primario(rodape, "⏸  Pausar", self.confirmar, width=150).pack(side="right")
        tema.botao_secundario(rodape, "Cancelar", self.destroy, width=110, height=40).pack(side="right", padx=8)

        self.motivo = None
        self.escolher_motivo("Reunião")
        self.after(150, self.focus_force)

    def escolher_motivo(self, motivo):
        self.motivo = motivo
        for m, b in self.cartoes.items():
            if m == motivo:
                b.configure(fg_color=tema.PRIMARIO, hover_color=tema.PRIMARIO_HOVER, border_color=tema.PRIMARIO,
                            text_color=tema.TEXTO_PRIMARIO)
            else:
                b.configure(fg_color=tema.FUNDO, hover_color=tema.HOVER, border_color=tema.BORDA,
                            text_color=tema.TEXTO)
        sugerido = next(mi for mo, _i, mi in OPCOES_PAUSA if mo == motivo)
        self.var_tempo.set(next(r for r, mi in DURACOES_PAUSA if mi == sugerido))
        self._atualizar_resumo()

    def _minutos(self):
        return dict(DURACOES_PAUSA)[self.var_tempo.get()]

    def _atualizar_resumo(self):
        minutos = self._minutos()
        if minutos is None:
            texto = "Volta quando você clicar em Retomar"
        else:
            volta = datetime.datetime.now() + datetime.timedelta(minutes=minutos)
            texto = f"Volta sozinha às {volta:%H:%M}"
        self.resumo.configurar(texto)

    def confirmar(self):
        motivo, minutos = self.motivo, self._minutos()
        self.destroy()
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
        icone = pystray.Icon("GravadorEstereo", tema.imagem_bandeja("pronto"),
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
