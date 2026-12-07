"""Integração com o Windows: quem usa o microfone, atalho global, iniciar com o
Windows, instância única, log e sons."""
import logging
import os
import re
import subprocess
import sys
import threading

from .config import LOG_PATH, PASTA_DADOS

# --------------------------------------------------------------------------- #
# Log (para diagnosticar problemas: %APPDATA%\GravadorEstereo\gravador.log)
# --------------------------------------------------------------------------- #
log = logging.getLogger("gravador_estereo")


def iniciar_log():
    try:
        os.makedirs(PASTA_DADOS, exist_ok=True)
        if os.path.exists(LOG_PATH) and os.path.getsize(LOG_PATH) > 2_000_000:
            os.replace(LOG_PATH, LOG_PATH + ".1")
        h = logging.FileHandler(LOG_PATH, encoding="utf-8")
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%d/%m/%Y %H:%M:%S"))
        log.addHandler(h)
        log.setLevel(logging.INFO)
    except OSError:
        pass


# --------------------------------------------------------------------------- #
# Detecção automática: quem está usando o microfone (registro do Windows)
# --------------------------------------------------------------------------- #
CHAVE_MIC = (r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager"
             r"\ConsentStore\microphone")


def apps_usando_microfone():
    """Lista os apps que estão com o microfone aberto agora."""
    if not sys.platform.startswith("win"):
        return []
    import winreg
    ativos = []

    def varrer(caminho):
        try:
            chave = winreg.OpenKey(winreg.HKEY_CURRENT_USER, caminho)
        except OSError:
            return
        with chave:
            i = 0
            while True:
                try:
                    nome = winreg.EnumKey(chave, i)
                except OSError:
                    break
                i += 1
                if nome == "NonPackaged":
                    varrer(caminho + "\\NonPackaged")
                    continue
                try:
                    with winreg.OpenKey(chave, nome) as sub:
                        ini, _ = winreg.QueryValueEx(sub, "LastUsedTimeStart")
                        fim, _ = winreg.QueryValueEx(sub, "LastUsedTimeStop")
                    if fim == 0 and ini > 0:
                        ativos.append(nome.replace("#", "\\"))
                except OSError:
                    pass

    varrer(CHAVE_MIC)
    return ativos



def _proprio_programa():
    """Nomes que identificam o próprio gravador (ele também usa o microfone)."""
    nomes = {"python", "gravador_estereo"}
    if getattr(sys, "frozen", False):
        nomes.add(os.path.basename(sys.executable).lower())
    return nomes


def outros_apps_no_microfone():
    """Programas usando o microfone agora, sem contar o próprio gravador.
    Retorna caminhos completos em minúsculas."""
    proprio = _proprio_programa()
    return [a.lower() for a in apps_usando_microfone()
            if not any(p in a.lower() for p in proprio)]


def nome_programa(caminho):
    """'c:\\program files\\google\\chrome\\application\\chrome.exe' -> 'chrome.exe'"""
    return caminho.replace("/", "\\").rstrip("\\").split("\\")[-1]


def ligacao_em_andamento(apps_filtro):
    """apps_filtro: lista de nomes (ex.: ['chrome.exe']); vazia = qualquer programa."""
    for app in outros_apps_no_microfone():
        if not apps_filtro or any(f in app for f in apps_filtro):
            return True
    return False


# --------------------------------------------------------------------------- #
# Atalho global de teclado
# --------------------------------------------------------------------------- #
_ATALHOS = {}  # ident -> id da thread que segura o atalho


def _interpretar_atalho(texto):
    """'ctrl+alt+g' -> (modificadores, tecla) ou None."""
    mods = {"ctrl": 0x2, "alt": 0x1, "shift": 0x4, "win": 0x8}
    mod, vk = 0x4000, None  # MOD_NOREPEAT
    for parte in (texto or "").lower().replace(" ", "").split("+"):
        if parte in mods:
            mod |= mods[parte]
        elif len(parte) == 1 and parte.isalnum():
            vk = ord(parte.upper())
        elif re.fullmatch(r"f([1-9]|1[0-2])", parte):
            vk = 0x70 + int(parte[1:]) - 1
        else:
            return None
    if vk is None or mod == 0x4000:
        return None
    return mod, vk


def atalho_valido(texto):
    """Precisa de ao menos um modificador (ctrl, alt, shift, win) e uma letra, número ou F1-F12."""
    return _interpretar_atalho(texto) is not None


def cancelar_atalho(ident):
    tid = _ATALHOS.pop(ident, None)
    if tid and sys.platform.startswith("win"):
        import ctypes
        ctypes.windll.user32.PostThreadMessageW(tid, 0x0012, 0, 0)  # WM_QUIT


def registrar_atalho(texto, fila, evento="atalho", ident=1):
    """Registra um atalho global (ex.: ctrl+alt+g). Cada acionamento põe `evento` na fila.
    Chamar de novo com o mesmo ident troca o atalho."""
    if not sys.platform.startswith("win"):
        return False
    cancelar_atalho(ident)
    interpretado = _interpretar_atalho(texto)
    if interpretado is None:
        return False
    mod, vk = interpretado
    import ctypes
    import ctypes.wintypes as wt

    resultado = {"ok": False}
    pronto = threading.Event()

    def laco():
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        if not user32.RegisterHotKey(None, ident, mod, vk):
            pronto.set()
            return
        resultado["ok"] = True
        _ATALHOS[ident] = kernel32.GetCurrentThreadId()
        pronto.set()
        msg = wt.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == 0x0312:  # WM_HOTKEY
                fila.put(evento)
        user32.UnregisterHotKey(None, ident)

    threading.Thread(target=laco, daemon=True).start()
    pronto.wait(2)
    return resultado["ok"]


def bip(tipo):
    if sys.platform.startswith("win"):
        try:
            import winsound
            winsound.Beep(1000 if tipo == "inicio" else 600, 150)
        except Exception:
            pass


def abrir_no_explorer(caminho):
    if sys.platform.startswith("win"):
        os.startfile(caminho)  # noqa
    else:
        subprocess.Popen(["xdg-open", caminho])




# --------------------------------------------------------------------------- #
# Instância única e iniciar com o Windows
# --------------------------------------------------------------------------- #
_MUTEX = None


def ja_esta_aberto():
    global _MUTEX
    if not sys.platform.startswith("win"):
        return False
    import ctypes
    _MUTEX = ctypes.windll.kernel32.CreateMutexW(None, False, "GravadorEstereo_instancia_unica")
    return ctypes.windll.kernel32.GetLastError() == 183  # ERROR_ALREADY_EXISTS


CHAVE_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
NOME_RUN = "GravadorEstereo"


def comando_inicializacao():
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --minimizado'
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return f'"{pythonw}" "{os.path.abspath(sys.argv[0])}" --minimizado'


def inicia_com_windows():
    if not sys.platform.startswith("win"):
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHAVE_RUN) as k:
            winreg.QueryValueEx(k, NOME_RUN)
            return True
    except OSError:
        return False


def definir_inicio_windows(ativo):
    if not sys.platform.startswith("win"):
        return
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHAVE_RUN, 0, winreg.KEY_SET_VALUE) as k:
        if ativo:
            winreg.SetValueEx(k, NOME_RUN, 0, winreg.REG_SZ, comando_inicializacao())
        else:
            try:
                winreg.DeleteValue(k, NOME_RUN)
            except OSError:
                pass




def abrir_arquivo(caminho):
    """Abre um arquivo no programa padrão (log, configuração)."""
    if os.path.exists(caminho):
        abrir_no_explorer(caminho)


def mostrar_arquivo(caminho):
    """Abre o Explorer com o arquivo selecionado."""
    if sys.platform.startswith("win"):
        subprocess.Popen(f'explorer /select,"{os.path.normpath(caminho)}"')
    else:
        abrir_no_explorer(os.path.dirname(caminho))


def aviso(texto):
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, texto, "Gravador Estéreo", 0x40)
    except Exception:
        print(texto)
