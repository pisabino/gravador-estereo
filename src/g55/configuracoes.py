"""Ajustes em abas (ttk.Notebook): cada aba é montada uma vez, ao abrir, e a troca é instantânea.

A aba "Disparos" concentra o que acontece sozinho e o que fica com o analista:
início, fim, aviso de fim, limite de segurança e perfis prontos.
"""
import sys
import tkinter as tk
from tkinter import ttk

from . import VERSAO, config, registro, sistema, ui
from .assistente import Base
from .config import MODOS, QUALIDADES
from .ui import px

# rótulo exibido -> valor gravado
LIMITES = {"Desligado": 0, "5 min": 5, "10 min": 10, "15 min": 15, "30 min": 30}
SILENCIOS = {"30 s": 30, "60 s": 60, "90 s": 90, "2 min": 120}
AVISOS = {"1 min": 60, "90 s": 90, "2 min": 120, "3 min": 180}
SENSIBILIDADES = {"Alta": "alta", "Normal": "normal", "Baixa": "baixa"}
TICKET_QUANDO = {"No fim": (False, True), "No início": (True, False), "Início e fim": (True, True),
                 "Nunca": (False, False)}  # (pedir no início, perguntar no fim)
TICKET_ESPERA = {"1 min": 1, "3 min": 3, "5 min": 5, "Esperar": 0}
PAUSA_ATALHO = {"15 min": 15, "30 min": 30, "1 h": 60, "Até retomar": 0}
TEMAS = {"Claro": "claro", "Escuro": "escuro", "Sistema": "sistema"}
INICIO = ("Automático", "Manual")
FIM = ("Automático", "Avisar", "Manual")

PERFIS = (
    # nome, descrição, início, fim
    ("Automático", "Começa e termina sozinho.\nNenhum clique por ligação.", "Automático", "Automático"),
    ("Semiautomático", "Começa sozinho, você para.\nUm arquivo por atendimento.", "Automático", "Avisar"),
    ("Manual", "Você inicia e para pelo\nbotão ou atalho.", "Manual", "Manual"),
)

ABAS = (("disparos", "Disparos"), ("ticket", "Ticket"), ("avisos", "Pausa"), ("audio", "Áudio"),
        ("softphone", "Softphone"), ("arquivos", "Arquivos"), ("lgpd", "LGPD"), ("programa", "Programa"),
        ("diagnostico", "Diagnóstico"))
RETENCAO_MODOS = {"Perguntar antes de excluir": "perguntar", "Excluir automaticamente": "automatico",
                  "Não excluir": "desligado"}
RETENCAO_DIAS = {"30 dias": 30, "60 dias": 60, "90 dias": 90, "180 dias": 180, "1 ano": 365}

MODIFICADORES = {"Control_L": "ctrl", "Control_R": "ctrl", "Alt_L": "alt", "Alt_R": "alt", "Shift_L": "shift",
                 "Shift_R": "shift", "Win_L": "win", "Win_R": "win", "Super_L": "win", "Super_R": "win",
                 "Meta_L": "alt", "Meta_R": "alt", "ISO_Level3_Shift": "alt"}
ESTADO_ATALHO = {
    "livre": ("Livre", "ok"),
    "ok": ("Funcionando", "ok"),
    "em_uso": ("Usado por outro programa: o gravador vai ouvir o teclado", "alerta"),
    "alternativo": ("Funcionando (ouvindo o teclado)", "alerta"),
    "falhou": ("Não funcionou: escolha outra combinação", "perigo"),
    "invalido": ("Combinação inválida", "perigo"),
    "indisponivel": ("Verificado só no Windows", "suave"),
}


class CapturaAtalho(ttk.Button):
    """Campo que grava a combinação de teclas: clique e aperte as teclas. Esc cancela."""

    def __init__(self, pai, variavel, ao_mudar=None):
        super().__init__(pai, style="Campo.TButton", width=18, command=self.iniciar)
        self.variavel = variavel
        self.ao_mudar = ao_mudar
        self.capturando = False
        self.segurando = set()
        self.janela = None
        self._mostrar()

    def _mostrar(self, texto=None):
        self.configure(text=texto or sistema.rotulo_atalho(self.variavel.get()) or "Clique para gravar")

    def iniciar(self):
        if self.capturando:
            self.cancelar()
            return
        self.capturando = True
        self.segurando = set()
        self._mostrar("Aperte as teclas...")
        self.janela = self.winfo_toplevel()
        self.janela.captura_ativa = self
        self.janela.bind("<KeyPress>", self._tecla, add="+")
        self.janela.bind("<KeyRelease>", self._soltou, add="+")
        self.focus_set()

    def _parar(self):
        self.capturando = False
        if self.janela is not None:
            try:
                self.janela.captura_ativa = None
                self.janela.unbind("<KeyPress>")
                self.janela.unbind("<KeyRelease>")
            except tk.TclError:
                pass
        self._mostrar()

    def cancelar(self):
        self._parar()

    def _soltou(self, evento):
        self.segurando.discard(MODIFICADORES.get(evento.keysym))

    def _mods(self, evento):
        mods = {m for m in self.segurando if m}
        estado = int(evento.state)
        if estado & 0x4:
            mods.add("ctrl")
        if estado & 0x1:
            mods.add("shift")
        if estado & 0x20000:  # Alt no Tk do Windows
            mods.add("alt")
        return mods

    def _tecla(self, evento):
        if not self.capturando:
            return
        if evento.keysym in MODIFICADORES:
            self.segurando.add(MODIFICADORES[evento.keysym])
            nomes = [r for m, r in sistema.ROTULOS_MOD if m in self._mods(evento)]
            self._mostrar(" + ".join(nomes) + " + ...")
            return "break"
        if evento.keysym == "Escape":
            self.cancelar()
            return "break"
        # no Windows o keycode é a tecla física (não muda com AltGr ou Shift no teclado ABNT2)
        tecla = sistema.VK_NOMES.get(evento.keycode) if sys.platform.startswith("win") else None
        if tecla is None:
            k = evento.keysym.lower()
            tecla = k if (len(k) == 1 and k.isalnum()) or k in {f"f{i}" for i in range(1, 13)} else None
        if tecla is None:
            self._mostrar("Use letra, número ou F1 a F12")
            return "break"
        mods = self._mods(evento)
        if not mods:
            self._mostrar("Segure Ctrl, Alt, Shift ou Win")
            return "break"
        self.variavel.set(sistema.texto_atalho(mods, tecla))
        self._parar()
        if self.ao_mudar:
            self.ao_mudar()
        return "break"


def _rotulo_de(mapa, valor, padrao):
    """Rótulo do mapa cujo valor é `valor` (ou o mais próximo, para números)."""
    for k, v in mapa.items():
        if v == valor:
            return k
    if isinstance(valor, (int, float)):
        numericos = {k: v for k, v in mapa.items() if isinstance(v, (int, float)) and v}
        if numericos:
            return min(numericos, key=lambda k: abs(numericos[k] - valor))
    return padrao


class CentralConfiguracoes(Base):
    """Ajustes. Ao salvar chama ao_salvar(novo_cfg, iniciar_com_windows)."""

    MODOS_EXIBIDOS = ("detectar", "chrome", "edge", "firefox", "app")

    def __init__(self, master, cfg, ao_salvar, ao_fechar=None, abrir_assistente=None, ultima_gravacao=None,
                 pagina="disparos", estado_atalhos=None, gravando=False, diagnostico=None):
        # diagnostico: o app (estado_diagnostico, _menu_dispositivos, _trocar_dispositivo) para o áudio ao vivo
        self.diag_app = diagnostico
        self.gravando = gravando  # aberto durante uma gravação: só o que é seguro mudar agora
        self.ao_salvar = ao_salvar
        self.ao_fechar = ao_fechar
        self.abrir_assistente = abrir_assistente
        self.ultima_gravacao = ultima_gravacao
        self.estado_atalhos = estado_atalhos or {}
        self._preparar(cfg)
        self._criar_variaveis()
        self.w = {}            # controles que ligam e desligam conforme outras opções
        self.lbl_atalho_estado = {}

        self.win = w = ui.janela(master, "Ajustes do Gravador Estéreo", 660, 590)
        w.captura_ativa = None
        w.protocol("WM_DELETE_WINDOW", self.cancelar)
        w.bind("<Escape>", self._esc)

        rodape = ttk.Frame(w, padding=(px(14), px(10)))
        rodape.pack(fill="x", side="bottom")
        if abrir_assistente and not gravando:
            ttk.Button(rodape, text="Assistente passo a passo", command=self._ir_para_assistente).pack(side="left")
        ttk.Button(rodape, text="Salvar", style="Primario.TButton", command=self.salvar).pack(side="right")
        ttk.Button(rodape, text="Cancelar", command=self.cancelar).pack(side="right", padx=px(6))
        if gravando:
            ttk.Label(w, text="Gravação em andamento. Microfone, saída e detecção mudam a partir da próxima "
                      "ligação; o resto vale na hora.", style="AlertaCor.TLabel", wraplength=px(620),
                      justify="left").pack(fill="x", padx=px(16), pady=(px(10), 0))

        self.abas = ttk.Notebook(w)
        self.abas.pack(fill="both", expand=True, padx=px(12), pady=(px(12), 0))
        self.quadros = {}
        construtores = {"disparos": self.aba_disparos, "ticket": self.aba_ticket, "avisos": self.aba_avisos,
                        "audio": self.aba_audio, "softphone": self.aba_softphone, "arquivos": self.aba_arquivos,
                        "lgpd": self.aba_lgpd,
                        "programa": self.aba_programa, "diagnostico": self.aba_diagnostico}
        for chave, titulo in ABAS:
            q = ttk.Frame(self.abas, padding=(px(4), px(6), px(4), 0))
            self.abas.add(q, text=titulo)
            self.quadros[chave] = q
            construtores[chave](q)
        self.abas.bind("<<NotebookTabChanged>>", self._trocou_aba)
        self._atualizar_dependentes()
        self._atualizar_ticket()
        self._atualizar_reuniao()
        self.ir_para(pagina)
        w.update_idletasks()  # altura da maior aba
        w.geometry(f"{px(680)}x{w.winfo_reqheight()}")

    # ------------------------------------------------------------- variáveis
    def _criar_variaveis(self, origem=None):
        """Variáveis de cada opção. origem: dicionário de configuração (padrão: o atual)."""
        c = origem or self.cfg
        auto = c.get("inicio_automatico", True) and c["modo"] != "manual"
        if c.get("parar_sozinho"):
            fim = "Automático"
        else:
            fim = "Avisar" if c.get("aviso_fim", True) else "Manual"
        quando = next((k for k, v in TICKET_QUANDO.items()
                       if v == (bool(c.get("pedir_ticket_inicio")), bool(c.get("perguntar_ticket_final", True)))),
                      "No fim")
        valores = {
            "inicio": "Automático" if auto else "Manual",
            "fim": fim,
            "sens": _rotulo_de(SENSIBILIDADES, c.get("sensibilidade", "normal"), "Normal"),
            "silencio": _rotulo_de(SILENCIOS, c.get("silencio_fim_seg", 60), "60 s"),
            "aviso_seg": _rotulo_de(AVISOS, c.get("aviso_fim_seg", 90), "90 s"),
            "limite": _rotulo_de(LIMITES, c.get("limite_seguranca_min", 10), "10 min"),
            "ticket_quando": quando,
            "ticket_espera": _rotulo_de(TICKET_ESPERA, c.get("ticket_espera_min", 3), "3 min"),
            "pausa_atalho": _rotulo_de(PAUSA_ATALHO, c.get("pausa_atalho_min", 0), "Até retomar"),
            "tema": _rotulo_de(TEMAS, c.get("tema", "claro"), "Claro"),
            "ret_modo": _rotulo_de(RETENCAO_MODOS, c.get("retencao_modo", "perguntar"), "Perguntar antes de excluir"),
            "ret_dias": _rotulo_de(RETENCAO_DIAS, c.get("retencao_dias", 90), "90 dias"),
            "palavras": ", ".join(c.get("palavras_reuniao", [])),
        }
        chaves = {
            "pelo_mic": c.get("iniciar_pelo_microfone", True),
            "descartar": c.get("descartar_sem_voz", True),
            "sons": c.get("sons", True),
            "notif": c.get("notificacoes", True),
            "frente": c.get("manter_na_frente", True),
            "limpar": c.get("limpar_vazamento", True),
            "pre": c.get("pre_gravacao", False),
            "normalizar": c.get("normalizar_volume", True),
            "mudo": c.get("alerta_canal_mudo", True),
            "lembrar": c.get("lembrar_ticket", True),
            "confirmar": c.get("confirmar_ticket_fim", True),
            "sugerir": c.get("sugerir_ticket_copiado", True),
            "reuniao": c.get("pausa_reuniao", True),
            "juntar": c.get("juntar_retorno", True),
        }
        if origem is None:
            self.v = {k: tk.StringVar(value=v) for k, v in valores.items()}
            self.b = {k: tk.BooleanVar(value=v) for k, v in chaves.items()}
            self.var_limpar = self.b["limpar"]
            self.var_windows = tk.BooleanVar(value=sistema.inicia_com_windows())
            self.var_atalho = tk.StringVar(value=c["atalho"])
            self.var_atalho_pausa = tk.StringVar(value=c.get("atalho_pausa", "ctrl+alt+p"))
            self.var_perfil = tk.StringVar()
            if c["modo"] == "manual":
                self.var_modo.set("detectar")
        else:
            for k, v in valores.items():
                self.v[k].set(v)
            for k, v in chaves.items():
                self.b[k].set(v)
            self.var_atalho.set(c["atalho"])
            self.var_atalho_pausa.set(c.get("atalho_pausa", "ctrl+alt+p"))
            self._atualizar_dependentes()
            self._atualizar_ticket()
            self._atualizar_reuniao()
            self._contar_vencidas()

    # ------------------------------------------------------------- navegação
    def ir_para(self, pagina):
        self.abas.select(self.quadros[pagina])

    def _aba_atual(self):
        atual = self.abas.select()
        return next((k for k, q in self.quadros.items() if str(q) == atual), None)

    def _trocou_aba(self, _evento=None):
        aba = self._aba_atual()
        if aba == "audio":
            if self.monitor is None:
                self._reiniciar_monitor()
        else:
            self._parar_monitor()
        if aba == "lgpd":
            self._contar_vencidas()
        if aba == "diagnostico":
            self._atualizar_diag()
        if aba != "softphone" and self.detector is not None:
            self._parar_detector()
            self._atualizar_softphone()

    def _esc(self, _evento=None):
        if self.win.captura_ativa is not None:  # Esc durante a captura só cancela a captura
            self.win.captura_ativa.cancelar()
            return "break"
        self.cancelar()

    # ----------------------------------------------------------- componentes
    def _grupo(self, pai, titulo):
        g = ui.grupo(pai, titulo, espaco=10)
        g.columnconfigure(1, weight=1)
        g.linha = 0
        return g

    def _opcao(self, g, rotulo, valores, var, chave=None, largura=14, comando=None):
        ttk.Label(g, text=rotulo).grid(row=g.linha, column=0, sticky="w", pady=px(3), padx=(0, px(12)))
        cb = ui.combo(g, var, valores, largura, comando or self._atualizar_dependentes)
        cb.grid(row=g.linha, column=1, sticky="w", pady=px(3))
        g.linha += 1
        if chave:
            self.w[chave] = cb
        return cb

    def _marcar(self, g, texto, var, chave=None):
        cb = ttk.Checkbutton(g, text=texto, variable=var)
        cb.grid(row=g.linha, column=0, columnspan=2, sticky="w", pady=px(2))
        g.linha += 1
        if chave:
            self.w[chave] = cb
        return cb

    def _dica(self, g, texto):
        ui.dica(g, texto, 520).grid(row=g.linha, column=0, columnspan=2, sticky="w", pady=(px(4), 0))
        g.linha += 1

    # -------------------------------------------------------------- disparos
    def aba_disparos(self, q):
        linha = ttk.Frame(q)
        linha.pack(fill="x", pady=(0, px(10)))
        ttk.Label(linha, text="Perfil", style="Negrito.TLabel").pack(side="left", padx=(0, px(10)))
        ui.segmentos(linha, self.var_perfil, [p[0] for p in PERFIS], self._aplicar_perfil).pack(side="left")
        self.lbl_perfil = ttk.Label(q, text="", style="Pequeno.TLabel", wraplength=px(540), justify="left")
        self.lbl_perfil.pack(fill="x", pady=(0, px(8)))

        g = self._grupo(q, "Início da gravação")
        self._opcao(g, "Como começa", INICIO, self.v["inicio"])
        self._opcao(g, "Sensibilidade", SENSIBILIDADES, self.v["sens"], "sens")
        self._marcar(g, "Começar também quando o softphone abrir o microfone", self.b["pelo_mic"], "pelo_mic")
        self._marcar(g, "Descartar se ninguém falar no microfone (toque não atendido)", self.b["descartar"],
                     "descartar")
        self._marcar(g, "Incluir os 5 s anteriores ao início (o microfone fica aberto enquanto aguarda)",
                     self.b["pre"], "pre")
        self._dica(g, "Automático começa quando o softphone toca som no fone. Sensibilidade alta: 1 s de som "
                   "(pega toques curtos e notificações); normal: 2 s; baixa: 3 s de som mais forte.")

        g = self._grupo(q, "Fim da gravação automática")
        self._opcao(g, "Como termina", FIM, self.v["fim"])
        self._opcao(g, "Silêncio para encerrar", SILENCIOS, self.v["silencio"], "silencio")
        self._opcao(g, "Avisar depois de", AVISOS, self.v["aviso_seg"], "aviso")
        self._opcao(g, "Limite de segurança", LIMITES, self.v["limite"], "limite")
        self._marcar(g, "Oferecer juntar quando o cliente liga de volta em até 1 min", self.b["juntar"])
        self._dica(g, "Avisar: você para e o gravador avisa quando a ligação parece encerrada. O limite encerra "
                   "gravações esquecidas. A gravação manual termina quando você clica em Parar.")

    def _aplicar_perfil(self):
        nome = self.var_perfil.get()
        for p in PERFIS:
            if p[0] == nome:
                self.v["inicio"].set(p[2])
                self.v["fim"].set(p[3])
        self._atualizar_dependentes()

    def _atualizar_dependentes(self):
        auto = self.v["inicio"].get() == "Automático"
        fim = self.v["fim"].get()
        for chave, ligado in (("sens", auto), ("pelo_mic", auto), ("descartar", auto), ("pre", auto),
                              ("silencio", auto and fim == "Automático"), ("aviso", auto and fim == "Avisar"),
                              ("limite", auto and fim != "Automático")):
            if chave in self.w:
                ui.ativar(self.w[chave], ligado)
        ativo = next((p for p in PERFIS if (p[2], p[3]) == (self.v["inicio"].get(), fim)), None)
        self.var_perfil.set(ativo[0] if ativo else "")
        if hasattr(self, "lbl_perfil"):
            self.lbl_perfil.configure(text=ativo[1].replace("\n", " ") if ativo else
                                      "Personalizado: combinação própria de início e fim.")

    # ---------------------------------------------------------------- ticket
    def aba_ticket(self, q):
        g = self._grupo(q, "Pergunta do ticket")
        self._opcao(g, "Quando perguntar", TICKET_QUANDO, self.v["ticket_quando"], largura=14,
                    comando=self._atualizar_ticket)
        self._opcao(g, "Se ninguém responder", TICKET_ESPERA, self.v["ticket_espera"], "espera")
        self._marcar(g, "Confirmar ao parar, mesmo com o ticket já preenchido", self.b["confirmar"], "confirmar")
        self._marcar(g, "Lembrar de informar o ticket depois de 1 minuto de gravação", self.b["lembrar"])
        self._marcar(g, "Sugerir o número de ticket copiado (por exemplo, de um sistema de tickets)", self.b["sugerir"])
        self._dica(g, "Ao parar, a janela oferece: informar o ticket, usar o número copiado (se houver) ou deixar "
                   "sem ticket. Sem resposta no tempo escolhido, salva com o ticket do campo ou como 'Sem ticket'. "
                   "Nunca: salva direto.")
        g = self._grupo(q, "Arquivo salvo")
        self._dica(g, "Um MP3 estéreo por ligação (esquerda: você; direita: cliente), numa pasta por mês. "
                   "Exemplo: 2026-12 Dezembro\\03-12 15h30 - Ticket 12345.mp3")
        self._dica(g, "Cada gravação entra no registro_gravacoes.csv da pasta: ticket, data, início, fim, "
                   "duração, usuário, arquivo e SHA-256 (a impressão digital do áudio, que mostra se ele foi alterado).")

    def _atualizar_ticket(self):
        _inicio, final = TICKET_QUANDO[self.v["ticket_quando"].get()]
        for chave in ("espera", "confirmar"):
            if chave in self.w:
                ui.ativar(self.w[chave], final)

    # ---------------------------------------------------------- pausa/avisos
    def aba_avisos(self, q):
        g = self._grupo(q, "Pausa")
        self._opcao(g, "Pausa pelo atalho dura", PAUSA_ATALHO, self.v["pausa_atalho"])
        self._dica(g, "Durante a pausa, ligações não começam a ser gravadas sozinhas. Uma gravação em andamento "
                   "continua. O botão Pausar abre a escolha de motivo e tempo.")
        g = self._grupo(q, "Reuniões")
        ttk.Checkbutton(g, text="Pausar sozinho enquanto houver uma reunião aberta (Meet, Teams, Zoom)",
                        variable=self.b["reuniao"], command=self._atualizar_reuniao).grid(
            row=g.linha, column=0, columnspan=2, sticky="w", pady=px(2))
        g.linha += 1
        ttk.Label(g, text="Outras palavras").grid(row=g.linha, column=0, sticky="w", pady=px(3), padx=(0, px(12)))
        self.w["palavras"] = ttk.Entry(g, textvariable=self.v["palavras"], width=30)
        self.w["palavras"].grid(row=g.linha, column=1, sticky="w", pady=px(3))
        g.linha += 1
        self._dica(g, "O gravador olha o título das janelas (no navegador, a aba que está na frente). A pausa "
                   "termina 10 s depois que a reunião fecha. Outras palavras: separe por vírgula, ex.: Webex, "
                   "Jitsi.")

        g = self._grupo(q, "Avisos")
        self._marcar(g, "Bipe ao iniciar e ao parar", self.b["sons"])
        self._marcar(g, "Notificações do Windows (fim da pausa, ligação encerrada)", self.b["notif"])

    def _atualizar_reuniao(self):
        if "palavras" in self.w:
            self.w["palavras"].state(["!disabled"] if self.b["reuniao"].get() else ["disabled"])

    # ----------------------------------------------------------------- áudio
    def aba_audio(self, q):
        self.montar_audio(q)
        for texto, var in (("Remover o vazamento entre as vozes (recomendado)", self.b["limpar"]),
                           ("Equilibrar o volume e tirar o ruído grave ao salvar", self.b["normalizar"]),
                           ("Avisar se um dos lados ficar sem som por 20 s durante a gravação", self.b["mudo"])):
            ttk.Checkbutton(q, text=texto, variable=var).pack(anchor="w", pady=(px(2), 0))

    def aba_softphone(self, q):
        self.montar_softphone(q)

    def aba_arquivos(self, q):
        self.montar_pasta(q)

    # ------------------------------------------------------------------ LGPD
    def aba_lgpd(self, q):
        g = self._grupo(q, "Prazo de guarda das gravações")
        self._opcao(g, "Ao passar do prazo", RETENCAO_MODOS, self.v["ret_modo"], largura=26,
                    comando=self._contar_vencidas)
        self._opcao(g, "Prazo", RETENCAO_DIAS, self.v["ret_dias"], "ret_dias", largura=10,
                    comando=self._contar_vencidas)
        self._dica(g, "A verificação é feita ao abrir o programa e a cada 6 horas. A exclusão é definitiva (não "
                   "passa pela Lixeira) e fica anotada no registro_gravacoes.csv, que é mantido.")

        g = self._grupo(q, "Agora")
        self.lbl_vencidas = ttk.Label(g, text="", wraplength=px(520), justify="left")
        self.lbl_vencidas.grid(row=0, column=0, columnspan=2, sticky="w")
        botoes = ttk.Frame(g)
        botoes.grid(row=1, column=0, columnspan=2, sticky="w", pady=(px(8), 0))
        self.btn_excluir = ttk.Button(botoes, text="Excluir agora", style="Perigo.TButton", command=self._excluir)
        self.btn_excluir.pack(side="left")
        ttk.Button(botoes, text="Abrir pasta", command=lambda: sistema.abrir_no_explorer(self.var_pasta.get())).pack(
            side="left", padx=px(6))
        g.linha = 2

        g = self._grupo(q, "Referência")
        self._dica(g, "O Decreto 13.135/2026 (art. 19) pede que o SAC dos setores regulados guarde as gravações por "
                   "no mínimo 90 dias. A LGPD (arts. 15 e 16) pede que dados pessoais, como a voz, não sejam "
                   "guardados além do necessário. Confirme o prazo com o jurídico antes de usar.")

    def _contar_vencidas(self):
        if not hasattr(self, "lbl_vencidas"):
            return
        dias = RETENCAO_DIAS[self.v["ret_dias"].get()]
        ui.ativar(self.w["ret_dias"], RETENCAO_MODOS[self.v["ret_modo"].get()] != "desligado")
        try:
            self.vencidas = registro.vencidas({**self.cfg, "pasta": self.var_pasta.get()}, dias)
        except OSError:
            self.vencidas = []
        if self.vencidas:
            total = registro.tamanho_legivel(sum(t for _c, _d, t in self.vencidas))
            self.lbl_vencidas.configure(text=f"{len(self.vencidas)} gravações passaram de {dias} dias ({total}). "
                                             f"A mais antiga é de {self.vencidas[0][1]:%d/%m/%Y}.")
            self.btn_excluir.state(["!disabled"])
        else:
            self.lbl_vencidas.configure(text=f"Nenhuma gravação passou de {dias} dias.")
            self.btn_excluir.state(["disabled"])

    def _excluir(self):
        if self.btn_excluir.cget("text") != "Confirmar exclusão":
            self.btn_excluir.configure(text="Confirmar exclusão")
            return
        self.btn_excluir.configure(text="Excluir agora")
        dias = RETENCAO_DIAS[self.v["ret_dias"].get()]
        feitas, total, erros = registro.excluir({**self.cfg, "pasta": self.var_pasta.get()}, self.vencidas, dias)
        sistema.log.info("Exclusão manual (LGPD): %d gravações, %s. Erros: %s", feitas,
                         registro.tamanho_legivel(total), erros or "nenhum")
        self._contar_vencidas()
        self._msg(self.lbl_vencidas, f"{feitas} gravações excluídas ({registro.tamanho_legivel(total)})." +
                  (f" {len(erros)} não puderam ser excluídas." if erros else ""), "perigo" if erros else "ok")

    # -------------------------------------------------------------- programa
    def aba_programa(self, q):
        g = self._grupo(q, "Janela")
        self._marcar(g, "Manter a janela na frente dos outros programas", self.b["frente"])
        cb = self._marcar(g, "Abrir junto com o Windows (minimizado perto do relógio)", self.var_windows)
        if not sys.platform.startswith("win"):
            cb.state(["disabled"])
        self._opcao(g, "Tema", TEMAS, self.v["tema"], largura=10, comando=lambda: None)

        g = self._grupo(q, "Atalhos de teclado")
        for titulo, var, evento in (("Gravar / parar", self.var_atalho, "atalho"),
                                    ("Pausar / retomar", self.var_atalho_pausa, "pausa_rapida")):
            ttk.Label(g, text=titulo).grid(row=g.linha, column=0, sticky="w", pady=px(3), padx=(0, px(12)))
            campo = CapturaAtalho(g, var, lambda e=evento, v=var: self._verificar_atalho(e, v))
            campo.grid(row=g.linha, column=1, sticky="w", pady=px(3))
            if self.gravando:  # os atalhos continuam valendo para parar a gravação
                campo.state(["disabled"])
            g.linha += 1
            texto, tipo = ESTADO_ATALHO.get(self.estado_atalhos.get(evento), ("", "suave"))
            lbl = ttk.Label(g, text=texto, style=f"{tipo.capitalize()}Cor.TLabel")
            lbl.grid(row=g.linha, column=1, sticky="w")
            g.linha += 1
            self.lbl_atalho_estado[evento] = lbl
        if self.gravando:
            self._dica(g, "Para trocar os atalhos, termine a gravação. Enquanto isso eles continuam funcionando.")
        else:
            self._dica(g, "Clique no campo e aperte a combinação: Ctrl, Alt, Shift ou Win com uma letra, número ou "
                       "F1 a F12. Esc cancela. Com os Ajustes abertos, os atalhos ficam pausados.")
        self.lbl_atalho = ttk.Label(q, text="", style="PerigoCor.TLabel")
        self.lbl_atalho.pack(anchor="w")

    def _verificar_atalho(self, evento, var):
        texto, tipo = ESTADO_ATALHO[sistema.testar_atalho(var.get())]
        self.lbl_atalho_estado[evento].configure(text=texto, style=f"{tipo.capitalize()}Cor.TLabel")
        self.lbl_atalho.configure(text=self._validar_atalhos())

    # ----------------------------------------------------------- diagnóstico
    def aba_diagnostico(self, q):
        if self.diag_app is not None:
            self._montar_audio_ao_vivo(q)
        g = self._grupo(q, "Programa")
        aprendido = {True: "mantém o microfone aberto", False: "abre o microfone só na ligação",
                     None: "ainda não observado"}
        resumo = (f"Versão {VERSAO} · {MODOS.get(self.cfg['modo'], self.cfg['modo'])} · observado: "
                  f"{', '.join(config.apps_para_detectar(self.cfg) or []) or 'qualquer programa'} · microfone do "
                  f"Softphone: {aprendido.get(self.cfg.get('segura_microfone'))}")
        ttk.Label(g, text=resumo, style="Suave.TLabel", wraplength=px(600), justify="left").grid(
            row=0, column=0, columnspan=2, sticky="w")
        botoes = ttk.Frame(g)
        botoes.grid(row=1, column=0, columnspan=2, sticky="w", pady=(px(6), 0))
        ttk.Button(botoes, text="Abrir log", command=lambda: sistema.abrir_arquivo(config.LOG_PATH)).pack(
            side="left")
        ttk.Button(botoes, text="Abrir configuração",
                   command=lambda: sistema.abrir_arquivo(config.CONFIG_PATH)).pack(side="left", padx=px(6))
        ttk.Button(botoes, text="Esquecer o aprendido", command=self._esquecer_aprendido).pack(side="left")
        self.btn_restaurar = ttk.Button(botoes, text="Restaurar padrões", command=self._restaurar)
        self.btn_restaurar.pack(side="left", padx=px(6))
        g.linha = 2
        self._dica(g, "Restaurar volta disparos, ticket, avisos e programa ao padrão (headset, pasta e softphone "
                   "ficam). Esquecer e restaurar valem ao clicar em Salvar.")
        self.lbl_diag = ttk.Label(q, text="")
        self.lbl_diag.pack(anchor="w")

    # ---------------------------------------------- áudio ao vivo (6.4)
    NIVEL_TEXTO = {"normal": "Normal", "instavel": "Instável", "erro": "Erro"}

    def _montar_audio_ao_vivo(self, q):
        """Os detalhes que saíram da janela principal: situação, ações, dispositivos, níveis e eventos.
        Todos os controles existem desde o início (a altura da janela não muda); o texto é atualizado."""
        g = self._grupo(q, "Áudio ao vivo")
        self.lbl_diag_nivel = ttk.Label(g, text="", style="Negrito.TLabel")
        self.lbl_diag_nivel.grid(row=0, column=0, sticky="w", padx=(0, px(12)))
        self.lbl_diag_texto = ttk.Label(g, text="\n", wraplength=px(470), justify="left")  # 2 linhas
        self.lbl_diag_texto.grid(row=0, column=1, sticky="w")
        botoes = ttk.Frame(g)
        botoes.grid(row=1, column=0, columnspan=2, sticky="w", pady=(px(8), px(6)))
        self.btn_diag_gravar_de = ttk.Button(botoes, text="Gravar da saída sugerida", style="Primario.TButton",
                                             command=self._diag_gravar_de)
        self.btn_diag_gravar_de.pack(side="left", padx=(0, px(6)))
        self.btn_diag_saida = ttk.Button(botoes, text="Trocar saída",
                                         command=lambda: self.diag_app._menu_dispositivos("saida",
                                                                                         self.btn_diag_saida))
        self.btn_diag_saida.pack(side="left", padx=(0, px(6)))
        self.btn_diag_mic = ttk.Button(botoes, text="Trocar microfone",
                                       command=lambda: self.diag_app._menu_dispositivos("mic", self.btn_diag_mic))
        self.btn_diag_mic.pack(side="left")
        self.diag_valores = {}
        linha = 2
        for chave, titulo in (("microfone", "Microfone"), ("saida", "Saída gravada"),
                              ("onde_toca", "Softphone tocando em")):
            ttk.Label(g, text=titulo, style="Suave.TLabel").grid(row=linha, column=0, sticky="w", pady=px(1))
            lbl = ttk.Label(g, text="")
            lbl.grid(row=linha, column=1, sticky="w")
            self.diag_valores[chave] = lbl
            linha += 1
        self.diag_barras = {}
        for chave, titulo in (("mic", "Você"), ("saida", "Cliente")):
            ttk.Label(g, text=titulo, style="Suave.TLabel").grid(row=linha, column=0, sticky="w", pady=px(2))
            barra = ttk.Progressbar(g, style="Medidor.Horizontal.TProgressbar", maximum=100, length=px(320))
            barra.grid(row=linha, column=1, sticky="w")
            self.diag_barras[chave] = barra
            linha += 1
        g.linha = linha

        g = self._grupo(q, "Eventos")
        self.lbl_eventos_titulo = ttk.Label(g, text="", style="Suave.TLabel")
        self.lbl_eventos_titulo.grid(row=0, column=0, columnspan=2, sticky="w")
        self.lbl_eventos = []
        for i in range(4):  # as 4 mudanças mais recentes, da mais nova para a mais antiga, uma linha cada
            hora = ttk.Label(g, text=" ", style="Suave.TLabel")
            hora.grid(row=i + 1, column=0, sticky="w", padx=(0, px(10)))
            texto = ttk.Label(g, text="")
            texto.grid(row=i + 1, column=1, sticky="w")
            self.lbl_eventos.append((hora, texto))
        g.linha = 5

    @staticmethod
    def _sem_prefixo(texto):
        """'Erro: sem som...' -> 'Sem som...' (o nível já aparece ao lado)."""
        for p in ("Erro: ", "Instável: "):
            if texto.startswith(p):
                texto = texto[len(p):]
                return texto[:1].upper() + texto[1:]
        return texto

    def _diag_gravar_de(self):
        d = self.diag_app.estado_diagnostico()
        if d.get("sugestao"):
            self.diag_app._trocar_dispositivo("saida", d["sugestao"])
            self._atualizar_diag(agendar=False)

    def _atualizar_diag(self, agendar=True):
        if agendar and getattr(self, "_diag_after", None):
            self.win.after_cancel(self._diag_after)  # uma só atualização em andamento
        self._diag_after = None
        if self.diag_app is None or not self.win.winfo_exists() or self._aba_atual() != "diagnostico":
            return
        d = self.diag_app.estado_diagnostico()
        estilo = {"normal": "OkCor", "instavel": "AlertaCor", "erro": "PerigoCor"}.get(d["nivel"], "Suave")
        self.lbl_diag_nivel.configure(text=self.NIVEL_TEXTO.get(d["nivel"], "Parado"),
                                      style=f"{estilo}.TLabel")
        self.lbl_diag_texto.configure(text=self._sem_prefixo(d["texto"]))
        gravando = d["gravando"]
        for b in (self.btn_diag_saida, self.btn_diag_mic):
            b.state(["!disabled"] if gravando else ["disabled"])
        sug = d.get("sugestao")
        self.btn_diag_gravar_de.configure(text=f"Gravar de {sug.split(' (')[0]}" if sug else
                                          "Gravar da saída sugerida")
        self.btn_diag_gravar_de.state(["!disabled"] if (gravando and sug) else ["disabled"])
        for chave in ("microfone", "saida"):
            if gravando:
                nome, situacao = d[chave]
                self.diag_valores[chave].configure(text=f"{nome} · {situacao}")
            else:
                self.diag_valores[chave].configure(text="—")
        self.diag_valores["onde_toca"].configure(text=d.get("onde_toca", "—"))
        niveis = d.get("niveis") or (0.0, 0.0)
        for chave, nivel in zip(("mic", "saida"), niveis):
            self.diag_barras[chave]["value"] = min(100, (nivel ** 0.5) * 140)
        eventos = list(reversed(d["eventos"]))[:4]
        self.lbl_eventos_titulo.configure(text=d["titulo_eventos"] if eventos else
                                          "Nenhum evento ainda. Eles aparecem durante a gravação.")
        for i, (hora, texto) in enumerate(self.lbl_eventos):
            if i < len(eventos):
                quando, nivel, msg = eventos[i]
                hora.configure(text=f"{quando:%H:%M:%S}")
                linha = f"{self.NIVEL_TEXTO[nivel]} · {self._sem_prefixo(msg)}"
                texto.configure(text=linha if len(linha) <= 80 else linha[:79] + "…",
                                style={"erro": "PerigoCor.TLabel", "instavel": "AlertaCor.TLabel"}.get(
                                    nivel, "TLabel"))
            else:
                hora.configure(text=" ")
                texto.configure(text="")
        if agendar:
            self._diag_after = self.win.after(250 if gravando else 1000, self._atualizar_diag)

    def _esquecer_aprendido(self):
        self.cfg["segura_microfone"] = None
        self._msg(self.lbl_diag, "Pronto. Vale ao clicar em Salvar.", "ok")

    def _restaurar(self):
        if self.btn_restaurar.cget("text") != "Confirmar":
            self.btn_restaurar.configure(text="Confirmar")
            self._msg(self.lbl_diag, "Clique em Confirmar para restaurar os padrões.", "alerta")
            return
        padrao = config.padroes()
        padrao["modo"] = self.cfg["modo"]
        self._criar_variaveis(padrao)
        self.btn_restaurar.configure(text="Restaurar padrões")
        self._msg(self.lbl_diag, "Padrões restaurados. Clique em Salvar para aplicar.", "ok")

    # ---------------------------------------------------------------- ações
    def cancelar(self):
        self._parar_monitor()
        self._parar_detector()
        self.win.destroy()
        if self.ao_fechar:
            self.ao_fechar()

    def _ir_para_assistente(self):
        self.cancelar()
        self.abrir_assistente()

    def _validar_atalhos(self):
        a, p = self.var_atalho.get().strip().lower(), self.var_atalho_pausa.get().strip().lower()
        if not sistema.atalho_valido(a) or not sistema.atalho_valido(p):
            return "Combinação inválida. Use Ctrl, Alt, Shift ou Win com uma letra, número ou F1 a F12."
        if a == p:
            return "Os dois atalhos precisam ser diferentes."
        return ""

    def salvar(self):
        if not self._validar_softphone():
            self.ir_para("softphone")
            self._validar_softphone()
            return
        erro = self._validar_atalhos()
        if erro:
            self.ir_para("programa")
            self.lbl_atalho.configure(text=erro)
            return
        c = self.cfg
        c["microfone"] = self._nome_do_rotulo(self.var_mic.get())
        c["saida"] = self._nome_do_rotulo(self.var_saida.get())
        c["modo"] = self.var_modo.get()
        c["inicio_automatico"] = self.v["inicio"].get() == "Automático"
        fim = self.v["fim"].get()
        c["parar_sozinho"] = fim == "Automático"
        c["aviso_fim"] = fim != "Manual"
        c["sensibilidade"] = SENSIBILIDADES[self.v["sens"].get()]
        c["iniciar_pelo_microfone"] = self.b["pelo_mic"].get()
        c["descartar_sem_voz"] = self.b["descartar"].get()
        c["silencio_fim_seg"] = SILENCIOS[self.v["silencio"].get()]
        c["aviso_fim_seg"] = AVISOS[self.v["aviso_seg"].get()]
        c["limite_seguranca_min"] = LIMITES[self.v["limite"].get()]
        c["pedir_ticket_inicio"], c["perguntar_ticket_final"] = TICKET_QUANDO[self.v["ticket_quando"].get()]
        c["ticket_espera_min"] = TICKET_ESPERA[self.v["ticket_espera"].get()]
        c["pausa_atalho_min"] = PAUSA_ATALHO[self.v["pausa_atalho"].get()]
        c["sons"] = self.b["sons"].get()
        c["notificacoes"] = self.b["notif"].get()
        c["manter_na_frente"] = self.b["frente"].get()
        c["limpar_vazamento"] = self.b["limpar"].get()
        c["tema"] = TEMAS[self.v["tema"].get()]
        c["pre_gravacao"] = self.b["pre"].get()
        c["normalizar_volume"] = self.b["normalizar"].get()
        c["alerta_canal_mudo"] = self.b["mudo"].get()
        c["lembrar_ticket"] = self.b["lembrar"].get()
        c["confirmar_ticket_fim"] = self.b["confirmar"].get()
        c["sugerir_ticket_copiado"] = self.b["sugerir"].get()
        c["pausa_reuniao"] = self.b["reuniao"].get()
        c["palavras_reuniao"] = [p.strip() for p in self.v["palavras"].get().split(",") if p.strip()]
        c["juntar_retorno"] = self.b["juntar"].get()
        c["retencao_modo"] = RETENCAO_MODOS[self.v["ret_modo"].get()]
        c["retencao_dias"] = RETENCAO_DIAS[self.v["ret_dias"].get()]
        c["atalho"] = self.var_atalho.get().strip().lower()
        c["atalho_pausa"] = self.var_atalho_pausa.get().strip().lower()
        c["pasta"] = self.var_pasta.get()
        c["mp3_kbps"] = QUALIDADES[self.var_qualidade.get()]
        c["assistente_concluido"] = True
        self._parar_monitor()
        self._parar_detector()
        janelas = self.var_windows.get()
        self.win.destroy()
        self.ao_salvar(c, janelas)
