"""Abre a interface com áudio simulado e tira capturas de cada tela (Linux + Xvfb)."""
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

from g55 import app as A, audio, config, sessoes, sistema  # noqa: E402

audio.listar_microfones_e_saidas = lambda: (["Headset Jabra Evolve2 (Microfone)"], ["Headset Jabra Evolve2 (Fone)"],
                                            "Headset Jabra Evolve2 (Microfone)", "Headset Jabra Evolve2 (Fone)")


class MonitorFalso:
    def __init__(self, *a):
        self.nivel = {"mic": .22, "saida": .12}

    def parar(self):
        pass


class GravadorFalso:
    def __init__(self, cfg):
        self.dispositivos = {}

    def iniciar(self, pasta):
        self.dispositivos = {"microfone": "Headset Jabra Evolve2 (Microfone)", "saida": "Headset Jabra Evolve2 (Fone)"}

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

cfg = config.carregar()
cfg.update(assistente_concluido=True, modo="chrome", tema=TEMA)
os.makedirs(config.PASTA_DADOS, exist_ok=True)
config.salvar(cfg)

app = A.App()
app.root.geometry("+10+10")
passos = []
n = [0]


def foto(nome, janela=None):
    app.root.update()
    time.sleep(0.4)
    app.root.update()
    w = janela or app.root
    x, y = w.winfo_rootx(), w.winfo_rooty()
    larg, alt = w.winfo_width(), w.winfo_height()
    arq = os.path.join(SAIDA, f"{n[0]:02d}_{nome}.png")
    n[0] += 1
    subprocess.run(["import", "-window", "root", "-crop", f"{larg}x{alt}+{x}+{y}", arq], check=True)
    print("captura", arq)


def janela_nova():
    import customtkinter as ctk
    tops = [w for w in app.root.winfo_children() if isinstance(w, ctk.CTkToplevel) and w.winfo_exists()]
    return tops[-1] if tops else None


def roteiro():
    foto("principal_pronto")
    app.ticket.set("")
    app.iniciar("automático")
    app.inicio = app.inicio.replace(minute=app.inicio.minute)
    app.ticket.set("12345")
    foto("principal_gravando")
    app.descartar_gravacao()
    app.pausar("Reunião", 60)
    foto("principal_pausa")
    app.clique_pausa()  # retoma
    app.clique_pausa()  # abre painel de pausa
    app.root.update()
    p = janela_nova()
    p.geometry("+420+10")
    foto("painel_pausa", p)
    p.destroy()
    # pergunta do ticket no fim
    app.iniciar("manual")
    app.parar()
    w = janela_nova()
    w.geometry("+420+10")
    foto("ticket_final", w)
    for fim in list(app.finalizadores):
        fim("")
    # central de configurações
    app.abrir_configuracoes()
    c = janela_nova()
    c.geometry("+420+10")
    for pagina, _t in A.CentralConfiguracoes.__mro__[0].__dict__.get("PAGINAS", ()) or []:
        pass
    from g55.configuracoes import PAGINAS
    for chave, _t in PAGINAS:
        c.ir_para(chave)
        foto(f"ajustes_{chave}", c)
    c.ir_para("disparos")
    c._aplicar_perfil("Manual", "Manual")
    foto("ajustes_disparos_manual", c)
    c._aplicar_perfil("Automático", "Automático")
    foto("ajustes_disparos_auto", c)
    c.v["fim"].set("Avisar")
    c.v["ticket_quando"].set("Nunca")
    c.v["sens"].set("Alta")
    c.var_atalho.set("ctrl+alt+r")
    c.salvar()
    novo = config.carregar()
    print("salvo:", {k: novo[k] for k in ("inicio_automatico", "parar_sozinho", "aviso_fim", "sensibilidade",
                                           "pedir_ticket_inicio", "perguntar_ticket_final", "atalho")})
    foto("principal_depois_de_salvar")
    # assistente
    app.abrir_assistente()
    a = janela_nova()
    a.geometry("+420+10")
    for i in range(5):
        a.passo = i
        a.mostrar()
        foto(f"assistente_{i + 1}", a)
    a.cancelar()
    app.root.destroy()


def seguro():
    try:
        roteiro()
    except Exception:
        import traceback
        traceback.print_exc()
        app.root.destroy()


app.root.after(800, seguro)
app.root.mainloop()
