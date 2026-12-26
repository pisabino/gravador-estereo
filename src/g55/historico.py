"""Janela "Gravações": as ligações do dia (ou dos últimos 7 dias), com ouvir, mostrar na pasta,
corrigir o ticket e excluir gravações já salvas."""
import datetime
import logging
import os
import shutil
import tempfile
import tkinter as tk
from tkinter import ttk

from . import registro, sistema, ui
from .ui import px

PERIODOS = {"Hoje": 1, "7 dias": 7}
# "Ouvir" abre uma cópia: o player não prende o original, que pode ser renomeado ou excluído
PASTA_OUVIR = os.path.join(tempfile.gettempdir(), "GravadorEstereo_ouvir")
log = logging.getLogger("gravador")


def limpar_copias():
    """Apaga as cópias de "Ouvir" que não estão mais abertas em nenhum player."""
    if not os.path.isdir(PASTA_OUVIR):
        return
    for nome in os.listdir(PASTA_OUVIR):
        try:
            os.remove(os.path.join(PASTA_OUVIR, nome))
        except OSError:
            pass  # ainda aberta no player


class JanelaGravacoes:
    def __init__(self, master, cfg, ao_mudar=None):
        self.cfg = cfg
        self.ao_mudar = ao_mudar
        self.linhas = {}
        self.win = w = ui.janela(master, "Gravações", 560, 460)
        w.bind("<Escape>", lambda e: w.destroy())
        q = ttk.Frame(w, padding=px(14))
        q.pack(fill="both", expand=True)

        topo = ttk.Frame(q)
        topo.pack(fill="x")
        self.var_periodo = tk.StringVar(value="Hoje")
        ui.segmentos(topo, self.var_periodo, PERIODOS, self.carregar).pack(side="left")
        ttk.Button(topo, text="Abrir pasta", command=self.abrir_pasta).pack(side="right")
        self.lbl_resumo = ttk.Label(q, text="", style="Suave.TLabel")
        self.lbl_resumo.pack(anchor="w", pady=(px(10), px(6)))

        colunas = ("hora", "ticket", "duracao", "origem")
        self.lista = ttk.Treeview(q, columns=colunas, show="headings", selectmode="extended", height=9)
        for col, titulo, larg, anc in (("hora", "Hora", 110, "w"), ("ticket", "Ticket", 130, "w"),
                                       ("duracao", "Duração", 80, "e"), ("origem", "Início", 150, "w")):
            self.lista.heading(col, text=titulo, anchor=anc)
            self.lista.column(col, width=px(larg), anchor=anc, stretch=col == "origem")
        self.lista.pack(fill="both", expand=True)
        self.lista.tag_configure("sem", foreground=ui.P["alerta"])
        self.lista.tag_configure("apagada", foreground=ui.P["desativado"])
        self.lista.bind("<Double-1>", lambda e: self.ouvir())
        self.lista.bind("<<TreeviewSelect>>", lambda e: self._botoes())

        acoes = ttk.Frame(q)
        acoes.pack(fill="x", pady=(px(10), 0))
        self.btn_ouvir = ttk.Button(acoes, text="Ouvir", command=self.ouvir)
        self.btn_ouvir.pack(side="left")
        self.btn_mostrar = ttk.Button(acoes, text="Mostrar na pasta", command=self.mostrar)
        self.btn_mostrar.pack(side="left", padx=px(6))
        self.btn_excluir = ttk.Button(acoes, text="Excluir", command=self.excluir)
        self.btn_excluir.pack(side="left")
        self.btn_corrigir = ttk.Button(acoes, text="Corrigir ticket", style="Primario.TButton",
                                       command=self.corrigir)
        self.btn_corrigir.pack(side="right")
        self.lbl_msg = ttk.Label(q, text="Dica: segure Ctrl para escolher mais de uma gravação.",
                                 style="Pequeno.TLabel", wraplength=px(520), justify="left")
        self.lbl_msg.pack(anchor="w", pady=(px(6), 0))
        limpar_copias()
        self.carregar()

    # ------------------------------------------------------------------ dados
    def carregar(self, selecionar=None):
        self.lista.delete(*self.lista.get_children())
        self.linhas = {}
        dias = PERIODOS[self.var_periodo.get()]
        try:
            linhas = registro.do_periodo(self.cfg, dias)
        except OSError as e:
            linhas = []
            self.lbl_msg.configure(text=f"Não consegui ler o registro: {e}", style="PerigoCor.TLabel")
        total = sum(registro.segundos(l["Duração"]) for l in linhas)
        sem = sum(1 for l in linhas if not l["Ticket"])
        h, m = divmod(total // 60, 60)
        tempo = f"{h} h {m:02d} min" if h else f"{m} min"
        resumo = f"{len(linhas)} gravações · {tempo}"
        if sem:
            resumo += f" · {sem} sem ticket"
        self.lbl_resumo.configure(text=resumo if linhas else "Nenhuma gravação neste período.")
        for l in linhas:
            existe = bool(l["_caminho"]) and os.path.exists(l["_caminho"])
            hora = f"{l['_inicio']:%d/%m %H:%M}" if dias > 1 else f"{l['_inicio']:%H:%M}"
            tags = () if existe else ("apagada",)
            if existe and not l["Ticket"]:
                tags = ("sem",)
            iid = self.lista.insert("", "end", values=(hora, l["Ticket"] or "Sem ticket", l["Duração"],
                                                       l["Início da gravação"]), tags=tags)
            self.linhas[iid] = l
        filhos = self.lista.get_children()
        alvo = next((i for i in filhos if selecionar and os.path.normcase(self.linhas[i]["_caminho"]) ==
                     os.path.normcase(selecionar)), filhos[0] if filhos else None)
        if alvo:
            self.lista.selection_set(alvo)
            self.lista.see(alvo)
        self._botoes()

    def _selecionadas(self):
        return [self.linhas[i] for i in self.lista.selection() if i in self.linhas]

    def _selecionada(self):
        sel = self._selecionadas()
        return sel[0] if len(sel) == 1 else None

    def _botoes(self):
        existentes = [l for l in self._selecionadas() if l["_caminho"] and os.path.exists(l["_caminho"])]
        uma = len(self._selecionadas()) == 1 and len(existentes) == 1
        for b in (self.btn_ouvir, self.btn_mostrar, self.btn_corrigir):
            b.state(["!disabled"] if uma else ["disabled"])
        self.btn_excluir.state(["!disabled"] if existentes else ["disabled"])
        self.btn_excluir.configure(text=f"Excluir ({len(existentes)})" if len(existentes) > 1 else "Excluir")

    def _mensagem(self, texto, tipo="ok"):
        self.lbl_msg.configure(text=texto, style={"ok": "OkCor.TLabel", "erro": "PerigoCor.TLabel"}.get(
            tipo, "Pequeno.TLabel"))

    # ------------------------------------------------------------------ ações
    def ouvir(self):
        l = self._selecionada()
        if not (l and os.path.exists(l["_caminho"])):
            return
        try:
            os.makedirs(PASTA_OUVIR, exist_ok=True)
            copia = os.path.join(PASTA_OUVIR, os.path.basename(l["_caminho"]))
            shutil.copy2(l["_caminho"], copia)
        except OSError:
            copia = l["_caminho"]  # sem cópia (disco cheio?): abre o original
        sistema.abrir_arquivo(copia)

    def mostrar(self):
        l = self._selecionada()
        if l and os.path.exists(l["_caminho"]):
            sistema.mostrar_arquivo(l["_caminho"])

    def abrir_pasta(self):
        os.makedirs(self.cfg["pasta"], exist_ok=True)
        sistema.abrir_no_explorer(self.cfg["pasta"])

    def corrigir(self):
        l = self._selecionada()
        if not l:
            return
        win = ui.janela(self.win, "Corrigir ticket", 360, 200)
        q = ttk.Frame(win, padding=px(16))
        q.pack(fill="both", expand=True)
        ttk.Label(q, text=f"Ligação das {l['_inicio']:%H:%M} de {l['_inicio']:%d/%m}",
                  style="Negrito.TLabel").pack(anchor="w")
        var = tk.StringVar(value=l["Ticket"])
        ent = ttk.Entry(q, textvariable=var, font=self.win.master.fontes["ticket"]
                        if hasattr(self.win.master, "fontes") else None, style="Ticket.TEntry")
        ent.pack(fill="x", pady=px(8))
        erro = ttk.Label(q, text="", style="PerigoCor.TLabel", wraplength=px(320), justify="left")
        erro.pack(anchor="w")
        linha = ttk.Frame(q)
        linha.pack(fill="x", side="bottom")

        def salvar():
            novo = "".join(c for c in var.get() if c.isdigit())
            try:
                caminho = registro.corrigir_ticket(self.cfg, l["_caminho"], novo)
            except OSError as e:
                motivo = registro.motivo_erro(e)
                log.warning("Correção de ticket falhou (%s): %s", os.path.basename(l["_caminho"]), e)
                erro.configure(text=f"Não consegui renomear: {motivo}")
                return
            except (ValueError, registro.RegistroOcupado) as e:
                log.warning("Correção de ticket falhou (%s): %s", os.path.basename(l["_caminho"]), e)
                erro.configure(text=f"Não consegui corrigir: {e}")
                return
            win.destroy()
            log.info("Ticket corrigido: %s -> %s", os.path.basename(l["_caminho"]), os.path.basename(caminho))
            self._mensagem(f"Ticket corrigido. Arquivo: {os.path.basename(caminho)}")
            self.carregar(selecionar=caminho)
            if self.ao_mudar:
                self.ao_mudar(l["_caminho"], caminho)

        ent.bind("<Return>", lambda e: salvar())
        ttk.Button(linha, text="Salvar", style="Primario.TButton", command=salvar).pack(side="right")
        ttk.Button(linha, text="Cancelar", command=win.destroy).pack(side="right", padx=px(6))
        win.after(100, ent.focus_force)

    def excluir(self):
        alvo = [l for l in self._selecionadas() if l["_caminho"] and os.path.exists(l["_caminho"])]
        if not alvo:
            return
        n = len(alvo)
        win = ui.janela(self.win, "Excluir gravações", 380, 190)
        q = ttk.Frame(win, padding=px(16))
        q.pack(fill="both", expand=True)
        titulo = (f"Excluir a gravação das {alvo[0]['_inicio']:%H:%M} ({alvo[0]['Ticket'] or 'sem ticket'})?"
                  if n == 1 else f"Excluir {n} gravações?")
        ttk.Label(q, text=titulo, style="Negrito.TLabel").pack(anchor="w")
        ttk.Label(q, text="A exclusão é definitiva (não passa pela Lixeira). A linha no registro_gravacoes.csv "
                  "continua, com a anotação da exclusão.", style="Suave.TLabel", wraplength=px(340),
                  justify="left").pack(anchor="w", pady=(px(6), 0))
        linha = ttk.Frame(q)
        linha.pack(fill="x", side="bottom")

        def confirmar():
            win.destroy()
            lista = [(l["_caminho"], l["_inicio"].date(), os.path.getsize(l["_caminho"])) for l in alvo]
            nota = f"Áudio excluído pelo usuário em {datetime.date.today():%d/%m/%Y}."
            feitas, total, erros = registro.excluir(self.cfg, lista, nota=nota)
            log.info("Exclusão pelo usuário: %d gravações (%s). Erros: %s", feitas,
                     registro.tamanho_legivel(total), erros or "nenhum")
            if erros:
                self._mensagem(f"{feitas} de {n} excluídas. Não consegui excluir: " + "; ".join(erros), "erro")
            else:
                self._mensagem(f"{feitas} gravação excluída." if feitas == 1 else f"{feitas} gravações excluídas.")
            self.carregar()
            if self.ao_mudar:
                for l in alvo:
                    if not os.path.exists(l["_caminho"]):
                        self.ao_mudar(l["_caminho"], None)

        ttk.Button(linha, text="Excluir", style="Perigo.TButton", command=confirmar).pack(side="right")
        ttk.Button(linha, text="Cancelar", command=win.destroy).pack(side="right", padx=px(6))
        win.bind("<Escape>", lambda e: win.destroy())
