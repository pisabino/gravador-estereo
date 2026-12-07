"""Som que cada programa está tocando agora (sessões de áudio do Windows).

Não grava nada: só lê o medidor de volume que o Windows mantém para cada
programa, em todas as saídas de áudio ativas.
"""
import sys

from .sistema import log

_nomes_pid = {}
_falhou = False


def _nome_pid(pid):
    nome = _nomes_pid.get(pid)
    if nome is None:
        try:
            import psutil
            nome = psutil.Process(pid).name().lower()
        except Exception:
            nome = f"pid{pid}"
        if len(_nomes_pid) > 500:
            _nomes_pid.clear()
        _nomes_pid[pid] = nome
    return nome


def som_dos_programas():
    """Retorna {"chrome.exe": {"ativo": bool, "pico": float 0..1}, ...}.
    "ativo" = o programa está com a saída de áudio aberta; "pico" = volume do momento.
    Em caso de falha retorna None (detecção pelo som indisponível)."""
    global _falhou
    if not sys.platform.startswith("win"):
        return None
    try:
        import comtypes
        from pycaw.api.audiopolicy import IAudioSessionControl2, IAudioSessionManager2
        from pycaw.api.endpointvolume import IAudioMeterInformation
        from pycaw.api.mmdeviceapi import IMMDeviceEnumerator
        from pycaw.constants import CLSID_MMDeviceEnumerator

        enum = comtypes.CoCreateInstance(CLSID_MMDeviceEnumerator, IMMDeviceEnumerator,
                                         comtypes.CLSCTX_INPROC_SERVER)
        colecao = enum.EnumAudioEndpoints(0, 1)  # saídas (eRender), só as ativas
        resultado = {}
        for i in range(colecao.GetCount()):
            try:
                dev = colecao.Item(i)
                mgr = dev.Activate(IAudioSessionManager2._iid_, comtypes.CLSCTX_ALL, None)
                mgr = mgr.QueryInterface(IAudioSessionManager2)
                sessoes = mgr.GetSessionEnumerator()
                for j in range(sessoes.GetCount()):
                    ctl = sessoes.GetSession(j)
                    if ctl is None:
                        continue
                    ctl2 = ctl.QueryInterface(IAudioSessionControl2)
                    pid = ctl2.GetProcessId()
                    if not pid:
                        continue
                    estado = ctl2.GetState()  # 0 inativa, 1 ativa, 2 expirada
                    try:
                        pico = float(ctl.QueryInterface(IAudioMeterInformation).GetPeakValue())
                    except Exception:
                        pico = 0.0
                    item = resultado.setdefault(_nome_pid(pid), {"ativo": False, "pico": 0.0})
                    item["ativo"] = item["ativo"] or estado == 1
                    item["pico"] = max(item["pico"], pico)
            except Exception:
                continue
        _falhou = False
        return resultado
    except Exception:
        if not _falhou:
            log.exception("Não foi possível ler o som dos programas; usando só o microfone.")
        _falhou = True
        return None
