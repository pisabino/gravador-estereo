"""Central de configurações: navegação lateral, uma página por assunto.

A página "Disparos" concentra o que acontece sozinho e o que fica com o
analista: início, fim, aviso de fim, limite de segurança e perfis prontos.
"""
import os
import sys

import customtkinter as ctk

from . import VERSAO, config, sistema, tema
from .assistente import Assistente
from .config import MODOS, QUALIDADES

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

PAGINAS = (
    ("disparos", "⚡  Disparos"),
    ("ticket", "🎫  Ticket e salvamento"),
    ("avisos", "🔔  Pausa e avisos"),
    ("audio", "🎧  Áudio"),
    ("softphone", "📞  softphone"),
    ("arquivos", "📂  Arquivos"),
    ("programa", "🖥  Programa"),
    ("diagnostico", "🩺  Diagnóstico"),
)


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


class CentralConfiguracoes(Assistente):
    """Reaproveita as telas do assistente (áudio, softphone). Ao salvar chama
    ao_salvar(novo_cfg, iniciar_com_windows)."""

    MODOS_EXIBIDOS = ("detectar", "chrome", "edge", "firefox", "app")

    def __init__(self, master, cfg, ao_salvar, ao_fechar=None, abrir_assistente=None, ultima_gravacao=None,
                 pagina="disparos"):
        ctk.CTkToplevel.__init__(self, master, fg_color=tema.FUNDO)
        self.title("Ajustes do Gravador Estéreo")
        self.geometry("880x660")
        self.minsize(820, 560)
        self.attributes("-topmost", True)
        self.protocol("WM_DELETE_WINDOW", self.cancelar)
        self.bind("<Escape>", lambda e: self.cancelar())
        self.ao_salvar = ao_salvar
        self.ao_fechar = ao_fechar
        self.abrir_assistente = abrir_assistente
        self.ultima_gravacao = ultima_gravacao
        self._preparar(cfg)
        self._criar_variaveis()

        # coluna da esquerda: navegação
        lateral = ctk.CTkFrame(self, fg_color=tema.FUNDO_SUAVE, corner_radius=0, width=220)
        lateral.pack(side="left", fill="y")
        lateral.pack_propagate(False)
        ctk.CTkFrame(self, width=1, fg_color=tema.BORDA, corner_radius=0).pack(side="left", fill="y")
        cab = ctk.CTkFrame(lateral, fg_color="transparent")
        cab.pack(fill="x", padx=16, pady=(18, 14))
        ctk.CTkLabel(cab, text="", image=tema.logo_ctk(34)).pack(side="left")
        nomes = ctk.CTkFrame(cab, fg_color="transparent")
        nomes.pack(side="left", padx=10)
        tema.rotulo(nomes, "Ajustes", 15, True, height=20).pack(anchor="w")
        tema.rotulo(nomes, "Gravador Estéreo", 11, suave=True, height=16).pack(anchor="w")
        self.botoes_nav = {}
        for chave, texto in PAGINAS:
            b = ctk.CTkButton(lateral, text=texto, anchor="w", height=36, corner_radius=8, font=tema.fonte(12, True),
                              fg_color="transparent", hover_color=tema.HOVER, text_color=tema.TEXTO,
                              command=lambda c=chave: self.ir_para(c))
            b.pack(fill="x", padx=10, pady=1)
            self.botoes_nav[chave] = b
        tema.Pilula(lateral, f"Versão {VERSAO}", "cinza").pack(side="bottom", anchor="w", padx=16, pady=16)

        # coluna da direita: rodapé fixo e conteúdo com rolagem
        direita = ctk.CTkFrame(self, fg_color="transparent")
        direita.pack(side="left", fill="both", expand=True)
        rodape = ctk.CTkFrame(direita, fg_color="transparent")
        rodape.pack(fill="x", side="bottom", padx=24, pady=14)
        if abrir_assistente:
            tema.botao_secundario(rodape, "Assistente passo a passo", self._ir_para_assistente,
                                  width=190, height=38).pack(side="left")
        tema.botao_primario(rodape, "Salvar", self.salvar, width=120, height=38).pack(side="right")
        tema.botao_secundario(rodape, "Cancelar", self.cancelar, width=100, height=38).pack(side="right", padx=8)
        tema.separador(direita).pack(fill="x", side="bottom")
        self.corpo = ctk.CTkScrollableFrame(direita, fg_color="transparent", scrollbar_button_color=tema.BORDA,
                                            scrollbar_button_hover_color=("#d1d5db", "#3f3f46"))
        self.corpo.pack(fill="both", expand=True, padx=(24, 8), pady=(16, 0))

        self.pagina = None
        self.ir_para(pagina)
        self.after(150, self.lift)

    def _largura_texto(self):
        return 560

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
        }
        chaves = {
            "pelo_mic": c.get("iniciar_pelo_microfone", True),
            "descartar": c.get("descartar_sem_voz", True),
            "sons": c.get("sons", True),
            "notif": c.get("notificacoes", True),
            "frente": c.get("manter_na_frente", True),
            "limpar": c.get("limpar_vazamento", True),
        }
        if origem is None:
            self.v = {k: ctk.StringVar(value=v) for k, v in valores.items()}
            self.b = {k: ctk.BooleanVar(value=v) for k, v in chaves.items()}
            self.var_limpar = self.b["limpar"]
            self.var_windows = ctk.BooleanVar(value=sistema.inicia_com_windows())
            self.var_atalho = ctk.StringVar(value=c["atalho"])
            self.var_atalho_pausa = ctk.StringVar(value=c.get("atalho_pausa", "ctrl+alt+p"))
            if c["modo"] == "manual":
                self.var_modo.set("detectar")
            for var in (self.v["inicio"], self.v["fim"]):
                var.trace_add("write", lambda *_: self._atualizar_perfis())
        else:
            for k, v in valores.items():
                self.v[k].set(v)
            for k, v in chaves.items():
                self.b[k].set(v)
            self.var_atalho.set(c["atalho"])
            self.var_atalho_pausa.set(c.get("atalho_pausa", "ctrl+alt+p"))

    # ------------------------------------------------------------- navegação
    def ir_para(self, pagina):
        self.pagina = pagina
        for chave, b in self.botoes_nav.items():
            if chave == pagina:
                b.configure(fg_color=tema.PRIMARIO, hover_color=tema.PRIMARIO_HOVER, text_color=tema.TEXTO_PRIMARIO)
            else:
                b.configure(fg_color="transparent", hover_color=tema.HOVER, text_color=tema.TEXTO)
        self._limpar_corpo()
        self.cards_perfil = {}
        for nome in ("w_sens", "w_pelo_mic", "w_descartar", "w_silencio", "w_aviso", "w_limite", "w_espera"):
            setattr(self, nome, None)
        {"disparos": self.pg_disparos, "ticket": self.pg_ticket, "avisos": self.pg_avisos,
         "audio": self.pg_audio_central, "softphone": self.pg_softphone, "arquivos": self.pg_arquivos,
         "programa": self.pg_programa, "diagnostico": self.pg_diagnostico}[pagina]()
        try:
            self.corpo._parent_canvas.yview_moveto(0)
        except Exception:
            pass

    # ----------------------------------------------------------- componentes
    def _grupo(self, titulo, descricao=""):
        """Cartão com título; as opções entram como linhas separadas por traço."""
        tema.rotulo(self.corpo, titulo, 13, True).pack(fill="x", pady=(14, 0))
        if descricao:
            tema.rotulo(self.corpo, descricao, 12, suave=True, wraplength=self._largura_texto()).pack(fill="x")
        g = tema.cartao(self.corpo)
        g.pack(fill="x", pady=(8, 0))
        g.linhas = 0
        return g

    def _nova_linha(self, grupo):
        if grupo.linhas:
            tema.separador(grupo).pack(fill="x", padx=14)
        grupo.linhas += 1
        linha = ctk.CTkFrame(grupo, fg_color="transparent")
        linha.pack(fill="x", padx=16, pady=12)
        return linha

    def _textos(self, linha, titulo, descricao, largura=380):
        caixa = ctk.CTkFrame(linha, fg_color="transparent")
        caixa.pack(side="left", fill="x", expand=True, anchor="n")
        tema.rotulo(caixa, titulo, 13, True).pack(fill="x")
        if descricao:
            tema.rotulo(caixa, descricao, 12, suave=True, wraplength=largura).pack(fill="x")
        return caixa

    def _linha_chave(self, grupo, titulo, descricao, var, comando=None):
        linha = self._nova_linha(grupo)
        sw = tema.chave(linha, "", var, comando)
        sw.pack(side="right", anchor="n")
        self._textos(linha, titulo, descricao, 440)
        return sw

    def _linha_escolha(self, grupo, titulo, descricao, valores, var, comando=None):
        linha = self._nova_linha(grupo)
        caixa = self._textos(linha, titulo, descricao, 520)
        seg = tema.segmentado(caixa, valores, var, comando)
        seg.pack(anchor="w", pady=(8, 0))
        return seg

    def _nota(self, texto, tipo="azul"):
        caixa = ctk.CTkFrame(self.corpo, fg_color=tema.PILULAS[tipo][0], border_color=tema.PILULAS[tipo][2],
                             border_width=1, corner_radius=10)
        caixa.pack(fill="x", pady=(10, 0))
        ctk.CTkLabel(caixa, text=texto, text_color=tema.PILULAS[tipo][1], font=tema.fonte(12), anchor="w",
                     justify="left", wraplength=self._largura_texto() - 20).pack(fill="x", padx=12, pady=8)
        return caixa

    # ------------------------------------------------------------- disparos
    def pg_disparos(self):
        self._titulo("Disparos", "Escolha o que o gravador faz sozinho e o que fica com você. "
                     "O botão, o atalho e o menu perto do relógio sempre funcionam.")
        tema.rotulo(self.corpo, "Perfil rápido", 13, True).pack(fill="x")
        grade = ctk.CTkFrame(self.corpo, fg_color="transparent")
        grade.pack(fill="x", pady=(8, 0))
        grade.grid_columnconfigure((0, 1, 2), weight=1, uniform="p")
        for i, (nome, desc, ini, fim) in enumerate(PERFIS):
            card = tema.cartao(grade)
            card.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 8, 0))
            topo = ctk.CTkFrame(card, fg_color="transparent")
            topo.pack(fill="x", padx=12, pady=(12, 0))
            titulo = tema.rotulo(topo, nome, 13, True)
            titulo.pack(side="left")
            texto = tema.rotulo(card, desc, 11, suave=True)
            texto.pack(fill="x", padx=12, pady=(4, 0))
            rodape = ctk.CTkFrame(card, fg_color="transparent", height=26)
            rodape.pack(fill="x", padx=12, pady=(6, 12))
            if nome == "Semiautomático":
                tema.Pilula(rodape, "Recomendado", "verde", 10).pack(side="left")
            for w in (card, topo, titulo, texto, rodape):
                w.bind("<Button-1>", lambda e, a=ini, b=fim: self._aplicar_perfil(a, b))
            self.cards_perfil[nome] = (card, ini, fim)
        self.lbl_perfil = tema.rotulo(self.corpo, "", 12, suave=True)
        self.lbl_perfil.pack(fill="x", pady=(6, 0))

        g = self._grupo("Início da gravação")
        self._linha_escolha(g, "Como a gravação começa",
                            "Automático: começa quando o softphone toca som no fone (toque ou voz do cliente). "
                            "Manual: você clica em Iniciar ou usa o atalho.",
                            INICIO, self.v["inicio"], lambda _v: self._atualizar_dependentes())
        self.w_sens = self._linha_escolha(
            g, "Sensibilidade", "Alta: 1 s de som já começa (pega toques curtos, mas também notificações). "
            "Normal: 2 s. Baixa: 3 s de som mais forte.", SENSIBILIDADES, self.v["sens"])
        self.w_pelo_mic = self._linha_chave(
            g, "Começar também quando o softphone abrir o microfone",
            "Vale para programas que só abrem o microfone durante a ligação.", self.b["pelo_mic"])
        self.w_descartar = self._linha_chave(
            g, "Descartar se ninguém falar no microfone",
            "Gravações automáticas sem a sua voz (toque não atendido) são apagadas.", self.b["descartar"])

        g = self._grupo("Fim da gravação", "Vale para as gravações que começaram sozinhas. "
                        "A gravação manual termina quando você clica em Parar.")
        self._linha_escolha(g, "Como a gravação termina",
                            "Automático: para sozinha quando a ligação parece encerrada. "
                            "Avisar: você para, e o gravador avisa quando a ligação parece encerrada. "
                            "Manual: você para, sem aviso.",
                            FIM, self.v["fim"], lambda _v: self._atualizar_dependentes())
        self.w_silencio = self._linha_escolha(
            g, "Silêncio para encerrar", "Tempo sem som do cliente e sem a sua voz. Tempos curtos podem dividir "
            "um atendimento com espera em mais de um arquivo.", SILENCIOS, self.v["silencio"])
        self.w_aviso = self._linha_escolha(
            g, "Avisar depois de", "Tempo sem ninguém falar até o bipe e a notificação.", AVISOS,
            self.v["aviso_seg"])
        self.w_limite = self._linha_escolha(
            g, "Limite de segurança", "Se ninguém falar por esse tempo, a gravação é encerrada e salva. "
            "Evita gravações esquecidas abertas.", LIMITES, self.v["limite"])
        self._atualizar_dependentes()

    def _aplicar_perfil(self, inicio, fim):
        self.v["inicio"].set(inicio)
        self.v["fim"].set(fim)
        self._atualizar_dependentes()

    def _atualizar_perfis(self):
        if not getattr(self, "cards_perfil", None):
            return
        ativo = None
        for nome, (card, ini, fim) in self.cards_perfil.items():
            igual = (self.v["inicio"].get(), self.v["fim"].get()) == (ini, fim)
            try:
                card.configure(border_color=tema.PRIMARIO if igual else tema.BORDA, border_width=2 if igual else 1)
            except Exception:
                return
            if igual:
                ativo = nome
        if hasattr(self, "lbl_perfil") and self.lbl_perfil.winfo_exists():
            self.lbl_perfil.configure(text=f"Perfil atual: {ativo}" if ativo else
                                      "Perfil atual: personalizado (combinação própria de início e fim)")

    def _atualizar_dependentes(self):
        auto = self.v["inicio"].get() == "Automático"
        fim = self.v["fim"].get()
        estados = (
            (getattr(self, "w_sens", None), auto),
            (getattr(self, "w_pelo_mic", None), auto),
            (getattr(self, "w_descartar", None), auto),
            (getattr(self, "w_silencio", None), auto and fim == "Automático"),
            (getattr(self, "w_aviso", None), auto and fim == "Avisar"),
            (getattr(self, "w_limite", None), auto and fim != "Automático"),
        )
        for w, ligado in estados:
            if w is not None and w.winfo_exists():
                w.configure(state="normal" if ligado else "disabled")
        self._atualizar_perfis()

    # ---------------------------------------------------------------- ticket
    def pg_ticket(self):
        self._titulo("Ticket e salvamento", "Quando o gravador pergunta o número do ticket e o que acontece "
                     "se ninguém responder. O campo Ticket da janela principal pode ser preenchido a qualquer momento.")
        g = self._grupo("Pergunta do ticket")
        self._linha_escolha(g, "Quando perguntar",
                            "No fim: só pergunta se o campo Ticket estiver vazio ao parar. "
                            "No início: abre a pergunta quando a gravação começa. "
                            "Nunca: salva direto, sem perguntar (salvamento automático).",
                            TICKET_QUANDO, self.v["ticket_quando"], lambda _v: self._atualizar_ticket())
        self.w_espera = self._linha_escolha(
            g, "Se ninguém responder", "Depois desse tempo, a gravação é salva como 'Sem ticket'. "
            "Esperar: a pergunta fica aberta até você responder.", TICKET_ESPERA, self.v["ticket_espera"])
        g = self._grupo("Arquivo salvo")
        linha = self._nova_linha(g)
        self._textos(linha, "Nome e pasta", "Um MP3 estéreo por ligação (esquerda: você, direita: cliente), "
                     "numa pasta por mês. Exemplo: 2026-12 Dezembro \\ 03-12 15h30 - Ticket 12345.mp3", 520)
        linha = self._nova_linha(g)
        self._textos(linha, "Registro", "Cada gravação entra no registro_gravacoes.csv da pasta: ticket, data, "
                     "início, fim, duração, usuário e arquivo.", 520)
        self._atualizar_ticket()

    def _atualizar_ticket(self):
        _inicio, final = TICKET_QUANDO[self.v["ticket_quando"].get()]
        w = getattr(self, "w_espera", None)
        if w is not None and w.winfo_exists():
            w.configure(state="normal" if final else "disabled")

    # ---------------------------------------------------------- pausa/avisos
    def pg_avisos(self):
        self._titulo("Pausa e avisos", "Pausa da gravação automática (reunião, intervalo, almoço) e os "
                     "sinais que o gravador dá.")
        g = self._grupo("Pausa")
        self._linha_escolha(g, f"Atalho de pausa ({self.var_atalho_pausa.get().upper()})",
                            "Por quanto tempo o atalho pausa. O botão Pausar continua abrindo o painel "
                            "com motivo e tempo.", PAUSA_ATALHO, self.v["pausa_atalho"])
        linha = self._nova_linha(g)
        self._textos(linha, "Durante a pausa", "Ligações não começam a ser gravadas sozinhas. "
                     "Uma gravação já em andamento continua até terminar. A pausa acaba sozinha no horário "
                     "escolhido.", 520)
        g = self._grupo("Avisos")
        self._linha_chave(g, "Bipe ao iniciar e ao parar", "Som curto no início e no fim de cada gravação e "
                          "quando a ligação parece encerrada.", self.b["sons"])
        self._linha_chave(g, "Notificações do Windows", "Balão perto do relógio no fim da pausa e quando a "
                          "ligação parece encerrada.", self.b["notif"])

    # ----------------------------------------------------------------- áudio
    def pg_audio_central(self):
        self.pg_audio()
        g = self._grupo("Separação das vozes")
        self._linha_chave(g, "Remover o vazamento entre as vozes",
                          "Tira do microfone a voz do cliente que vaza do fone. Recomendado.", self.b["limpar"])

    # -------------------------------------------------------------- arquivos
    def pg_arquivos(self):
        self._titulo("Arquivos", "Onde as gravações ficam e com qual qualidade.")
        tema.rotulo(self.corpo, "Pasta das gravações", 13, True).pack(fill="x", pady=(0, 6))
        self._linha_pasta()
        tema.rotulo(self.corpo, "Qualidade do áudio", 13, True).pack(fill="x")
        tema.segmentado(self.corpo, QUALIDADES, self.var_qualidade,
                        lambda _v: self._atualizar_tamanho()).pack(anchor="w", pady=(6, 2))
        self.lbl_tamanho = tema.rotulo(self.corpo, "", 12, suave=True)
        self.lbl_tamanho.pack(fill="x")
        self._atualizar_tamanho()

    # -------------------------------------------------------------- programa
    def pg_programa(self):
        self._titulo("Programa", "Janela, tema, inicialização e atalhos de teclado.")
        g = self._grupo("Janela")
        self._linha_chave(g, "Manter a janela na frente", "A janela do gravador fica sobre os outros programas.",
                          self.b["frente"])
        sw = self._linha_chave(g, "Abrir junto com o Windows", "O gravador abre sozinho, minimizado no ícone "
                               "perto do relógio.", self.var_windows)
        if not sys.platform.startswith("win"):
            sw.configure(state="disabled")
        self._linha_escolha(g, "Tema", "Claro segue o Painel de Status. Sistema acompanha o Windows.",
                            TEMAS, self.v["tema"])
        g = self._grupo("Atalhos de teclado", "Use Ctrl, Alt, Shift ou Win com uma letra, número ou F1 a F12. "
                        "Exemplo: ctrl+alt+g")
        for titulo, var in (("Gravar / parar", self.var_atalho), ("Pausar / retomar", self.var_atalho_pausa)):
            linha = self._nova_linha(g)
            tema.campo(linha, var, width=170, height=34, font=tema.fonte(13, True),
                       justify="center").pack(side="right")
            self._textos(linha, titulo, "", 300)
        self.lbl_atalho = tema.rotulo(self.corpo, "", 12)
        self.lbl_atalho.pack(fill="x", pady=(6, 0))

    # ----------------------------------------------------------- diagnóstico
    def pg_diagnostico(self):
        self._titulo("Diagnóstico", "Informações para resolver problemas e restaurar o comportamento padrão.")
        g = self._grupo("Situação")
        aprendido = {True: "mantém o microfone aberto o tempo todo (decide pelo som)",
                     False: "abre o microfone só na ligação", None: "ainda não observado"}
        for titulo, valor in (("Versão", VERSAO), ("softphone", MODOS.get(self.cfg["modo"], self.cfg["modo"])),
                              ("Programa observado", ", ".join(config.apps_para_detectar(self.cfg) or []) or
                               "qualquer programa"),
                              ("Microfone do softphone", aprendido.get(self.cfg.get("segura_microfone")))):
            linha = self._nova_linha(g)
            tema.rotulo(linha, titulo, 12, suave=True, width=170).pack(side="left")
            tema.rotulo(linha, valor, 12, True, wraplength=360).pack(side="left", fill="x", expand=True)
        g = self._grupo("Arquivos do programa")
        for titulo, caminho in (("Log", config.LOG_PATH), ("Configuração", config.CONFIG_PATH)):
            linha = self._nova_linha(g)
            tema.botao_secundario(linha, "Abrir", lambda c=caminho: sistema.abrir_arquivo(c), width=80,
                                  height=30).pack(side="right")
            self._textos(linha, titulo, caminho, 420)
        if self.ultima_gravacao and os.path.exists(self.ultima_gravacao):
            linha = self._nova_linha(g)
            tema.botao_secundario(linha, "Mostrar", lambda: sistema.mostrar_arquivo(self.ultima_gravacao),
                                  width=80, height=30).pack(side="right")
            self._textos(linha, "Última gravação", os.path.basename(self.ultima_gravacao), 420)

        g = self._grupo("Restaurar")
        linha = self._nova_linha(g)
        tema.botao_secundario(linha, "Esquecer", self._esquecer_aprendido, width=100, height=30).pack(side="right")
        self._textos(linha, "Esquecer o que foi aprendido sobre o softphone",
                     "O gravador volta a observar se o softphone segura o microfone.", 400)
        linha = self._nova_linha(g)
        self.btn_restaurar = tema.botao_secundario(linha, "Restaurar", self._restaurar, width=100, height=30,
                                                   text_color=tema.PERIGO)
        self.btn_restaurar.pack(side="right")
        self._textos(linha, "Restaurar os padrões", "Volta disparos, ticket, avisos e programa ao padrão. "
                     "Headset, pasta e softphone não mudam. Vale ao clicar em Salvar.", 400)
        self.lbl_diag = tema.rotulo(self.corpo, "", 12)
        self.lbl_diag.pack(fill="x", pady=(8, 0))

    def _esquecer_aprendido(self):
        self.cfg["segura_microfone"] = None
        self.lbl_diag.configure(text="Pronto. Vale ao clicar em Salvar.", text_color=tema.PILULAS["verde"][1])

    def _restaurar(self):
        if self.btn_restaurar.cget("text") != "Confirmar":
            self.btn_restaurar.configure(text="Confirmar")
            self.lbl_diag.configure(text="Clique em Confirmar para restaurar os padrões.",
                                    text_color=tema.PILULAS["laranja"][1])
            return
        padrao = config.padroes()
        padrao["modo"] = self.cfg["modo"]
        self._criar_variaveis(padrao)
        self.btn_restaurar.configure(text="Restaurar")
        self.lbl_diag.configure(text="Padrões restaurados. Clique em Salvar para aplicar.",
                                text_color=tema.PILULAS["verde"][1])

    # ---------------------------------------------------------------- ações
    def _ir_para_assistente(self):
        self.cancelar()
        self.abrir_assistente()

    def _validar_atalhos(self):
        a, p = self.var_atalho.get().strip().lower(), self.var_atalho_pausa.get().strip().lower()
        if not sistema.atalho_valido(a) or not sistema.atalho_valido(p):
            return "Atalho inválido. Use, por exemplo, ctrl+alt+g."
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
            self.lbl_atalho.configure(text=erro, text_color=tema.PERIGO)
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
        c["atalho"] = self.var_atalho.get().strip().lower()
        c["atalho_pausa"] = self.var_atalho_pausa.get().strip().lower()
        c["pasta"] = self.var_pasta.get()
        c["mp3_kbps"] = QUALIDADES[self.var_qualidade.get()]
        c["assistente_concluido"] = True
        self._parar_monitor()
        self._parar_detector()
        janelas = self.var_windows.get()
        self.destroy()
        self.ao_salvar(c, janelas)
