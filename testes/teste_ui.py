"""Abre todas as telas com áudio simulado, mede tempos e tira capturas (Linux + Xvfb ou Windows).

Uso: python teste_ui.py <pasta do código> <pasta das capturas> [claro|escuro]
"""
import os
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, sys.argv[1])
SAIDA = sys.argv[2]
TEMA = sys.argv[3] if len(sys.argv) > 3 else "claro"
os.makedirs(SAIDA, exist_ok=True)
os.environ["APPDATA"] = tempfile.mkdtemp()

t0 = time.perf_counter()
from g55 import app as A, audio, config, sessoes  # noqa: E402

print(f"importar módulos: {(time.perf_counter() - t0) * 1000:.0f} ms")

audio.listar_microfones_e_saidas = lambda: (["Headset USB (Microfone)"],
                                            ["Headset USB (Fone)", "Alto-falantes (Realtek(R) Audio)"],
                                            "Headset USB (Microfone)", "Headset USB (Fone)")
SAIDAS = []  # som por saída simulado (o softphone tocando em outra saída)


class MonitorFalso:
    def __init__(self, *a):
        self.nivel = {"mic": .22, "saida": .12}

    def parar(self):
        pass


class GravadorFalso:
    def __init__(self, cfg):
        self.dispositivos = {}
        self.picos = (0.4, 0.0)
        self.pre_seg = 0
        self.trocas = []
        self.t = 0

    def iniciar(self, pasta, pre=None):
        self.dispositivos = {"microfone": "Headset USB (Microfone)", "saida": "Headset USB (Fone)"}

    def sem_dados(self, s):
        return []

    def pico_recente(self, s=20):
        return self.picos

    def trocar(self, microfone=None, saida=None):
        if saida:
            self.dispositivos["saida"] = saida
        if microfone:
            self.dispositivos["microfone"] = microfone
        return saida or microfone

    def reabrir(self):
        return "padrão"

    def niveis(self):
        self.t += 1
        return (0.35 + 0.25 * ((self.t // 3) % 2), 0.0)

    def parar(self):
        pass

    def ultima_voz_analista(self):
        return time.time()

    def ultimo_som_saida(self):
        return time.time()


audio.MonitorNivel = MonitorFalso
audio.Gravador = GravadorFalso
sessoes.som_dos_programas = lambda: {"chrome.exe": {"ativo": True, "pico": 0.0}}
A.criar_bandeja = lambda eventos: None
A.App.verificar_ao_abrir = lambda self: None

cfg = config.carregar()
cfg.update(assistente_concluido=True, modo="chrome", tema=TEMA)
cfg["pasta"] = tempfile.mkdtemp()
os.makedirs(config.PASTA_DADOS, exist_ok=True)
config.salvar(cfg)

# gravações fictícias: 3 de hoje e 4 antigas (passaram de 90 dias)
import datetime  # noqa: E402
from g55 import registro  # noqa: E402
MESES = ["", "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto", "Setembro", "Outubro",
         "Novembro", "Dezembro"]
hoje = datetime.datetime.now().replace(second=0, microsecond=0)
fichas = [(hoje.replace(hour=9, minute=12), "12345", "04:31"), (hoje.replace(hour=10, minute=47), "", "02:05"),
          (hoje.replace(hour=11, minute=30), "12340", "11:48")]
fichas += [(hoje - datetime.timedelta(days=d), str(12000 + d), "03:10") for d in (95, 120, 121, 150)]
for ini, tk_, dur in fichas:
    pasta = os.path.join(cfg["pasta"], f"{ini:%Y-%m} {MESES[ini.month]}")
    os.makedirs(pasta, exist_ok=True)
    nome = f"{ini:%d-%m %Hh%M} - " + (f"Ticket {tk_}" if tk_ else "sem ticket") + ".mp3"
    with open(os.path.join(pasta, nome), "wb") as f:
        f.write(os.urandom(900_000))
    registro.acrescentar(cfg, {"Ticket": tk_, "Data": f"{ini:%d/%m/%Y}", "Início": f"{ini:%H:%M:%S}",
                               "Fim": f"{ini:%H:%M:%S}", "Duração": dur, "Usuário": os.environ.get("USERNAME", ""),
                               "Início da gravação": "automático", "Arquivo": os.path.join(os.path.basename(pasta), nome),
                               "Observações": "", "SHA-256": "x"})

t = time.perf_counter()
app = A.App()
app.root.update()
print(f"abrir janela principal: {(time.perf_counter() - t) * 1000:.0f} ms")
app.root.geometry("+10+10")
n = [0]


def foto(nome, janela=None):
    app.root.update()
    time.sleep(0.25)
    app.root.update()
    w = janela or app.root
    x, y = w.winfo_rootx(), w.winfo_rooty()
    arq = os.path.join(SAIDA, f"{n[0]:02d}_{nome}.png")
    n[0] += 1
    if os.name == "nt":
        from PIL import ImageGrab
        ImageGrab.grab((x, y, x + w.winfo_width(), y + w.winfo_height())).save(arq)
        return
    subprocess.run(["import", "-window", "root", "-crop", f"{w.winfo_width()}x{w.winfo_height()}+{x}+{y}", arq],
                   check=True)


def medir(nome, funcao):
    t = time.perf_counter()
    funcao()
    app.root.update()
    ms = (time.perf_counter() - t) * 1000
    print(f"{nome}: {ms:.0f} ms")
    return ms


def roteiro():
    foto("principal_pronto")
    medir("iniciar gravação", lambda: app.iniciar("automático"))
    foto("principal_gravando")
    # indicações da 6.0: lembrete, sugestão de ticket copiado, alerta de canal mudo, medidores
    app.inicio_ts = time.time() - 75
    app.clip_ticket = ("12341", time.time() - 30)
    app.gravador.ultima_voz_analista = lambda: time.time()
    app.gravador.ultimo_som_saida = lambda: time.time() - 40
    tamanhos = {"pronto": (app.root.winfo_width(), app.root.winfo_height())}
    medir("verificar gravação (1 s)", lambda: app._verificar_gravando(time.time()))
    app._verificar_gravando(time.time() + 3.1)  # a situação precisa durar 3 s para aparecer
    for _ in range(6):
        app.root.update()
        time.sleep(0.1)
    foto("principal_gravando_avisos")
    # 6.1: o softphone tocando em outra saída -> "Gravar de ..."
    from g55 import sinais as S
    S.leitor().saidas = lambda *a: [{"nome": "Headset USB (Fone)", "pico": 0.0, "programa": 0.0},
                                    {"nome": "Alto-falantes (Realtek(R) Audio)", "pico": 0.3, "programa": 0.2}]
    app._verificar_gravando(time.time())
    app.root.update()
    print("antes de 3 s:", (app.diag_mostrado or ("",))[0])
    app._verificar_gravando(time.time() + 3.1)
    app.root.update()
    foto("principal_outra_saida")
    # 6.4: Ajustes > Diagnóstico com o erro e a sugestão
    app.gravador.niveis = lambda: (0.4, 0.002)
    app.abrir_configuracoes("diagnostico")
    cd = app.janela_ajustes
    cd.win.geometry("+380+10")
    app.root.update()
    foto("ajustes_diagnostico_erro", cd.win)
    cd.cancelar()
    tamanhos["erro"] = (app.root.winfo_width(), app.root.winfo_height())
    app._trocar_dispositivo("saida", app.alerta_sugestao)
    app.root.update()
    foto("principal_saida_trocada")
    print("trocou para:", app.gravador.dispositivos["saida"])
    # 6.1: som do cliente baixo
    S.leitor().saidas = lambda *a: []
    app.alerta_pausa_ate = 0
    app.gravador.ultimo_som_saida = lambda: time.time() - 2
    app.gravador.picos = (0.4, 0.02)
    app._verificar_gravando(time.time())
    app._verificar_gravando(time.time() + 3.1)
    app.root.update()
    foto("principal_cliente_baixo")
    tamanhos["instavel"] = (app.root.winfo_width(), app.root.winfo_height())
    app.gravador.picos = (0.4, 0.3)
    app._verificar_gravando(time.time())
    app._verificar_gravando(time.time() + 3.1)
    app.root.update()
    foto("principal_normal")
    tamanhos["normal"] = (app.root.winfo_width(), app.root.winfo_height())
    print("tamanho da janela:", tamanhos)
    # 6.1: Ajustes abertos durante a gravação
    medir("abrir ajustes gravando", lambda: app.abrir_configuracoes("audio"))
    cg = app.janela_ajustes
    cg.win.geometry("+380+10")
    foto("ajustes_gravando_audio", cg.win)
    cg.ir_para("programa")
    foto("ajustes_gravando_programa", cg.win)
    cg.ir_para("softphone")
    foto("ajustes_gravando_softphone", cg.win)
    cg.salvar()
    print("monitor pendente após salvar gravando:", app.monitor_pendente)
    app._usar_sugestao()
    app._lembrete(False)
    app.descartar_gravacao()
    # juntar com a anterior
    app.ultima_info = {"inicio": datetime.datetime.now() - datetime.timedelta(minutes=4),
                       "fim": datetime.datetime.now() - datetime.timedelta(seconds=20), "ticket": "12345", "ok": True}
    app.iniciar("automático")
    foto("principal_juntar")
    app._alternar_juntar()
    foto("principal_juntar_marcado")
    app.descartar_gravacao()
    app.ultima_info = None
    app.pausar("Reunião", 0, automatica=True, titulo="Reunião semanal - Google Meet")
    foto("principal_pausa_reuniao")
    app.retomar()
    app.pausar("Reunião", 60)
    foto("principal_pausa")
    app.retomar()
    medir("abrir painel de pausa", app.clique_pausa)
    p = app.janela_pausa.win
    p.geometry("+380+10")
    foto("painel_pausa", p)
    p.destroy()
    app.iniciar("manual")
    app.ticket.set("12345")
    app.clip_ticket = ("12341", time.time())
    app.parar()
    w = [j for j in A.ui._janelas if j.winfo_exists() and j.title() == "Ticket da ligação"][-1]
    w.geometry("+380+10")
    foto("ticket_final", w)
    for fim in list(app.finalizadores):
        fim("")
    app.clip_ticket = None
    app.iniciar("manual")
    app.parar()
    w = [j for j in A.ui._janelas if j.winfo_exists() and j.title() == "Ticket da ligação"][-1]
    w.geometry("+380+10")
    foto("ticket_final_vazio", w)
    for fim in list(app.finalizadores):
        fim("")

    medir("abrir gravações do dia", app.abrir_lista)
    L = app.janela_lista
    L.win.geometry("+380+10")
    foto("gravacoes_hoje", L.win)
    # seleção de duas e o diálogo de exclusão
    filhos = L.lista.get_children()
    L.lista.selection_set(filhos[:2])
    L._botoes()
    L.excluir()
    w = [j for j in A.ui._janelas if j.winfo_exists() and j.title() == "Excluir gravações"][-1]
    w.geometry("+380+460")
    foto("gravacoes_excluir", L.win)
    foto("dialogo_excluir", w)
    w.destroy()
    # correção com o arquivo preso no player: o erro aparece no diálogo
    from g55 import registro as R
    original = R.corrigir_ticket
    def preso(*a, **k):
        raise PermissionError(32, "O arquivo já está sendo usado por outro processo")
    R.corrigir_ticket = preso
    L.lista.selection_set(filhos[1])
    L._botoes()
    L.corrigir()
    w = [j for j in A.ui._janelas if j.winfo_exists() and j.title() == "Corrigir ticket"][-1]
    for filho in w.winfo_children()[0].winfo_children():
        if isinstance(filho, A.ttk.Entry):
            filho.delete(0, "end"); filho.insert(0, "123456")
    botoes = [b for f in w.winfo_children()[0].winfo_children() for b in f.winfo_children()
              if isinstance(b, A.ttk.Button) and b.cget("text") == "Salvar"]
    botoes[0].invoke()
    w.geometry("+380+460")
    foto("corrigir_erro", w)
    w.destroy()
    R.corrigir_ticket = original
    # correção de verdade: o arquivo é renomeado e a lista mostra o novo
    L.lista.selection_set(filhos[1])
    L._botoes()
    L.corrigir()
    w = [j for j in A.ui._janelas if j.winfo_exists() and j.title() == "Corrigir ticket"][-1]
    for filho in w.winfo_children()[0].winfo_children():
        if isinstance(filho, A.ttk.Entry):
            filho.delete(0, "end"); filho.insert(0, "123456")
    botoes = [b for f in w.winfo_children()[0].winfo_children() for b in f.winfo_children()
              if isinstance(b, A.ttk.Button) and b.cget("text") == "Salvar"]
    botoes[0].invoke()
    app.root.update()
    foto("gravacoes_corrigida", L.win)
    print("após corrigir:", [L.lista.item(i)["values"][1] for i in L.lista.get_children()],
          sorted(os.listdir(os.path.dirname(L.linhas[L.lista.selection()[0]]["_caminho"])))[:4])
    L.win.destroy()

    import shutil as _sh
    recup = os.path.join(tempfile.mkdtemp(), "x")
    os.makedirs(recup)
    app.perguntar_recuperacao([{"inicio": datetime.datetime.now() - datetime.timedelta(hours=1), "duracao": 312,
                                "pasta": recup}])
    w = [j for j in A.ui._janelas if j.winfo_exists() and j.title() == "Gravação não salva"][-1]
    w.geometry("+380+10")
    foto("dialogo_recuperar", w)
    w.destroy()
    _sh.rmtree(recup, ignore_errors=True)

    app.verificar_lgpd(perguntar=True)
    w = [j for j in A.ui._janelas if j.winfo_exists()][-1]
    w.geometry("+380+10")
    foto("dialogo_lgpd", w)
    w.destroy()

    medir("abrir ajustes (9 abas)", app.abrir_configuracoes)
    c = app.janela_ajustes
    c.win.geometry("+380+10")
    tempos = []
    for chave, _t in A.CentralConfiguracoes.__module__ and __import__("g55.configuracoes", fromlist=["ABAS"]).ABAS:
        tempos.append(round(medir(f"  aba {chave}", lambda k=chave: c.ir_para(k))))
        foto(f"ajustes_{chave}", c.win)
    c.ir_para("lgpd")
    c._excluir()
    foto("ajustes_lgpd_confirmar", c.win)
    c.btn_excluir.configure(text="Excluir agora")
    c.ir_para("disparos")
    c.var_perfil.set("Manual")
    c._aplicar_perfil()
    foto("ajustes_disparos_manual", c.win)
    c.var_perfil.set("Semiautomático")
    c._aplicar_perfil()
    c.v["ticket_quando"].set("Nunca")
    c.v["sens"].set("Alta")
    c.var_atalho.set("ctrl+alt+r")
    c.salvar()
    novo = config.carregar()
    print("salvo:", {k: novo[k] for k in ("inicio_automatico", "parar_sozinho", "aviso_fim", "sensibilidade",
                                           "pedir_ticket_inicio", "perguntar_ticket_final", "atalho",
                                           "retencao_modo", "retencao_dias", "palavras_reuniao", "pre_gravacao")})
    medir("trocar tema (claro/escuro)", lambda: A.ui.aplicar(app.root, "escuro" if TEMA == "claro" else "claro"))
    A.ui.aplicar(app.root, TEMA)

    medir("abrir assistente", app.abrir_assistente)
    a = app.janela_assistente
    a.win.geometry("+380+10")
    for i in range(5):
        a.passo = i
        medir(f"  passo {i + 1}", a.mostrar)
        foto(f"assistente_{i + 1}", a.win)
    a.cancelar()
    app.root.destroy()


erros = []


def seguro():
    try:
        roteiro()
    except Exception:
        import traceback
        traceback.print_exc()
        erros.append(1)
        app.root.destroy()


app.root.after(300, seguro)
app.root.mainloop()
sys.exit(1 if erros else 0)
