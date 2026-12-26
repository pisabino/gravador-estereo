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
    nomes = {"python", "gravadorestereo"}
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
VK_NOMES = {**{0x30 + i: str(i) for i in range(10)}, **{0x41 + i: chr(0x61 + i) for i in range(26)},
            **{0x70 + i: f"f{i + 1}" for i in range(12)}}
ROTULOS_MOD = (("ctrl", "Ctrl"), ("alt", "Alt"), ("shift", "Shift"), ("win", "Win"))


def _interpretar_atalho(texto):
    """'ctrl+alt+g' -> (modificadores, tecla) ou None."""
    mods = {"ctrl": 0x2, "alt": 0x1, "shift": 0x4, "win": 0x8}
    mod, vk = 0, None
    for parte in (texto or "").lower().replace(" ", "").split("+"):
        if parte in mods:
            mod |= mods[parte]
        elif len(parte) == 1 and parte.isalnum():
            vk = ord(parte.upper())
        elif re.fullmatch(r"f([1-9]|1[0-2])", parte):
            vk = 0x70 + int(parte[1:]) - 1
        else:
            return None
    if vk is None or mod == 0:
        return None
    return mod, vk


def atalho_valido(texto):
    """Precisa de ao menos um modificador (ctrl, alt, shift, win) e uma letra, número ou F1 a F12."""
    return _interpretar_atalho(texto) is not None


def texto_atalho(mods, tecla):
    """({'ctrl','alt'}, 'g') -> 'ctrl+alt+g' na ordem padrão."""
    return "+".join([m for m, _r in ROTULOS_MOD if m in mods] + [tecla.lower()])


def rotulo_atalho(texto):
    """'ctrl+alt+g' -> 'Ctrl + Alt + G' (para mostrar na tela)."""
    nomes = dict(ROTULOS_MOD)
    return " + ".join(nomes.get(p, p.upper()) for p in (texto or "").lower().split("+") if p)


def testar_atalho(texto):
    """O Windows aceita este atalho agora? Retorna 'livre', 'em_uso', 'invalido' ou 'indisponivel'."""
    interpretado = _interpretar_atalho(texto)
    if interpretado is None:
        return "invalido"
    if not sys.platform.startswith("win"):
        return "indisponivel"
    import ctypes
    resultado = {}

    def tentar():
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        if user32.RegisterHotKey(None, 0x7FF0, interpretado[0] | 0x4000, interpretado[1]):
            user32.UnregisterHotKey(None, 0x7FF0)
            resultado["r"] = "livre"
        else:
            resultado["r"] = "em_uso"

    t = threading.Thread(target=tentar, daemon=True)
    t.start()
    t.join(2)
    return resultado.get("r", "indisponivel")


class GerenciadorAtalhos:
    """Atalhos globais. Cada atalho é registrado no Windows (RegisterHotKey); se o
    Windows recusar (outro programa já usa a combinação), o gravador passa a ouvir
    o teclado diretamente para aquela combinação. Uma única thread cuida de tudo.

    aplicar({"atalho": "ctrl+alt+g", "pausa_rapida": "ctrl+alt+p"}) -> estado por evento:
    'ok', 'alternativo' (ouvindo o teclado), 'invalido' ou 'falhou'."""

    def __init__(self, fila):
        self.fila = fila
        self.tid = None
        self.thread = None
        self.estado = {}

    def parar(self):
        tid, thread = self.tid, self.thread
        self.tid = self.thread = None
        if tid and sys.platform.startswith("win"):
            import ctypes
            ctypes.windll.user32.PostThreadMessageW(tid, 0x0012, 0, 0)  # WM_QUIT
            if thread is not None:
                thread.join(2)

    def aplicar(self, pedidos):
        self.parar()
        if not sys.platform.startswith("win"):
            self.estado = {ev: ("invalido" if not atalho_valido(tx) else "indisponivel") for ev, tx in pedidos.items()}
            return self.estado
        resultado = {}
        pronto = threading.Event()
        self.thread = threading.Thread(target=self._laco, args=(dict(pedidos), resultado, pronto), daemon=True,
                                       name="atalhos")
        self.thread.start()
        pronto.wait(3)
        self.estado = resultado
        for ev, tx in pedidos.items():
            log.info("Atalho %s (%s): %s", tx, ev, resultado.get(ev, "sem resposta"))
        return resultado

    def _laco(self, pedidos, resultado, pronto):
        import ctypes
        import ctypes.wintypes as wt
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        LRESULT = ctypes.c_ssize_t
        HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wt.WPARAM, wt.LPARAM)
        user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wt.HINSTANCE, wt.DWORD]
        user32.SetWindowsHookExW.restype = wt.HHOOK
        user32.CallNextHookEx.argtypes = [wt.HHOOK, ctypes.c_int, wt.WPARAM, wt.LPARAM]
        user32.CallNextHookEx.restype = LRESULT
        user32.UnhookWindowsHookEx.argtypes = [wt.HHOOK]
        user32.GetAsyncKeyState.restype = ctypes.c_short
        user32.GetMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT]
        kernel32.GetModuleHandleW.restype = wt.HMODULE

        class KBDLLHOOKSTRUCT(ctypes.Structure):
            _fields_ = [("vkCode", wt.DWORD), ("scanCode", wt.DWORD), ("flags", wt.DWORD),
                        ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

        por_id = {}
        alternativos = []
        for i, (evento, texto) in enumerate(pedidos.items(), start=1):
            interpretado = _interpretar_atalho(texto)
            if interpretado is None:
                resultado[evento] = "invalido"
                continue
            mod, vk = interpretado
            if user32.RegisterHotKey(None, i, mod | 0x4000, vk):  # MOD_NOREPEAT
                por_id[i] = evento
                resultado[evento] = "ok"
            else:
                log.info("O Windows recusou o atalho %s (erro %s); ouvindo o teclado.", texto,
                         ctypes.get_last_error())
                alternativos.append((mod, vk, evento))

        def modificadores():
            def apertada(vk):
                return bool(user32.GetAsyncKeyState(vk) & 0x8000)
            m = 0
            if apertada(0x11):
                m |= 0x2
            if apertada(0x12):
                m |= 0x1
            if apertada(0x10):
                m |= 0x4
            if apertada(0x5B) or apertada(0x5C):
                m |= 0x8
            return m

        segurando = set()

        def gancho(n_code, w_param, l_param):
            try:
                if n_code == 0:
                    k = ctypes.cast(l_param, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                    if w_param in (0x0100, 0x0104):  # WM_KEYDOWN, WM_SYSKEYDOWN
                        for mod, vk, evento in alternativos:
                            if k.vkCode == vk and modificadores() == mod:
                                if vk not in segurando:  # tecla mantida apertada dispara uma vez só
                                    segurando.add(vk)
                                    self.fila.put(evento)
                                return 1  # a combinação não chega ao programa da frente
                    elif w_param in (0x0101, 0x0105):  # WM_KEYUP, WM_SYSKEYUP
                        segurando.discard(k.vkCode)
            except Exception:
                pass
            return user32.CallNextHookEx(None, n_code, w_param, l_param)

        proc = HOOKPROC(gancho)  # manter a referência viva enquanto o gancho existir
        h_gancho = None
        if alternativos:
            h_gancho = user32.SetWindowsHookExW(13, proc, kernel32.GetModuleHandleW(None), 0)  # WH_KEYBOARD_LL
            for _m, _v, evento in alternativos:
                resultado[evento] = "alternativo" if h_gancho else "falhou"
        self.tid = kernel32.GetCurrentThreadId()
        pronto.set()
        msg = wt.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == 0x0312:  # WM_HOTKEY
                evento = por_id.get(int(msg.wParam))
                if evento:
                    self.fila.put(evento)
        for i in por_id:
            user32.UnregisterHotKey(None, i)
        if h_gancho:
            user32.UnhookWindowsHookEx(h_gancho)
        del proc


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


def sincronizar_inicio_windows():
    """Se o início com o Windows está ligado mas aponta para outro executável (ex.: o .exe solto antes de
    usar o instalador, ou uma pasta antiga), passa a apontar para este. Não liga nem desliga nada."""
    if not sys.platform.startswith("win") or not getattr(sys, "frozen", False):
        return
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHAVE_RUN, 0,
                            winreg.KEY_QUERY_VALUE | winreg.KEY_SET_VALUE) as k:
            atual, _tipo = winreg.QueryValueEx(k, NOME_RUN)
            if atual != comando_inicializacao():
                winreg.SetValueEx(k, NOME_RUN, 0, winreg.REG_SZ, comando_inicializacao())
                log.info("Início com o Windows atualizado para %s", sys.executable)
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


# ------------------------------------------------------------------ reunião aberta
PADROES_REUNIAO = (
    r"^Meet\s*[-–—:|]",                       # aba ativa do Google Meet ("Meet - abc-defg-hij")
    r"meet\.google\.com",
    r"\bZoom (Meeting|Workplace)\b",           # janela de reunião do Zoom
    r"Reuni[aã]o (do |no )?Zoom|Zoom.*Reuni[aã]o",
    r"(Reuni[aã]o|Meeting|Chamada|Call)\b.*\|\s*Microsoft Teams",
    r"Microsoft Teams.*\b(Reuni[aã]o|Meeting)\b",
)


def titulos_janelas():
    """Títulos das janelas visíveis (no navegador, só a aba que está na frente de cada janela)."""
    if not sys.platform.startswith("win"):
        return []
    import ctypes
    import ctypes.wintypes as wt
    user32 = ctypes.windll.user32
    titulos = []
    PROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

    def cada(hwnd, _l):
        if user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            if n:
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, buf, n + 1)
                titulos.append(buf.value)
        return True

    try:
        user32.EnumWindows(PROC(cada), 0)
    except Exception:
        return []
    return titulos


def reuniao_aberta(titulos, extras=()):
    """Título da primeira janela que parece uma reunião (Meet, Teams, Zoom ou palavras extras)."""
    for t in titulos:
        for padrao in PADROES_REUNIAO:
            if re.search(padrao, t, re.IGNORECASE):
                return t
        baixo = t.lower()
        for palavra in extras:
            if palavra and palavra.lower() in baixo:
                return t
    return None


# ------------------------------------------------------------------ área de transferência e disco
def sequencia_clipboard():
    """Número que muda a cada cópia (Windows). None fora do Windows."""
    if not sys.platform.startswith("win"):
        return None
    import ctypes
    try:
        return ctypes.windll.user32.GetClipboardSequenceNumber()
    except Exception:
        return None


def espaco_livre_mb(caminho):
    """MB livres no disco de `caminho` (sobe até achar uma pasta que exista)."""
    import shutil
    p = os.path.abspath(caminho or ".")
    while p and not os.path.exists(p):
        pai = os.path.dirname(p)
        if pai == p:
            break
        p = pai
    try:
        return shutil.disk_usage(p).free // (1 << 20)
    except OSError:
        return None
