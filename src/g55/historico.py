"""Janela "Gravações": as ligações do dia (ou dos últimos 7 dias), com ouvir, mostrar na pasta
e corrigir o ticket de uma gravação já salva."""
import os
import tkinter as tk
from tkinter import ttk

from . import registro, sistema, ui
from .ui import px

PERIODOS = {"Hoje": 1, "7 dias": 7}


class JanelaGravacoes:
    def __init__(self, master, cfg, ao_mudar=None):
        self.cfg = cfg
        self.ao_mudar = ao_mudar
        self.linhas = {}
        self.win = w = ui.janela(master, "Gravações", 560, 430, topo=False)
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
        self.lista = ttk.Treeview(q, columns=colunas, show="headings", selectmode="browse", height=9)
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
        self.btn_corrigir = ttk.Button(acoes, text="Corrigir ticket", style="Primario.TButton",
                                       command=self.corrigir)
        self.btn_corrigir.pack(side="right")
        self.lbl_msg = ttk.Label(q, text="", style="Pequeno.TLabel")
        self.lbl_msg.pack(anchor="w", pady=(px(6), 0))
        self.carregar()

    # ------------------------------------------------------------------ dados
    def carregar(self):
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
        if filhos:
            self.lista.selection_set(filhos[0])
        self._botoes()

    def _selecionada(self):
        sel = self.lista.selection()
        return self.linhas.get(sel[0]) if sel else None

    def _botoes(self):
        l = self._selecionada()
        existe = bool(l and l["_caminho"] and os.path.exists(l["_caminho"]))
        for b in (self.btn_ouvir, self.btn_mostrar, self.btn_corrigir):
            b.state(["!disabled"] if existe else ["disabled"])

    # ------------------------------------------------------------------ ações
    def ouvir(self):
        l = self._selecionada()
        if l and os.path.exists(l["_caminho"]):
            sistema.abrir_arquivo(l["_caminho"])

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
        win = ui.janela(self.win, "Corrigir ticket", 340, 170)
        q = ttk.Frame(win, padding=px(16))
        q.pack(fill="both", expand=True)
        ttk.Label(q, text=f"Ligação das {l['_inicio']:%H:%M} de {l['_inicio']:%d/%m}",
                  style="Negrito.TLabel").pack(anchor="w")
        var = tk.StringVar(value=l["Ticket"])
        ent = ttk.Entry(q, textvariable=var, font=self.win.master.fontes["ticket"]
                        if hasattr(self.win.master, "fontes") else None, style="Ticket.TEntry")
        ent.pack(fill="x", pady=px(8))
        linha = ttk.Frame(q)
        linha.pack(fill="x")

        def salvar():
            novo = "".join(c for c in var.get() if c.isdigit())
            win.destroy()
            try:
                caminho = registro.corrigir_ticket(self.cfg, l["_caminho"], novo)
            except (OSError, ValueError, registro.RegistroOcupado) as e:
                self.lbl_msg.configure(text=f"Não consegui corrigir: {e}", style="PerigoCor.TLabel")
                return
            self.lbl_msg.configure(text=f"Ticket corrigido: {os.path.basename(caminho)}", style="OkCor.TLabel")
            self.carregar()
            if self.ao_mudar:
                self.ao_mudar(l["_caminho"], caminho)

        ent.bind("<Return>", lambda e: salvar())
        ttk.Button(linha, text="Salvar", style="Primario.TButton", command=salvar).pack(side="right")
        ttk.Button(linha, text="Cancelar", command=win.destroy).pack(side="right", padx=px(6))
        win.after(100, ent.focus_force)
