"""Assistente de configuração (dispositivos, softphone, pasta e qualidade) e a base comum com os Ajustes."""
import os
import sys
import time
import tkinter as tk
from tkinter import filedialog, ttk

from . import audio, deteccao, sinais, sistema, ui
from .config import MODOS, QUALIDADES, apps_para_detectar
from .ui import px

PADRAO = "Padrão do Windows"


class Base:
    """Dados e telas comuns ao assistente e aos Ajustes. As telas são montadas dentro de um quadro `pai`."""

    MODOS_EXIBIDOS = ("detectar", "chrome", "edge", "firefox", "app", "manual")
    win = None

    def _preparar(self, cfg):
        self.cfg = dict(cfg)
        self.monitor = None
        self.detector = None
        self.detector_limite = 0
        self.lbl_monitor = self.lbl_teste = self.btn_teste = self.btn_exe = self.lbl_tamanho = None
        self.barras = {}
        try:
            self.mics, self.saidas, self.mic_padrao, self.saida_padrao = audio.listar_microfones_e_saidas()
        except Exception as e:
            sistema.log.exception("Falha ao listar dispositivos")
            self.mics, self.saidas, self.mic_padrao, self.saida_padrao = [], [], "", ""
            self.erro_dispositivos = str(e)
        else:
            self.erro_dispositivos = ""
        self.var_mic = tk.StringVar(value=self._rotulo(self.cfg["microfone"], self.mic_padrao))
        self.var_saida = tk.StringVar(value=self._rotulo(self.cfg["saida"], self.saida_padrao))
        self.var_modo = tk.StringVar(value=self.cfg["modo"])
        self.var_pasta = tk.StringVar(value=self.cfg["pasta"])
        kbps_para_nome = {v: k for k, v in QUALIDADES.items()}
        self.var_qualidade = tk.StringVar(value=kbps_para_nome.get(self.cfg["mp3_kbps"], "Normal"))
        self.var_limpar = tk.BooleanVar(value=self.cfg["limpar_vazamento"])
        self.var_parar = tk.BooleanVar(value=self.cfg.get("parar_sozinho", False))
        self.var_windows = tk.BooleanVar(value=sistema.inicia_com_windows() or not self.cfg["assistente_concluido"])

    # ------------------------------------------------------------------ util
    def _rotulo(self, nome, padrao):
        if not nome:
            return f"{PADRAO} ({padrao})" if padrao else PADRAO
        return nome

    def _nome_do_rotulo(self, rotulo):
        return "" if rotulo.startswith(PADRAO) else rotulo

    @staticmethod
    def _msg(lbl, texto, tipo="suave"):
        if lbl is not None and lbl.winfo_exists():
            lbl.configure(text=texto, style=f"{tipo.capitalize()}Cor.TLabel")

    # ----------------------------------------------------------------- áudio
    def montar_audio(self, pai):
        if self.erro_dispositivos or not (self.mics and self.saidas):
            ttk.Label(pai, text="Não consegui listar os dispositivos de áudio. O gravador vai usar os padrões "
                      "do Windows." + (f" ({self.erro_dispositivos})" if self.erro_dispositivos else ""),
                      style="AlertaCor.TLabel", wraplength=px(480), justify="left").pack(fill="x", pady=(0, px(8)))
        op_mic = [self._rotulo("", self.mic_padrao)] + self.mics
        op_saida = [self._rotulo("", self.saida_padrao)] + self.saidas
        for titulo, var, opcoes, chave in (("Microfone (sua voz, canal esquerdo)", self.var_mic, op_mic, "mic"),
                                           ("Saída de áudio (cliente, canal direito)", self.var_saida, op_saida,
                                            "saida")):
            g = ui.grupo(pai, titulo, espaco=10)
            ui.combo(g, var, opcoes, 52, self._reiniciar_monitor).pack(fill="x")
            barra = ttk.Progressbar(g, style="Nivel.Horizontal.TProgressbar", maximum=100)
            barra.pack(fill="x", pady=(px(8), 0))
            self.barras[chave] = barra
        self.lbl_monitor = ttk.Label(pai, text="", style="Pequeno.TLabel", wraplength=px(480), justify="left")
        self.lbl_monitor.pack(fill="x")
        ui.dica(pai, "Use headset. Com caixa de som, o microfone capta a voz do cliente.").pack(fill="x")

    def _reiniciar_monitor(self):
        self._parar_monitor()
        try:
            self.monitor = audio.MonitorNivel(self._nome_do_rotulo(self.var_mic.get()),
                                              self._nome_do_rotulo(self.var_saida.get()))
            self._msg(self.lbl_monitor, "Fale no microfone e toque um som para conferir as barras.")
        except Exception as e:
            self.monitor = None
            self._msg(self.lbl_monitor, f"Não foi possível abrir este dispositivo: {e}", "perigo")
            return
        self._atualizar_barras()

    def _atualizar_barras(self):
        if not self.monitor or not self.win.winfo_exists():
            return
        for chave, barra in self.barras.items():
            if barra.winfo_exists():
                barra["value"] = min(100, self.monitor.nivel[chave] * 250)
        self.win.after(100, self._atualizar_barras)

    def _parar_monitor(self):
        if self.monitor:
            self.monitor.parar()
            self.monitor = None

    # ------------------------------------------------------------------ softphone
    def montar_softphone(self, pai):
        for chave in self.MODOS_EXIBIDOS:
            texto = MODOS[chave]
            if chave == "detectar":
                texto = "Não sei, detectar automaticamente (recomendado)"
            elif chave == "manual":
                texto = "Não gravar sozinho (só botão ou atalho)"
            ttk.Radiobutton(pai, text=texto, variable=self.var_modo, value=chave,
                            command=self._atualizar_softphone).pack(anchor="w")
        ui.dica(pai, "Faz reuniões no mesmo navegador? Use Pausar durante a reunião ou desligue a detecção "
                "automática na janela principal.").pack(fill="x", pady=(px(6), 0))
        ttk.Frame(pai, height=px(10)).pack()
        g = ui.grupo(pai, "Ligação de teste", espaco=0)
        self.lbl_teste = ttk.Label(g, text="", wraplength=px(470), justify="left")
        self.lbl_teste.pack(fill="x")
        linha = ttk.Frame(g)
        linha.pack(fill="x", pady=(px(8), 0))
        self.btn_teste = ttk.Button(linha, text="Fazer ligação de teste", style="Primario.TButton",
                                    command=self._iniciar_detector)
        self.btn_teste.pack(side="left")
        self.btn_exe = ttk.Button(linha, text="Escolher o programa...", command=self._escolher_exe)
        self._atualizar_softphone()

    def _atualizar_softphone(self):
        if self.lbl_teste is None or not self.lbl_teste.winfo_exists():
            return
        self._parar_detector()
        modo = self.var_modo.get()
        self.btn_exe.pack_forget()
        self.btn_teste.configure(text="Fazer ligação de teste")
        self.btn_teste.state(["!disabled"])
        if modo == "manual":
            self._msg(self.lbl_teste, "Você vai iniciar e parar pelo botão, pelo ícone perto do relógio ou "
                                      "pelo atalho.")
            self.btn_teste.state(["disabled"])
            return
        apps = self.cfg.get("apps_ligacao") or []
        if modo == "app":
            self.btn_exe.pack(side="left", padx=px(6))
            self._msg(self.lbl_teste, f"Programa escolhido: {', '.join(apps)}. Faça uma ligação de teste para "
                      "confirmar." if apps else "Faça uma ligação de teste para o gravador descobrir o programa, "
                      "ou escolha o arquivo do programa.")
        if getattr(self, "gravando", False):
            self.btn_teste.state(["disabled"])
            self._msg(self.lbl_teste, "A ligação de teste fica disponível quando a gravação terminar.")
        elif modo == "detectar":
            self._msg(self.lbl_teste, "Clique em Fazer ligação de teste. Depois atenda ou faça uma ligação curta "
                                      "no softphone e desligue.")
        else:
            self._msg(self.lbl_teste, "Recomendado: faça uma ligação de teste para confirmar que o início e o "
                                      "fim automáticos funcionam.")

    def _iniciar_detector(self):
        self._parar_detector()
        try:
            _t, apps, som = sinais.leitor().agora()
            self.detector = deteccao.DetectorLigacao(apps, som)
        except Exception as e:
            self._msg(self.lbl_teste, f"Não foi possível observar o microfone: {e}", "perigo")
            return
        aviso = ""
        if self.detector.tocando_antes:
            aviso = (" Pare músicas e vídeos durante o teste: " + ", ".join(sorted(self.detector.tocando_antes)) +
                     " já está tocando som.")
        self._msg(self.lbl_teste, "Aguardando. Faça ou atenda uma ligação no softphone agora e fale alguma coisa." +
                  aviso, "alerta")
        self.btn_teste.configure(text="Cancelar teste", command=self._cancelar_detector)
        self.detector_limite = time.time() + 180
        self.win.after(500, self._verificar_detector)

    def _cancelar_detector(self):
        self._parar_detector()
        self._atualizar_softphone()

    def _parar_detector(self):
        self.detector = None
        if self.btn_teste is not None and self.btn_teste.winfo_exists():
            self.btn_teste.configure(command=self._iniciar_detector)

    def _verificar_detector(self):
        d = self.detector
        if d is None or not self.win.winfo_exists():
            return
        try:
            _t, apps, som = sinais.leitor().ultimo()
            fase = d.verificar(apps, som, time.time())
        except Exception as e:
            self._msg(self.lbl_teste, f"Erro ao observar o microfone: {e}", "perigo")
            self._parar_detector()
            return
        nome = deteccao.nome_programa(d.app) if d.app else ""
        if fase == "aguardando_fim":
            como = "pelo som da ligação" if d.pelo_som else "pelo microfone"
            self._msg(self.lbl_teste, f"Ligação detectada {como}: {nome}. Agora encerre a ligação e aguarde "
                                      "alguns segundos.", "alerta")
        elif fase == "concluido":
            modo, lista = deteccao.modo_para_programa(d.app)
            self.var_modo.set(modo)
            self.cfg["apps_ligacao"] = lista
            self.cfg["modo"] = modo
            self.cfg["segura_microfone"] = d.segura_microfone
            self._parar_detector()
            self._atualizar_softphone()
            extra = ("O gravador vai começar quando o softphone tocar som no fone e parar quando ele deixar de tocar."
                     if d.pelo_som else "O gravador vai começar e parar junto com o microfone do softphone.")
            self._msg(self.lbl_teste, f"Funcionou. O softphone roda em: {nome} ({MODOS[modo]}). {extra}", "ok")
            self.btn_teste.configure(text="Testar de novo")
            return
        if time.time() > self.detector_limite:
            if fase == "aguardando_fim":
                texto = f"O {nome} continuou tocando som por 3 minutos. Encerre a ligação e teste de novo."
            elif som is None:
                texto = ("O Windows não informou o som dos programas e o softphone não apareceu usando o microfone. "
                         "A gravação automática não vai funcionar aqui. Escolha 'Não gravar sozinho'.")
            else:
                texto = ("Não percebi a ligação em 3 minutos. Confira se ela foi feita nesta máquina e se o som "
                         "tocou no computador, e tente de novo.")
            self._parar_detector()
            self._msg(self.lbl_teste, texto, "perigo")
            self.btn_teste.configure(text="Tentar de novo")
            return
        self.win.after(500, self._verificar_detector)

    def _escolher_exe(self):
        caminho = filedialog.askopenfilename(parent=self.win, title="Programa do softphone",
                                             filetypes=[("Programas", "*.exe"), ("Todos", "*.*")])
        if caminho:
            self.cfg["apps_ligacao"] = [deteccao.nome_programa(caminho)]
            self.cfg["segura_microfone"] = None
            self._atualizar_softphone()

    def _validar_softphone(self):
        modo = self.var_modo.get()
        if modo == "app" and not self.cfg.get("apps_ligacao"):
            self._msg(self.lbl_teste, "Faça a ligação de teste ou escolha o programa do softphone.", "perigo")
            return False
        if modo != self.cfg.get("modo"):
            self.cfg["segura_microfone"] = None  # outro programa: descobrir de novo
        if modo in ("chrome", "edge"):
            self.cfg["apps_ligacao"] = []
        self.cfg["modo"] = modo
        return True

    # ------------------------------------------------------------ arquivos
    def montar_pasta(self, pai):
        g = ui.grupo(pai, "Pasta das gravações", espaco=10)
        g.columnconfigure(0, weight=1)
        ttk.Label(g, textvariable=self.var_pasta, wraplength=px(360), justify="left").grid(row=0, column=0,
                                                                                         sticky="w")
        ttk.Button(g, text="Escolher...", command=self._escolher_pasta).grid(row=0, column=1, padx=(px(8), 0))
        g = ui.grupo(pai, "Qualidade do áudio", espaco=10)
        ui.segmentos(g, self.var_qualidade, QUALIDADES, self._atualizar_tamanho).pack(anchor="w")
        self.lbl_tamanho = ttk.Label(g, text="", style="Pequeno.TLabel")
        self.lbl_tamanho.pack(anchor="w", pady=(px(6), 0))
        self._atualizar_tamanho()

    def _escolher_pasta(self):
        inicial = self.var_pasta.get()
        if not os.path.isdir(inicial):
            inicial = os.path.expanduser("~")
        caminho = filedialog.askdirectory(parent=self.win, title="Pasta das gravações", initialdir=inicial)
        if caminho:
            self.var_pasta.set(os.path.normpath(caminho))

    def _mb_hora(self):
        return round(QUALIDADES[self.var_qualidade.get()] * 2 * 3600 / 8 / 1000)

    def _atualizar_tamanho(self):
        if self.lbl_tamanho is not None and self.lbl_tamanho.winfo_exists():
            self.lbl_tamanho.configure(text=f"Cerca de {self._mb_hora()} MB por hora de ligação. "
                                            "Esquerda: você. Direita: cliente.")


class Assistente(Base):
    """Janela em passos. Ao concluir chama ao_concluir(novo_cfg, iniciar_com_windows)."""

    PASSOS = ("Boas-vindas", "Headset", "Softphone", "Gravações", "Resumo")

    def __init__(self, master, cfg, ao_concluir, ao_fechar=None):
        self.ao_concluir = ao_concluir
        self.ao_fechar = ao_fechar
        self.passo = 0
        self._preparar(cfg)
        self.win = w = ui.janela(master, "Configurar o Gravador Estéreo", 560, 520)
        w.protocol("WM_DELETE_WINDOW", self.cancelar)

        topo = ttk.Frame(w, padding=(px(18), px(14), px(18), 0))
        topo.pack(fill="x")
        self.lbl_passo = ttk.Label(topo, text="", style="Pequeno.TLabel")
        self.lbl_passo.pack(anchor="w")
        self.lbl_titulo = ttk.Label(topo, text="", style="Titulo.TLabel")
        self.lbl_titulo.pack(anchor="w")
        self.barra = ttk.Progressbar(topo, style="Passos.Horizontal.TProgressbar", maximum=len(self.PASSOS) - 1)
        self.barra.pack(fill="x", pady=(px(8), 0))

        rodape = ttk.Frame(w, padding=(px(18), px(10)))
        rodape.pack(fill="x", side="bottom")
        self.btn_voltar = ttk.Button(rodape, text="Voltar", command=self.voltar)
        self.btn_voltar.pack(side="left")
        self.btn_avancar = ttk.Button(rodape, text="Avançar", style="Primario.TButton", command=self.avancar)
        self.btn_avancar.pack(side="right")
        ttk.Separator(w).pack(fill="x", side="bottom")

        self.corpo = ttk.Frame(w, padding=(px(18), px(12)))
        self.corpo.pack(fill="both", expand=True)
        self.mostrar()

    # ------------------------------------------------------------- navegação
    def mostrar(self):
        self._parar_monitor()
        self._parar_detector()
        for filho in self.corpo.winfo_children():
            filho.destroy()
        self.barras = {}
        total = len(self.PASSOS) - 1
        self.lbl_passo.configure(text=f"Passo {self.passo + 1} de {len(self.PASSOS)}")
        self.barra["value"] = self.passo
        self.btn_voltar.state(["!disabled"] if self.passo > 0 else ["disabled"])
        self.btn_avancar.configure(text="Concluir" if self.passo == total else "Avançar")
        titulos = ("Vamos configurar o gravador", "Qual headset você usa no softphone?",
                   "Como o softphone roda nesta máquina?", "Onde guardar as gravações?", "Tudo pronto")
        self.lbl_titulo.configure(text=titulos[self.passo])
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
        self.win.destroy()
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
        self.win.destroy()
        self.ao_concluir(self.cfg, self.var_windows.get())

    # --------------------------------------------------------------- páginas
    def pg_inicio(self):
        c = self.corpo
        ttk.Label(c, text="São 3 passos rápidos: o headset, como o softphone roda nesta máquina e onde guardar as "
                  "gravações.", wraplength=px(500), justify="left").pack(fill="x")
        for item in ("Deixe o headset conectado.",
                     "Tenha o softphone aberto. Vamos precisar de uma ligação de teste curta.",
                     "Cada ligação vira um único MP3: esquerda, analista; direita, cliente."):
            ttk.Label(c, text="•  " + item, wraplength=px(500), justify="left").pack(fill="x", pady=(px(6), 0))
        ui.dica(c, "Você pode refazer esta configuração quando quiser em Ajustes.").pack(fill="x", pady=(px(14), 0))

    def pg_audio(self):
        ui.dica(self.corpo, "Escolha o microfone (sua voz) e a saída (onde você ouve o cliente).").pack(
            fill="x", pady=(0, px(8)))
        self.montar_audio(self.corpo)
        self._reiniciar_monitor()

    def pg_softphone(self):
        ui.dica(self.corpo, "O gravador observa o som e o microfone do softphone para saber quando a ligação começa "
                "e termina.").pack(fill="x", pady=(0, px(8)))
        self.montar_softphone(self.corpo)

    def pg_gravacoes(self):
        self.montar_pasta(self.corpo)
        for texto, var in (("Parar sozinho quando a ligação terminar (desligado: você para)", self.var_parar),
                           ("Remover o vazamento entre as vozes (recomendado)", self.var_limpar),
                           ("Abrir o gravador junto com o Windows", self.var_windows)):
            cb = ttk.Checkbutton(self.corpo, text=texto, variable=var)
            cb.pack(anchor="w")
            if var is self.var_windows and not sys.platform.startswith("win"):
                cb.state(["disabled"])

    def pg_resumo(self):
        modo = self.var_modo.get()
        apps = apps_para_detectar({**self.cfg, "modo": modo})
        if modo == "manual":
            auto = "Desligada. Use o botão ou o atalho."
        elif apps:
            auto = f"{MODOS[modo]} ({', '.join(apps)})"
        else:
            auto = "Qualquer programa que tocar som ou abrir o microfone"
        linhas = (("Microfone (analista)", self.var_mic.get()),
                  ("Saída (cliente)", self.var_saida.get()),
                  ("Gravação automática", auto),
                  ("Pasta", self.var_pasta.get()),
                  ("Qualidade", f"{self.var_qualidade.get()}, {self._mb_hora()} MB por hora"),
                  ("Fim da gravação", "Automático, no fim da ligação" if self.var_parar.get()
                   else "Quando você clicar em Parar"),
                  ("Separar vozes", "Sim" if self.var_limpar.get() else "Não"),
                  ("Abrir com o Windows", "Sim" if self.var_windows.get() else "Não"))
        tabela = ttk.Frame(self.corpo)
        tabela.pack(fill="x")
        tabela.columnconfigure(1, weight=1)
        for i, (k, v) in enumerate(linhas):
            ttk.Label(tabela, text=k, style="Suave.TLabel").grid(row=i, column=0, sticky="nw", padx=(0, px(12)),
                                                                pady=px(3))
            ttk.Label(tabela, text=v, wraplength=px(330), justify="left").grid(row=i, column=1, sticky="w",
                                                                             pady=px(3))
        if modo == "detectar" and not self.cfg.get("apps_ligacao"):
            ttk.Label(self.corpo, text="Sem a ligação de teste, qualquer programa que tocar som (Teams, Meet, "
                      "vídeos) também pode disparar a gravação.", style="AlertaCor.TLabel", wraplength=px(500),
                      justify="left").pack(fill="x", pady=(px(10), 0))
