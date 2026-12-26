"""Leitura dos sinais do Windows fora da thread da interface.

Ler o registro do microfone e as sessões de áudio de todos os dispositivos leva
de dezenas a centenas de milissegundos. Feito na thread da janela, a cada segundo,
isso dava pequenos travamentos ao clicar e trocar de tela. Aqui uma thread lê os
sinais duas vezes por segundo e a janela só consulta a última leitura.
"""
import threading
import time

from . import sessoes, sistema

INTERVALO = 0.5


class LeitorSinais(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True, name="leitor-sinais")
        self._trava = threading.Lock()
        self._dados = (0.0, [], None)
        self._reuniao = None
        self._ultima_reuniao = 0.0
        self.palavras_reuniao = ()
        self._acordar = threading.Event()
        self._saidas = (0.0, None)      # (instante, som por saída) — só lido quando pedido
        self._saidas_ate = 0.0
        self.programas_alvo = ()

    def run(self):
        try:  # COM precisa ser iniciado em cada thread que usa as sessões de áudio
            import comtypes
            comtypes.CoInitialize()
        except Exception:
            pass
        while True:
            try:
                apps = sistema.outros_apps_no_microfone()
                som = sessoes.som_dos_programas()
                with self._trava:
                    self._dados = (time.time(), apps, som)
                if time.time() < self._saidas_ate:  # durante a gravação: em que saída está o som
                    self._saidas = (time.time(), sessoes.som_por_saida(self.programas_alvo))
                if time.time() - self._ultima_reuniao >= 2:  # janelas de reunião: a cada 2 s basta
                    self._ultima_reuniao = time.time()
                    self._reuniao = sistema.reuniao_aberta(sistema.titulos_janelas(), self.palavras_reuniao)
            except Exception:
                sistema.log.exception("Erro ao ler os sinais do Windows")
            self._acordar.wait(INTERVALO)
            self._acordar.clear()

    def ultimo(self):
        """(instante, programas no microfone, som por programa) da leitura mais recente."""
        with self._trava:
            return self._dados

    def reuniao(self):
        """Título da janela de reunião aberta (Meet, Teams, Zoom) ou None."""
        return self._reuniao

    def pedir_saidas(self, segundos=5.0):
        """Liga a leitura do som por saída por alguns segundos (renovado a cada segundo na gravação)."""
        self._saidas_ate = time.time() + segundos

    def saidas(self, idade_max=3.0):
        """Última leitura do som por saída (lista) ou None se não houver uma recente."""
        t, valor = self._saidas
        return valor if time.time() - t <= idade_max else None

    def agora(self, espera=1.0):
        """Pede uma leitura nova e espera por ela (botão Detectar agora, ligação de teste)."""
        antes = self.ultimo()[0]
        self._acordar.set()
        limite = time.time() + espera
        while time.time() < limite and self.ultimo()[0] == antes:
            time.sleep(0.02)
        return self.ultimo()


_leitor = None


def leitor():
    global _leitor
    if _leitor is None:
        _leitor = LeitorSinais()
        _leitor.start()
    return _leitor
