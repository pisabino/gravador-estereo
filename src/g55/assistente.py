"""Assistente de configuração: dispositivos, softphone, pasta e qualidade."""
import os
import sys
from tkinter import filedialog

import customtkinter as ctk

from . import audio, deteccao, sessoes, sistema, tema
from .config import MODOS, QUALIDADES, apps_para_detectar

CINZA = tema.TEXTO_SUAVE
VERDE = tema.PILULAS["verde"][1]
AMARELO = tema.PILULAS["laranja"][1]
VERMELHO = tema.PILULAS["vermelho"][1]
PADRAO = "Padrão do Windows"


class Assistente(ctk.CTkToplevel):
    """Janela em passos. Ao concluir chama ao_concluir(novo_cfg, iniciar_com_windows)."""

    PASSOS = ("Boas-vindas", "Áudio", "softphone", "Gravações", "Pronto")
    MODOS_EXIBIDOS = ("detectar", "chrome", "edge", "firefox", "app", "manual")

    def __init__(self, master, cfg, ao_concluir, ao_fechar=None):
        super().__init__(master, fg_color=tema.FUNDO)
        self.title("Configurar o Gravador Estéreo")
        self.geometry("620x600")
        self.resizable(False, False)
        self.attributes("-topmost", True)
        self.protocol("WM_DELETE_WINDOW", self.cancelar)

        self.ao_concluir = ao_concluir
        self.ao_fechar = ao_fechar
        self.passo = 0
        self.f_peq = tema.fonte(12)

        # cabeçalho com o logo e os passos
        topo = ctk.CTkFrame(self, fg_color="transparent")
        topo.pack(fill="x", padx=24, pady=(18, 0))
        linha = ctk.CTkFrame(topo, fg_color="transparent")
        linha.pack(fill="x")
        ctk.CTkLabel(linha, text="", image=tema.logo_ctk(30)).pack(side="left")
        tema.rotulo(linha, "Configurar o gravador", 14, True).pack(side="left", padx=10)
        self.pil_passo = tema.Pilula(linha, "", "cinza")
        self.pil_passo.pack(side="right")
        self.lbl_passo = tema.rotulo(topo, "", 12, suave=True)
        self.lbl_passo.pack(anchor="w", pady=(10, 0))
        self.barra = ctk.CTkProgressBar(topo, height=6, corner_radius=3, progress_color=tema.PRIMARIO,
                                        fg_color=("#f3f4f6", "#27272a"))
        self.barra.pack(fill="x", pady=(4, 0))

        rodape = ctk.CTkFrame(self, fg_color="transparent")
        rodape.pack(fill="x", side="bottom", padx=24, pady=14)
        self.btn_voltar = tema.botao_secundario(rodape, "Voltar", self.voltar, width=110, height=38)
        self.btn_voltar.pack(side="left")
        self.btn_avancar = tema.botao_primario(rodape, "Avançar", self.avancar, width=140, height=38)
        self.btn_avancar.pack(side="right")
        tema.separador(self).pack(fill="x", side="bottom")

        self.corpo = ctk.CTkFrame(self, fg_color="transparent")
        self.corpo.pack(fill="both", expand=True, padx=24, pady=12)

        self._preparar(cfg)
        self.mostrar()
        self.after(150, self.lift)

    def _preparar(self, cfg):
        """Dados e variáveis comuns ao assistente e à central de configurações."""
        self.cfg = dict(cfg)
        self.monitor = None
        self.detector = None
        self.detector_limite = 0
        self.f_titulo = tema.fonte(19, True)
        self.f_texto = tema.fonte(13)
        self.f_peq = tema.fonte(12)
        # dados dos dispositivos
        try:
            self.mics, self.saidas, self.mic_padrao, self.saida_padrao = audio.listar_microfones_e_saidas()
        except Exception as e:
            sistema.log.exception("Falha ao listar dispositivos")
            self.mics, self.saidas, self.mic_padrao, self.saida_padrao = [], [], "", ""
            self.erro_dispositivos = str(e)
        else:
            self.erro_dispositivos = ""

        self.var_mic = ctk.StringVar(value=self._rotulo(self.cfg["microfone"], self.mic_padrao))
        self.var_saida = ctk.StringVar(value=self._rotulo(self.cfg["saida"], self.saida_padrao))
        self.var_modo = ctk.StringVar(value=self.cfg["modo"])
        self.var_pasta = ctk.StringVar(value=self.cfg["pasta"])
        kbps_para_nome = {v: k for k, v in QUALIDADES.items()}
        self.var_qualidade = ctk.StringVar(value=kbps_para_nome.get(self.cfg["mp3_kbps"], "Normal"))
        self.var_limpar = ctk.BooleanVar(value=self.cfg["limpar_vazamento"])
        self.var_parar = ctk.BooleanVar(value=self.cfg.get("parar_sozinho", False))
        self.var_windows = ctk.BooleanVar(value=sistema.inicia_com_windows() or not self.cfg["assistente_concluido"])

    # ------------------------------------------------------------------ util
    def _rotulo(self, nome, padrao):
        if not nome:
            return f"{PADRAO} ({padrao})" if padrao else PADRAO
        return nome

    def _nome_do_rotulo(self, rotulo):
        return "" if rotulo.startswith(PADRAO) else rotulo

    def _limpar_corpo(self):
        self._parar_monitor()
        self._parar_detector()
        for w in self.corpo.winfo_children():
            w.destroy()

    def _titulo(self, titulo, texto=""):
        ctk.CTkLabel(self.corpo, text=titulo, font=self.f_titulo, text_color=tema.TEXTO, anchor="w").pack(fill="x")
        if texto:
            ctk.CTkLabel(self.corpo, text=texto, font=self.f_texto, text_color=CINZA, anchor="w",
                         justify="left", wraplength=self._largura_texto()).pack(fill="x", pady=(4, 12))

    def _largura_texto(self):
        return 540

    # ------------------------------------------------------------- navegação
    def mostrar(self):
        self._limpar_corpo()
        total = len(self.PASSOS) - 1
        self.lbl_passo.configure(text=self.PASSOS[self.passo])
        self.pil_passo.configurar(f"Passo {self.passo + 1} de {len(self.PASSOS)}")
        self.barra.set(self.passo / total)
        self.btn_voltar.configure(state="normal" if self.passo > 0 else "disabled")
        self.btn_avancar.configure(text="Concluir" if self.passo == total else "Avançar")
        [self.pg_inicio, self.pg_audio, self.pg_softphone, self.pg_gravacoes, self.pg_resumo][self.passo]()

    def avancar(self):
        if self.passo == 2 and not self._validar_softphone():
            return
        if self.passo == len(self.PASSOS) - 1:
            self.concluir()
            return
        self.passo += 1
        self.mostrar()

    def voltar(self):
        if self.passo > 0:
            self.passo -= 1
            self.mostrar()

    def cancelar(self):
        self._parar_monitor()
        self._parar_detector()
        self.destroy()
        if self.ao_fechar:
            self.ao_fechar()

    def concluir(self):
        self.cfg["microfone"] = self._nome_do_rotulo(self.var_mic.get())
        self.cfg["saida"] = self._nome_do_rotulo(self.var_saida.get())
        self.cfg["modo"] = self.var_modo.get()
        self.cfg["pasta"] = self.var_pasta.get()
        self.cfg["mp3_kbps"] = QUALIDADES[self.var_qualidade.get()]
        self.cfg["limpar_vazamento"] = self.var_limpar.get()
        self.cfg["parar_sozinho"] = self.var_parar.get()
        self.cfg["assistente_concluido"] = True
        self._parar_monitor()
        self._parar_detector()
        self.destroy()
        self.ao_concluir(self.cfg, self.var_windows.get())

    # --------------------------------------------------------------- páginas
    def pg_inicio(self):
        self._titulo("Vamos configurar o gravador",
                     "São 3 passos rápidos. Você vai escolher o headset, mostrar ao gravador como "
                     "o softphone roda nesta máquina e onde guardar as gravações.")
        for item in ("🎧  Deixe o headset conectado.",
                     "📞  Tenha o softphone aberto. Vamos precisar de uma ligação de teste curta.",
                     "💾  Cada ligação vira um único MP3: esquerda = analista, direita = cliente."):
            ctk.CTkLabel(self.corpo, text=item, font=self.f_texto, text_color=tema.TEXTO,
                         anchor="w").pack(fill="x", pady=4)
        ctk.CTkLabel(self.corpo, text="Você pode refazer esta configuração quando quiser pelo botão "
                     "Ajustes.", font=self.f_peq, text_color=CINZA, anchor="w",
                     wraplength=540, justify="left").pack(fill="x", pady=(16, 0))

    def pg_audio(self):
        self._titulo("Qual headset você usa no softphone?",
                     "Escolha o microfone (sua voz) e a saída (onde você ouve o cliente). "
                     "Fale no microfone e toque algum som para conferir as barras.")
        if self.erro_dispositivos or not (self.mics and self.saidas):
            ctk.CTkLabel(self.corpo, text="Não consegui listar os dispositivos de áudio. "
                         "O gravador vai usar os padrões do Windows." +
                         (f"\n({self.erro_dispositivos})" if self.erro_dispositivos else ""),
                         text_color=AMARELO, wraplength=540, justify="left").pack(fill="x")
        op_mic = [self._rotulo("", self.mic_padrao)] + self.mics
        op_saida = [self._rotulo("", self.saida_padrao)] + self.saidas
        for titulo, var, opcoes, chave in (("Microfone  ·  Analista", self.var_mic, op_mic, "mic"),
                                           ("Saída de áudio  ·  Cliente", self.var_saida, op_saida, "saida")):
            bloco = tema.cartao(self.corpo)
            bloco.pack(fill="x", pady=6)
            tema.rotulo(bloco, titulo, 13, True).pack(fill="x", padx=14, pady=(10, 4))
            tema.lista(bloco, var, opcoes, lambda _v: self._reiniciar_monitor()).pack(fill="x", padx=14)
            barra = tema.barra_nivel(bloco)
            barra.set(0)
            barra.pack(fill="x", padx=14, pady=(8, 12))
            setattr(self, f"barra_{chave}", barra)
        self.lbl_monitor = ctk.CTkLabel(self.corpo, text="", font=self.f_peq, text_color=CINZA,
                                        anchor="w", wraplength=540, justify="left")
        self.lbl_monitor.pack(fill="x", pady=(4, 0))
        ctk.CTkLabel(self.corpo, text="Dica: use headset. Com caixa de som, o microfone capta a voz "
                     "do cliente.", font=self.f_peq, text_color=CINZA, anchor="w").pack(fill="x")
        self._reiniciar_monitor()

    def pg_softphone(self):
        self._titulo("Como o softphone roda nesta máquina?",
                     "O gravador observa o microfone e o som do softphone para saber quando a ligação começa e termina.")
        caixa = ctk.CTkFrame(self.corpo, fg_color="transparent")
        caixa.pack(fill="x")
        for chave in self.MODOS_EXIBIDOS:
            texto = MODOS[chave]
            if chave == "detectar":
                texto = "Não sei / detectar automaticamente (recomendado)"
            elif chave == "manual":
                texto = "Não gravar sozinho (só botão ou Ctrl+Alt+G)"
            ctk.CTkRadioButton(caixa, text=texto, variable=self.var_modo, value=chave, font=self.f_texto,
                               text_color=tema.TEXTO, fg_color=tema.PRIMARIO, hover_color=tema.PRIMARIO_HOVER,
                               border_color=("#d1d5db", "#52525b"), radiobutton_width=18, radiobutton_height=18,
                               command=self._atualizar_softphone).pack(anchor="w", pady=3)

        ctk.CTkLabel(self.corpo, text="Faz reuniões no mesmo navegador? Use a Pausa durante a reunião ou "
                     "desligue a detecção automática na janela principal.",
                     font=self.f_peq, text_color=AMARELO, anchor="w", justify="left",
                     wraplength=self._largura_texto()).pack(fill="x", pady=(6, 0))
        self.area_teste = tema.cartao(self.corpo, fg_color=tema.FUNDO_SUAVE)
        self.area_teste.pack(fill="x", pady=(12, 0))
        self.lbl_teste = ctk.CTkLabel(self.area_teste, text="", font=self.f_texto, anchor="w",
                                      text_color=tema.TEXTO, justify="left", wraplength=self._largura_texto() - 40)
        self.lbl_teste.pack(fill="x", padx=14, pady=(12, 6))
        linha = ctk.CTkFrame(self.area_teste, fg_color="transparent")
        linha.pack(fill="x", padx=14, pady=(0, 12))
        self.btn_teste = tema.botao_primario(linha, "Fazer ligação de teste", self._iniciar_detector, height=34)
        self.btn_teste.pack(side="left")
        self.btn_exe = tema.botao_secundario(linha, "Escolher o programa...", self._escolher_exe, height=34)
        self.btn_exe.pack(side="left", padx=8)
        self._atualizar_softphone()

    def pg_gravacoes(self):
        self._titulo("Onde guardar as gravações?",
                     "As gravações ficam organizadas por mês, com nomes curtos. "
                     "Exemplo: 2026-11 Novembro \\ 27-11 15h30 - Ticket 12345.mp3")
        self._linha_pasta()
        tema.rotulo(self.corpo, "Qualidade do áudio", 13, True).pack(fill="x")
        tema.segmentado(self.corpo, QUALIDADES, self.var_qualidade,
                        lambda _v: self._atualizar_tamanho()).pack(anchor="w", pady=(6, 2))
        self.lbl_tamanho = ctk.CTkLabel(self.corpo, text="", font=self.f_peq, text_color=CINZA, anchor="w")
        self.lbl_tamanho.pack(fill="x", pady=(0, 12))
        self._atualizar_tamanho()

        tema.chave(self.corpo, "Parar sozinho quando a ligação terminar (desligado: você para)",
                   self.var_parar, font=self.f_texto).pack(anchor="w", pady=4)
        tema.chave(self.corpo, "Remover o vazamento entre as vozes (recomendado)",
                   self.var_limpar, font=self.f_texto).pack(anchor="w", pady=4)
        sw = tema.chave(self.corpo, "Abrir o gravador junto com o Windows", self.var_windows, font=self.f_texto)
        sw.pack(anchor="w", pady=4)
        if not sys.platform.startswith("win"):
            sw.configure(state="disabled")

    def pg_resumo(self):
        self._titulo("Tudo pronto", "Confira o resumo e clique em Concluir.")
        modo = self.var_modo.get()
        apps = apps_para_detectar({**self.cfg, "modo": modo})
        if modo == "manual":
            auto = "Desligada. Use o botão ou Ctrl+Alt+G."
        elif apps:
            auto = f"{MODOS[modo]}  ({', '.join(apps)})"
        else:
            auto = "Qualquer programa que abrir o microfone"
        linhas = (("Microfone (analista)", self.var_mic.get()),
                  ("Saída (cliente)", self.var_saida.get()),
                  ("Gravação automática", auto),
                  ("Pasta", self.var_pasta.get()),
                  ("Qualidade", f"{self.var_qualidade.get()} · {self._mb_hora()} MB por hora"),
                  ("Fim da gravação", "Automático, no fim da ligação" if self.var_parar.get()
                   else "Quando você clicar em Parar"),
                  ("Separar vozes", "Sim" if self.var_limpar.get() else "Não"),
                  ("Abrir com o Windows", "Sim" if self.var_windows.get() else "Não"))
        tabela = tema.cartao(self.corpo)
        tabela.pack(fill="x")
        for i, (k, v) in enumerate(linhas):
            ctk.CTkLabel(tabela, text=k, font=self.f_peq, text_color=CINZA, anchor="w").grid(
                row=i, column=0, sticky="w", padx=(14, 10), pady=4)
            ctk.CTkLabel(tabela, text=v, font=self.f_texto, text_color=tema.TEXTO, anchor="w", wraplength=360,
                         justify="left").grid(row=i, column=1, sticky="w", padx=(0, 14), pady=4)
        if modo == "detectar" and not self.cfg.get("apps_ligacao"):
            ctk.CTkLabel(self.corpo, text="Sem a ligação de teste, qualquer programa que use o microfone "
                         "(Teams, Meet, WhatsApp) também vai disparar a gravação.",
                         text_color=AMARELO, font=self.f_peq, wraplength=540, justify="left",
                         anchor="w").pack(fill="x", pady=(10, 0))

    # ------------------------------------------------------- monitor de nível
    def _reiniciar_monitor(self):
        self._parar_monitor()
        try:
            self.monitor = audio.MonitorNivel(self._nome_do_rotulo(self.var_mic.get()),
                                              self._nome_do_rotulo(self.var_saida.get()))
            self.lbl_monitor.configure(text="Fale no microfone e toque um som (um vídeo, por exemplo).",
                                       text_color=CINZA)
        except Exception as e:
            self.monitor = None
            self.lbl_monitor.configure(text=f"Não foi possível abrir este dispositivo: {e}",
                                       text_color=VERMELHO)
            return
        self._atualizar_barras()

    def _atualizar_barras(self):
        if not self.monitor or not self.winfo_exists():
            return
        for chave in ("mic", "saida"):
            barra = getattr(self, f"barra_{chave}", None)
            if barra is not None and barra.winfo_exists():
                barra.set(min(1.0, self.monitor.nivel[chave] * 2.5))
        self.after(100, self._atualizar_barras)

    def _parar_monitor(self):
        if self.monitor:
            self.monitor.parar()
            self.monitor = None

    # ------------------------------------------------------ detecção do softphone
    def _atualizar_softphone(self):
        self._parar_detector()
        modo = self.var_modo.get()
        self.btn_exe.pack_forget()
        self.btn_teste.configure(state="normal", text="Fazer ligação de teste")
        if modo == "manual":
            self.lbl_teste.configure(text="Você vai iniciar e parar pelo botão, pelo ícone perto do relógio "
                                     "ou pelo atalho Ctrl+Alt+G.", text_color=CINZA)
            self.btn_teste.configure(state="disabled")
            return
        apps = self.cfg.get("apps_ligacao") or []
        if modo == "app":
            self.btn_exe.pack(side="left", padx=8)
            if apps:
                self.lbl_teste.configure(text=f"Programa escolhido: {', '.join(apps)}. Faça uma ligação de "
                                         "teste para confirmar.", text_color=CINZA)
            else:
                self.lbl_teste.configure(text="Faça uma ligação de teste para o gravador descobrir o programa, "
                                         "ou escolha o arquivo do programa.", text_color=CINZA)
        elif modo == "detectar":
            self.lbl_teste.configure(text="Clique em Fazer ligação de teste. Depois atenda ou faça uma "
                                     "ligação curta no softphone e desligue.", text_color=CINZA)
        else:
            self.lbl_teste.configure(text="Recomendado: faça uma ligação de teste para confirmar que o "
                                     "início e o fim automáticos funcionam.", text_color=CINZA)

    def _sinais(self):
        return sistema.outros_apps_no_microfone(), sessoes.som_dos_programas()

    def _iniciar_detector(self):
        self._parar_detector()
        try:
            apps, som = self._sinais()
            self.detector = deteccao.DetectorLigacao(apps, som)
        except Exception as e:
            self.lbl_teste.configure(text=f"Não foi possível observar o microfone: {e}", text_color=VERMELHO)
            return
        aviso = ""
        if self.detector.tocando_antes:
            aviso = ("\nPare músicas e vídeos durante o teste: " +
                     ", ".join(sorted(self.detector.tocando_antes)) + " já está tocando som.")
        self.lbl_teste.configure(text="Aguardando... Faça ou atenda uma ligação no softphone agora e fale "
                                 "alguma coisa." + aviso, text_color=AMARELO)
        self.btn_teste.configure(text="Cancelar teste", command=self._cancelar_detector)
        import time
        self.detector_limite = time.time() + 180
        self.after(500, self._verificar_detector)

    def _cancelar_detector(self):
        self._parar_detector()
        self._atualizar_softphone()

    def _parar_detector(self):
        self.detector = None
        if getattr(self, "btn_teste", None) is not None and self.btn_teste.winfo_exists():
            self.btn_teste.configure(command=self._iniciar_detector)

    def _verificar_detector(self):
        import time
        d = self.detector
        if d is None or not self.winfo_exists():
            return
        try:
            apps, som = self._sinais()
            fase = d.verificar(apps, som, time.time())
        except Exception as e:
            self.lbl_teste.configure(text=f"Erro ao observar o microfone: {e}", text_color=VERMELHO)
            self._parar_detector()
            return
        nome = deteccao.nome_programa(d.app) if d.app else ""
        if fase == "aguardando_fim":
            como = "pelo som da ligação" if d.pelo_som else "pelo microfone"
            self.lbl_teste.configure(text=f"Ligação detectada {como}: {nome}.\nAgora encerre a ligação "
                                     "e aguarde alguns segundos.", text_color=AMARELO)
        elif fase == "concluido":
            modo, lista = deteccao.modo_para_programa(d.app)
            self.var_modo.set(modo)
            self.cfg["apps_ligacao"] = lista
            self.cfg["modo"] = modo
            self.cfg["segura_microfone"] = d.segura_microfone
            self._parar_detector()
            self._atualizar_softphone()
            if d.pelo_som:
                extra = ("O gravador vai começar quando o softphone tocar som no fone (toque ou voz do cliente) "
                         "e parar quando ele deixar de tocar.")
            else:
                extra = "O gravador vai começar e parar junto com o microfone do softphone."
            self.lbl_teste.configure(text=f"✔  Funcionou. O softphone roda em: {nome} ({MODOS[modo]}).\n{extra}",
                                     text_color=VERDE)
            self.btn_teste.configure(text="Testar de novo")
            return
        if time.time() > self.detector_limite:
            if fase == "aguardando_fim":
                texto = (f"O {nome} continuou tocando som por 3 minutos. Encerre a ligação e teste de novo.")
            elif som is None:
                texto = ("O Windows não informou o som dos programas nesta máquina e o softphone não apareceu "
                         "usando o microfone. A gravação automática não vai funcionar aqui. Escolha 'Não "
                         "gravar sozinho' e use Ctrl+Alt+G.")
            else:
                texto = ("Não percebi a ligação em 3 minutos. Confira se ela foi feita nesta máquina e se "
                         "o som tocou no computador, e tente de novo.")
            self._parar_detector()
            self.lbl_teste.configure(text=texto, text_color=VERMELHO)
            self.btn_teste.configure(text="Tentar de novo")
            return
        self.after(500, self._verificar_detector)

    def _escolher_exe(self):
        caminho = filedialog.askopenfilename(parent=self, title="Programa do softphone",
                                             filetypes=[("Programas", "*.exe"), ("Todos", "*.*")])
        if caminho:
            self.cfg["apps_ligacao"] = [deteccao.nome_programa(caminho)]
            self.cfg["segura_microfone"] = None
            self._atualizar_softphone()

    def _validar_softphone(self):
        modo = self.var_modo.get()
        if modo == "app" and not self.cfg.get("apps_ligacao"):
            lbl = getattr(self, "lbl_teste", None)
            if lbl is not None and lbl.winfo_exists():
                lbl.configure(text="Faça a ligação de teste ou escolha o programa do softphone.",
                              text_color=VERMELHO)
            return False
        if modo != self.cfg.get("modo"):
            self.cfg["segura_microfone"] = None  # outro programa: descobrir de novo
        if modo in ("chrome", "edge"):
            self.cfg["apps_ligacao"] = []
        self.cfg["modo"] = modo
        return True

    # ----------------------------------------------------------------- pasta
    def _linha_pasta(self):
        linha = tema.cartao(self.corpo)
        linha.pack(fill="x", pady=(0, 12))
        ctk.CTkLabel(linha, textvariable=self.var_pasta, font=self.f_texto, text_color=tema.TEXTO, anchor="w",
                     wraplength=self._largura_texto() - 170, justify="left").pack(
            side="left", fill="x", expand=True, padx=14, pady=12)
        tema.botao_secundario(linha, "Escolher pasta", self._escolher_pasta, width=130,
                              height=34).pack(side="right", padx=12)

    def _escolher_pasta(self):
        inicial = self.var_pasta.get()
        if not os.path.isdir(inicial):
            inicial = os.path.expanduser("~")
        caminho = filedialog.askdirectory(parent=self, title="Pasta das gravações", initialdir=inicial)
        if caminho:
            self.var_pasta.set(os.path.normpath(caminho))

    def _mb_hora(self):
        return round(QUALIDADES[self.var_qualidade.get()] * 2 * 3600 / 8 / 1000)

    def _atualizar_tamanho(self):
        self.lbl_tamanho.configure(text=f"Cerca de {self._mb_hora()} MB por hora de ligação.")
