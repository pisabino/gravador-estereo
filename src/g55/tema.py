"""Paleta e componentes visuais no estilo do Painel de Status da equipe de suporte.

Fundo branco, cartões com borda cinza clara, botão principal preto, botões
secundários brancos com borda e pílulas em tons pastel (azul, verde, laranja,
vermelho e cinza). Cada cor é um par (tema claro, tema escuro).
"""
import sys

import customtkinter as ctk

# ----------------------------------------------------------------- cores base
FUNDO = ("#ffffff", "#0b0b0c")
FUNDO_SUAVE = ("#f9fafb", "#141416")
BORDA = ("#e5e7eb", "#2a2a2e")
TEXTO = ("#111827", "#f4f4f5")
TEXTO_SUAVE = ("#6b7280", "#a1a1aa")
HOVER = ("#f3f4f6", "#232327")

PRIMARIO = ("#111111", "#fafafa")
PRIMARIO_HOVER = ("#2b2b2e", "#e4e4e7")
TEXTO_PRIMARIO = ("#ffffff", "#111111")

PERIGO = ("#dc2626", "#ef4444")
PERIGO_HOVER = ("#b91c1c", "#dc2626")

# pílulas: fundo, texto, borda
PILULAS = {
    "azul": (("#eff6ff", "#172554"), ("#1d4ed8", "#93c5fd"), ("#dbeafe", "#1e3a8a")),
    "verde": (("#ecfdf5", "#052e16"), ("#047857", "#6ee7b7"), ("#a7f3d0", "#065f46")),
    "laranja": (("#fff7ed", "#431407"), ("#c2410c", "#fdba74"), ("#fed7aa", "#7c2d12")),
    "vermelho": (("#fef2f2", "#450a0a"), ("#dc2626", "#fca5a5"), ("#fecaca", "#7f1d1d")),
    "cinza": (("#f3f4f6", "#27272a"), ("#374151", "#d4d4d8"), ("#e5e7eb", "#3f3f46")),
}
# faixas de destaque (linhas da tabela do painel)
DESTAQUE = {"laranja": ("#fff7ed", "#1c1410"), "verde": ("#f0fdf4", "#0c1a12")}

# cor sólida usada no ícone perto do relógio, por estado
COR_BANDEJA = {"pronto": "#111111", "gravando": "#dc2626", "salvando": "#ea580c", "pausado": "#6b7280"}

FAMILIA = "Segoe UI" if sys.platform.startswith("win") else "DejaVu Sans"
TEMAS = {"Claro": "light", "Escuro": "dark", "Sistema": "system"}


def fonte(tamanho=13, negrito=False):
    return ctk.CTkFont(family=FAMILIA, size=tamanho, weight="bold" if negrito else "normal")


def aplicar_tema(nome):
    """nome: 'claro', 'escuro' ou 'sistema'."""
    ctk.set_appearance_mode({"claro": "light", "escuro": "dark"}.get(nome, "system"))


# ---------------------------------------------------------------- componentes
def cartao(pai, **kw):
    opcoes = dict(fg_color=FUNDO, border_width=1, border_color=BORDA, corner_radius=12)
    opcoes.update(kw)
    return ctk.CTkFrame(pai, **opcoes)


def separador(pai):
    return ctk.CTkFrame(pai, height=1, fg_color=BORDA, corner_radius=0)


def botao_primario(pai, texto, comando, **kw):
    opcoes = dict(text=texto, command=comando, height=40, corner_radius=8, fg_color=PRIMARIO,
                  hover_color=PRIMARIO_HOVER, text_color=TEXTO_PRIMARIO, font=fonte(13, True))
    opcoes.update(kw)
    return ctk.CTkButton(pai, **opcoes)


def botao_secundario(pai, texto, comando, **kw):
    opcoes = dict(text=texto, command=comando, height=36, corner_radius=8, fg_color=FUNDO,
                  hover_color=HOVER, text_color=TEXTO, border_width=1, border_color=BORDA,
                  font=fonte(12, True))
    opcoes.update(kw)
    return ctk.CTkButton(pai, **opcoes)


def botao_link(pai, texto, comando, **kw):
    opcoes = dict(text=texto, command=comando, height=24, corner_radius=6, fg_color="transparent",
                  hover_color=HOVER, text_color=TEXTO, font=fonte(11, True), width=20)
    opcoes.update(kw)
    return ctk.CTkButton(pai, **opcoes)


_CACHE_CHAVE = {}


def _imagem_chave(ligada, ativa, escuro):
    from PIL import Image, ImageDraw
    e = 4
    w, h = 42 * e, 24 * e
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if escuro:
        trilho = "#fafafa" if ligada else "#3f3f46"
        botao = "#111111" if ligada else "#d4d4d8"
    else:
        trilho = "#111111" if ligada else "#d1d5db"
        botao = "#ffffff"
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=h // 2, fill=trilho)
    m = 3 * e
    r = h - 2 * m
    x = w - m - r if ligada else m
    d.ellipse((x, m, x + r, m + r), fill=botao)
    img = img.resize((42, 24), Image.LANCZOS)
    if not ativa:
        alfa = img.getchannel("A").point(lambda v: int(v * .35))
        img.putalpha(alfa)
    return img


def _ctk_chave(ligada, ativa):
    chave_cache = (ligada, ativa)
    if chave_cache not in _CACHE_CHAVE:
        _CACHE_CHAVE[chave_cache] = ctk.CTkImage(light_image=_imagem_chave(ligada, ativa, False),
                                                 dark_image=_imagem_chave(ligada, ativa, True), size=(42, 24))
    return _CACHE_CHAVE[chave_cache]


class Chave(ctk.CTkFrame):
    """Chave liga/desliga no estilo do painel: trilho preto quando ligada, botão branco."""

    def __init__(self, pai, texto="", variavel=None, comando=None, font=None, **_ignorar):
        super().__init__(pai, fg_color="transparent")
        self.variavel = variavel if variavel is not None else ctk.BooleanVar(value=False)
        self.comando = comando
        self.ativa = True
        self.img = ctk.CTkLabel(self, text="", image=_ctk_chave(bool(self.variavel.get()), True), cursor="hand2")
        self.img.pack(side="left")
        self.lbl = None
        if texto:
            self.lbl = ctk.CTkLabel(self, text=texto, font=font or fonte(13, True), text_color=TEXTO,
                                    cursor="hand2", anchor="w", justify="left")
            self.lbl.pack(side="left", padx=(10, 0))
        for w in (self.img, self.lbl):
            if w is not None:
                w.bind("<Button-1>", self._clique)
        self._trace = self.variavel.trace_add("write", lambda *_: self._desenhar())

    def _desenhar(self):
        try:
            if self.winfo_exists():
                self.img.configure(image=_ctk_chave(bool(self.variavel.get()), self.ativa))
                if self.lbl is not None:
                    self.lbl.configure(text_color=TEXTO if self.ativa else TEXTO_SUAVE)
        except Exception:
            pass

    def _clique(self, _evento=None):
        if not self.ativa:
            return
        self.variavel.set(not self.variavel.get())
        if self.comando:
            self.comando()

    def get(self):
        return self.variavel.get()

    def select(self):
        self.variavel.set(True)

    def deselect(self):
        self.variavel.set(False)

    def configure(self, require_redraw=False, **kw):
        if "state" in kw:
            self.ativa = kw.pop("state") != "disabled"
            self.img.configure(cursor="hand2" if self.ativa else "arrow")
            self._desenhar()
        if kw:
            super().configure(require_redraw, **kw)

    def destroy(self):
        try:
            self.variavel.trace_remove("write", self._trace)
        except Exception:
            pass
        super().destroy()


def chave(pai, texto="", variavel=None, comando=None, **kw):
    return Chave(pai, texto, variavel, comando, **kw)


def segmentado(pai, valores, variavel, comando=None, **kw):
    """Botões lado a lado; o escolhido fica preto com texto branco."""
    seg = None

    def pintar(*_):
        try:
            atual = variavel.get() if variavel is not None else seg.get()
            for valor, botao in seg._buttons_dict.items():
                botao.configure(text_color=TEXTO_PRIMARIO if valor == atual else TEXTO)
        except Exception:
            pass

    def ao_escolher(valor):
        pintar()
        if comando:
            comando(valor)

    opcoes = dict(values=list(valores), variable=variavel, command=ao_escolher, height=32, corner_radius=8,
                  fg_color=("#f3f4f6", "#1c1c1f"), selected_color=PRIMARIO, selected_hover_color=PRIMARIO_HOVER,
                  unselected_color=("#f3f4f6", "#1c1c1f"), unselected_hover_color=("#e5e7eb", "#2a2a2e"),
                  text_color=TEXTO, text_color_disabled=TEXTO_SUAVE, font=fonte(12, True))
    opcoes.update(kw)
    seg = ctk.CTkSegmentedButton(pai, **opcoes)
    if variavel is not None:
        variavel.trace_add("write", pintar)
    seg.after(10, pintar)
    return seg


def campo(pai, variavel=None, **kw):
    opcoes = dict(textvariable=variavel, height=40, corner_radius=8, border_width=1, border_color=BORDA,
                  fg_color=FUNDO, text_color=TEXTO, font=fonte(16), placeholder_text_color=TEXTO_SUAVE)
    opcoes.update(kw)
    return ctk.CTkEntry(pai, **opcoes)


def lista(pai, variavel, valores, comando=None, **kw):
    opcoes = dict(variable=variavel, values=valores, command=comando, height=36, corner_radius=8,
                  fg_color=("#f9fafb", "#1c1c1f"), button_color=("#f3f4f6", "#27272a"),
                  button_hover_color=("#e5e7eb", "#3f3f46"), text_color=TEXTO, font=fonte(12),
                  dropdown_font=fonte(12), dynamic_resizing=False)
    opcoes.update(kw)
    return ctk.CTkOptionMenu(pai, **opcoes)


def barra_nivel(pai, **kw):
    opcoes = dict(height=8, corner_radius=4, progress_color=("#16a34a", "#22c55e"),
                  fg_color=("#f3f4f6", "#27272a"))
    opcoes.update(kw)
    return ctk.CTkProgressBar(pai, **opcoes)


def rotulo(pai, texto="", tamanho=12, negrito=False, suave=False, **kw):
    opcoes = dict(text=texto, font=fonte(tamanho, negrito), text_color=TEXTO_SUAVE if suave else TEXTO,
                  anchor="w", justify="left")
    opcoes.update(kw)
    return ctk.CTkLabel(pai, **opcoes)


class Pilula(ctk.CTkFrame):
    """Etiqueta arredondada com borda, como 'Em andamento' e 'Solicitada' no painel."""

    def __init__(self, pai, texto="", tipo="cinza", tamanho=11):
        fundo, cor, borda = PILULAS[tipo]
        super().__init__(pai, fg_color=fundo, border_color=borda, border_width=1, corner_radius=8)
        self.lbl = ctk.CTkLabel(self, text=texto, text_color=cor, font=fonte(tamanho, True), height=18)
        self.lbl.pack(padx=9, pady=3)

    def configurar(self, texto=None, tipo=None):
        if tipo:
            fundo, cor, borda = PILULAS[tipo]
            self.configure(fg_color=fundo, border_color=borda)
            self.lbl.configure(text_color=cor)
        if texto is not None:
            self.lbl.configure(text=texto)


# --------------------------------------------------------------------- ícones
def _desenhar_headset(d, caixa, cor, espessura):
    """Headset simples: arco + duas conchas + haste do microfone."""
    x0, y0, x1, y1 = caixa
    w, h = x1 - x0, y1 - y0
    d.arc((x0 + w * .14, y0 + h * .12, x1 - w * .14, y1 - h * .02), start=180, end=360, fill=cor,
          width=espessura)
    concha_w, concha_h = w * .2, h * .34
    for cx in (x0 + w * .1, x1 - w * .1 - concha_w):
        d.rounded_rectangle((cx, y0 + h * .48, cx + concha_w, y0 + h * .48 + concha_h),
                            radius=int(concha_w * .4), fill=cor)
    # haste do microfone saindo da concha esquerda
    d.arc((x0 + w * .2, y0 + h * .55, x1 - w * .28, y1 + h * .05), start=90, end=170, fill=cor,
          width=max(2, espessura - 1))
    d.ellipse((x0 + w * .52, y1 - h * .1, x0 + w * .64, y1 + h * .02), fill=cor)


def imagem_logo(tamanho=64, fundo="#111111", cor="white"):
    """Quadrado arredondado preto com headset branco (o logo do painel)."""
    from PIL import Image, ImageDraw
    escala = 4
    t = tamanho * escala
    img = Image.new("RGBA", (t, t), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, t - 1, t - 1), radius=int(t * .24), fill=fundo)
    m = t * .24
    _desenhar_headset(d, (m, m, t - m, t - m), cor, int(t * .06))
    return img.resize((tamanho, tamanho), Image.LANCZOS)


def logo_ctk(tamanho=36):
    img = imagem_logo(128)
    return ctk.CTkImage(light_image=img, dark_image=imagem_logo(128, fundo="#fafafa", cor="#111111"),
                        size=(tamanho, tamanho))


def imagem_bandeja(estado):
    """Ícone perto do relógio: o logo na cor do estado."""
    return imagem_logo(64, fundo=COR_BANDEJA.get(estado, "#111111"))
