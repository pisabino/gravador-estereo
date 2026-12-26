"""Configuração do gravador, gravada em %APPDATA%\\GravadorEstereo\\config.ini."""
import configparser
import os
import sys

APP = "GravadorEstereo"

if getattr(sys, "frozen", False):  # rodando como .exe
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PASTA_DADOS = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), APP)
CONFIG_PATH = os.path.join(PASTA_DADOS, "config.ini")
CONFIG_EMPRESA = os.path.join(BASE_DIR, "config.ini")  # opcional: padrões distribuídos junto do .exe
LOG_PATH = os.path.join(PASTA_DADOS, "gravador.log")
# gravações em andamento (para recuperar depois de uma queda) e a última gravação processada
# (guardada por alguns minutos para juntar com um retorno do cliente)
PASTA_ANDAMENTO = os.path.join(PASTA_DADOS, "em_andamento")
PASTA_RECENTE = os.path.join(PASTA_DADOS, "recente")
RETENCAO_MODOS = ("perguntar", "automatico", "desligado")

# Como o softphone roda na máquina -> quais programas indicam ligação em andamento
MODOS = {
    "detectar": "Detectado automaticamente",
    "chrome": "Google Chrome (site ou extensão)",
    "edge": "Microsoft Edge (site ou extensão)",
    "firefox": "Mozilla Firefox (extensão)",
    "app": "Aplicativo instalado no computador",
    "manual": "Sem gravação automática",
}
APPS_DO_MODO = {"chrome": ["chrome.exe"], "edge": ["msedge.exe"], "firefox": ["firefox.exe"]}
QUALIDADES = {"Econômica": 24, "Normal": 32, "Alta": 48}
# sensibilidade do início automático: (pico mínimo de som 0..1, segundos com som nos últimos 3 s)
SENSIBILIDADES = {"alta": (0.003, 1), "normal": (0.005, 2), "baixa": (0.01, 3)}


def pasta_padrao():
    docs = os.path.join(os.path.expanduser("~"), "Documents")
    base = docs if os.path.isdir(docs) else os.path.expanduser("~")
    return os.path.join(base, "Gravações")


PADROES = {
    "pasta_gravacoes": "",
    "microfone": "",
    "saida": "",
    "modo_softphone": "detectar",
    "apps_ligacao": "",
    "espera_fim_seg": "4",
    "silencio_fim_seg": "60",
    "parar_sozinho": "nao",
    "inicio_automatico": "sim",
    "pedir_ticket_inicio": "nao",
    "perguntar_ticket_final": "sim",
    "manter_na_frente": "sim",
    "limite_seguranca_min": "10",
    "segura_microfone": "",
    "atalho": "ctrl+alt+g",
    "atalho_pausa": "ctrl+alt+p",
    "mp3_kbps": "32",
    "limpar_vazamento": "sim",
    "assistente_concluido": "nao",
    # v4.0: controle fino dos disparos automáticos e manuais
    "sensibilidade": "normal",
    "iniciar_pelo_microfone": "sim",
    "descartar_sem_voz": "sim",
    "aviso_fim": "sim",
    "aviso_fim_seg": "90",
    "ticket_espera_min": "3",
    "pausa_atalho_min": "0",
    "sons": "sim",
    "notificacoes": "sim",
    "tema": "claro",
    # v6.0
    "pre_gravacao": "nao",
    "pre_gravacao_seg": "5",
    "normalizar_volume": "sim",
    "alerta_canal_mudo": "sim",
    "lembrar_ticket": "sim",
    "confirmar_ticket_fim": "sim",
    "sugerir_ticket_copiado": "sim",
    "pausa_reuniao": "sim",
    "palavras_reuniao": "",
    "juntar_retorno": "sim",
    "juntar_janela_seg": "60",
    "retencao_modo": "perguntar",
    "retencao_dias": "90",
    "retencao_adiada_ate": "",
}


def _inteiro(valor, padrao, minimo=0):
    try:
        return max(minimo, int(str(valor).strip()))
    except ValueError:
        return padrao


def _sim(valor):
    return str(valor).strip().lower() in ("sim", "s", "true", "1", "yes")


def _ler_arquivo(caminho, destino):
    if not os.path.exists(caminho):
        return
    cp = configparser.ConfigParser()
    try:
        cp.read(caminho, encoding="utf-8")
    except configparser.Error:
        return
    if cp.has_section("geral"):
        for chave in PADROES:
            valor = cp["geral"].get(chave)
            if valor is not None and valor.strip() != "":
                destino[chave] = valor.strip()
        # compatibilidade com versões anteriores
        if "modo_automatico" in cp["geral"] and not _sim(cp["geral"]["modo_automatico"]):
            destino["modo_softphone"] = "manual"


def carregar():
    bruto = dict(PADROES)
    _ler_arquivo(CONFIG_EMPRESA, bruto)
    _ler_arquivo(CONFIG_PATH, bruto)
    return _tipar(bruto)


def padroes():
    """Valores de fábrica, já convertidos (usado por Restaurar padrões)."""
    bruto = dict(PADROES)
    _ler_arquivo(CONFIG_EMPRESA, bruto)  # os padrões da empresa valem como fábrica
    return _tipar(bruto)


def _tipar(bruto):
    try:
        espera = max(1, int(bruto["espera_fim_seg"]))
    except ValueError:
        espera = 4
    try:
        silencio = max(10, int(bruto["silencio_fim_seg"]))
    except ValueError:
        silencio = 60
    try:
        limite_seg_min = max(0, int(bruto["limite_seguranca_min"]))
    except ValueError:
        limite_seg_min = 10
    segura = bruto["segura_microfone"].strip().lower()
    try:
        kbps = int(bruto["mp3_kbps"])
    except ValueError:
        kbps = 32
    kbps = min((16, 24, 32, 40, 48, 56, 64), key=lambda v: abs(v - kbps))
    modo = bruto["modo_softphone"] if bruto["modo_softphone"] in MODOS else "detectar"
    return {
        "pasta": bruto["pasta_gravacoes"] or pasta_padrao(),
        "microfone": bruto["microfone"],
        "saida": bruto["saida"],
        "modo": modo,
        "apps_ligacao": [a.strip().lower() for a in bruto["apps_ligacao"].split(",") if a.strip()],
        "espera_fim_seg": espera,
        "silencio_fim_seg": silencio,
        # False = início automático e fim só quando o analista parar (sem cortar a ligação)
        "parar_sozinho": _sim(bruto["parar_sozinho"]),
        # a gravação começa sozinha quando o softphone toca som
        "inicio_automatico": _sim(bruto["inicio_automatico"]),
        # janela pedindo o ticket assim que a gravação começa
        "pedir_ticket_inicio": _sim(bruto["pedir_ticket_inicio"]),
        # se o campo Ticket estiver vazio, perguntar antes de salvar (desligado = salva direto)
        "perguntar_ticket_final": _sim(bruto["perguntar_ticket_final"]),
        "manter_na_frente": _sim(bruto["manter_na_frente"]),
        "limite_seguranca_min": limite_seg_min,
        # o softphone deixa o microfone aberto o tempo todo? None = descobrir sozinho
        "segura_microfone": True if segura in ("sim", "s", "1", "true") else
                            False if segura in ("nao", "não", "n", "0", "false") else None,
        "atalho": bruto["atalho"],
        "atalho_pausa": bruto["atalho_pausa"],
        "mp3_kbps": kbps,
        "limpar_vazamento": _sim(bruto["limpar_vazamento"]),
        "assistente_concluido": _sim(bruto["assistente_concluido"]),
        "sensibilidade": bruto["sensibilidade"] if bruto["sensibilidade"] in SENSIBILIDADES else "normal",
        # também começa quando o softphone abre o microfone (programas que soltam o microfone entre ligações)
        "iniciar_pelo_microfone": _sim(bruto["iniciar_pelo_microfone"]),
        # gravação automática sem nenhuma fala do analista é descartada (toque não atendido)
        "descartar_sem_voz": _sim(bruto["descartar_sem_voz"]),
        # no modo "você para": avisar quando a ligação parecer encerrada
        "aviso_fim": _sim(bruto["aviso_fim"]),
        "aviso_fim_seg": _inteiro(bruto["aviso_fim_seg"], 90, 30),
        # minutos para responder a pergunta do ticket; 0 = esperar sempre
        "ticket_espera_min": _inteiro(bruto["ticket_espera_min"], 3),
        # duração da pausa pelo atalho; 0 = até retomar
        "pausa_atalho_min": _inteiro(bruto["pausa_atalho_min"], 0),
        "sons": _sim(bruto["sons"]),
        "notificacoes": _sim(bruto["notificacoes"]),
        "tema": bruto["tema"] if bruto["tema"] in ("claro", "escuro", "sistema") else "claro",
        # guarda os segundos anteriores ao início (mantém o microfone aberto enquanto aguarda)
        "pre_gravacao": _sim(bruto["pre_gravacao"]),
        "pre_gravacao_seg": min(15, _inteiro(bruto["pre_gravacao_seg"], 5, 1)),
        "normalizar_volume": _sim(bruto["normalizar_volume"]),
        "alerta_canal_mudo": _sim(bruto["alerta_canal_mudo"]),
        "lembrar_ticket": _sim(bruto["lembrar_ticket"]),
        "confirmar_ticket_fim": _sim(bruto["confirmar_ticket_fim"]),
        "sugerir_ticket_copiado": _sim(bruto["sugerir_ticket_copiado"]),
        "pausa_reuniao": _sim(bruto["pausa_reuniao"]),
        "palavras_reuniao": [p.strip() for p in bruto["palavras_reuniao"].split(",") if p.strip()],
        "juntar_retorno": _sim(bruto["juntar_retorno"]),
        "juntar_janela_seg": _inteiro(bruto["juntar_janela_seg"], 60, 10),
        # LGPD: prazo de guarda das gravações
        "retencao_modo": bruto["retencao_modo"] if bruto["retencao_modo"] in RETENCAO_MODOS else "perguntar",
        "retencao_dias": _inteiro(bruto["retencao_dias"], 90, 1),
        "retencao_adiada_ate": bruto["retencao_adiada_ate"].strip(),
    }


def apps_para_detectar(cfg):
    """Lista de nomes de programa que indicam ligação. None = automático desligado."""
    if cfg["modo"] == "manual" or not cfg.get("inicio_automatico", True):
        return None
    if cfg["modo"] in APPS_DO_MODO:
        return APPS_DO_MODO[cfg["modo"]]
    return cfg["apps_ligacao"]  # vazio = qualquer programa


def _sn(valor):
    return "sim" if valor else "nao"


def salvar(cfg):
    os.makedirs(PASTA_DADOS, exist_ok=True)
    cp = configparser.ConfigParser()
    cp["geral"] = {
        "pasta_gravacoes": cfg["pasta"],
        "microfone": cfg["microfone"],
        "saida": cfg["saida"],
        "modo_softphone": cfg["modo"],
        "apps_ligacao": ",".join(cfg["apps_ligacao"]),
        "espera_fim_seg": str(cfg["espera_fim_seg"]),
        "silencio_fim_seg": str(cfg["silencio_fim_seg"]),
        "parar_sozinho": "sim" if cfg.get("parar_sozinho") else "nao",
        "inicio_automatico": "sim" if cfg.get("inicio_automatico", True) else "nao",
        "pedir_ticket_inicio": "sim" if cfg.get("pedir_ticket_inicio") else "nao",
        "perguntar_ticket_final": "sim" if cfg.get("perguntar_ticket_final", True) else "nao",
        "manter_na_frente": "sim" if cfg.get("manter_na_frente", True) else "nao",
        "limite_seguranca_min": str(cfg.get("limite_seguranca_min", 10)),
        "segura_microfone": {True: "sim", False: "nao"}.get(cfg.get("segura_microfone"), ""),
        "atalho": cfg["atalho"],
        "atalho_pausa": cfg.get("atalho_pausa", "ctrl+alt+p"),
        "mp3_kbps": str(cfg["mp3_kbps"]),
        "limpar_vazamento": "sim" if cfg["limpar_vazamento"] else "nao",
        "assistente_concluido": "sim" if cfg["assistente_concluido"] else "nao",
        "sensibilidade": cfg.get("sensibilidade", "normal"),
        "iniciar_pelo_microfone": _sn(cfg.get("iniciar_pelo_microfone", True)),
        "descartar_sem_voz": _sn(cfg.get("descartar_sem_voz", True)),
        "aviso_fim": _sn(cfg.get("aviso_fim", True)),
        "aviso_fim_seg": str(cfg.get("aviso_fim_seg", 90)),
        "ticket_espera_min": str(cfg.get("ticket_espera_min", 3)),
        "pausa_atalho_min": str(cfg.get("pausa_atalho_min", 0)),
        "sons": _sn(cfg.get("sons", True)),
        "notificacoes": _sn(cfg.get("notificacoes", True)),
        "tema": cfg.get("tema", "claro"),
        "pre_gravacao": _sn(cfg.get("pre_gravacao", False)),
        "pre_gravacao_seg": str(cfg.get("pre_gravacao_seg", 5)),
        "normalizar_volume": _sn(cfg.get("normalizar_volume", True)),
        "alerta_canal_mudo": _sn(cfg.get("alerta_canal_mudo", True)),
        "lembrar_ticket": _sn(cfg.get("lembrar_ticket", True)),
        "confirmar_ticket_fim": _sn(cfg.get("confirmar_ticket_fim", True)),
        "sugerir_ticket_copiado": _sn(cfg.get("sugerir_ticket_copiado", True)),
        "pausa_reuniao": _sn(cfg.get("pausa_reuniao", True)),
        "palavras_reuniao": ", ".join(cfg.get("palavras_reuniao", [])),
        "juntar_retorno": _sn(cfg.get("juntar_retorno", True)),
        "juntar_janela_seg": str(cfg.get("juntar_janela_seg", 60)),
        "retencao_modo": cfg.get("retencao_modo", "perguntar"),
        "retencao_dias": str(cfg.get("retencao_dias", 90)),
        "retencao_adiada_ate": cfg.get("retencao_adiada_ate", ""),
    }
    tmp = CONFIG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("; Configuração do Gravador Estéreo. Use o botão Configurar no programa.\n")
        cp.write(f)
    os.replace(tmp, CONFIG_PATH)
