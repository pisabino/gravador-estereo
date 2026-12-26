import os, sys, tempfile
sys.path.insert(0, sys.argv[1])
os.environ["APPDATA"] = tempfile.mkdtemp()
from g55 import config, deteccao as D

def som(p, ativo=True):
    return {"chrome.exe": {"ativo": ativo, "pico": p}}

def segundos_ate_iniciar(sens, pico):
    lim, seg = config.SENSIBILIDADES[sens]
    m = D.MonitorLigacao(["chrome.exe"], segura_microfone=True, limiar_som=lim, segundos_com_som=seg)
    m.atualizar(0, [], som(0))
    for t in range(1, 8):
        if m.atualizar(t, [], som(pico)) == "iniciar":
            return t
    return None

ok = True
def confere(nome, obtido, esperado):
    global ok
    r = obtido == esperado
    ok &= r
    print(("OK  " if r else "FALHA"), nome, "->", obtido, "(esperado", esperado, ")")

confere("alta começa com 1 s", segundos_ate_iniciar("alta", .004), 1)
confere("normal começa com 2 s", segundos_ate_iniciar("normal", .006), 2)
confere("baixa precisa de 3 s", segundos_ate_iniciar("baixa", .02), 3)
confere("baixa ignora som fraco", segundos_ate_iniciar("baixa", .006), None)
confere("normal ignora som fraquíssimo", segundos_ate_iniciar("normal", .004), None)

def pelo_mic(flag):
    m = D.MonitorLigacao(["chrome.exe"], segura_microfone=False, iniciar_pelo_microfone=flag)
    m.atualizar(0, [], som(0))
    return m.atualizar(1, [r"c:\chrome.exe"], som(0))
confere("microfone aberto inicia (ligado)", pelo_mic(True), "iniciar")
confere("microfone aberto não inicia (desligado)", pelo_mic(False), None)

def aviso(seg):
    m = D.MonitorLigacao(["chrome.exe"], segura_microfone=True, parar_sozinho=False, aviso_fim_seg=seg,
                         limite_seguranca_seg=0)
    m.atualizar(0, [], som(.1)); m.atualizar(1, [], som(.1)); m.iniciou(1, True)
    for t in range(2, 400):
        m.atualizar(t, [], som(0, ativo=False), ultima_voz_analista=1, ultimo_som_saida=1)
        if m.parece_encerrada:
            return t
confere("aviso em ~60 s", aviso(60) in range(55, 70), True)
confere("aviso em ~180 s", aviso(180) in range(175, 190), True)

# configuração: ida e volta
c = config.carregar()
c.update(sensibilidade="baixa", iniciar_pelo_microfone=False, descartar_sem_voz=False, aviso_fim=False,
         aviso_fim_seg=120, ticket_espera_min=0, pausa_atalho_min=30, sons=False, notificacoes=False, tema="escuro")
config.salvar(c)
d = config.carregar()
for k in ("sensibilidade", "iniciar_pelo_microfone", "descartar_sem_voz", "aviso_fim", "aviso_fim_seg",
          "ticket_espera_min", "pausa_atalho_min", "sons", "notificacoes", "tema"):
    confere(f"config {k}", d[k], c[k])
print("TUDO OK" if ok else "HÁ FALHAS")
sys.exit(0 if ok else 1)
