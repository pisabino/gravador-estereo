"""Interface leve: Tkinter/ttk (vem com o Python) com tema neutro, cantos arredondados e
cores suaves por estado, claro e escuro.

Como os cantos arredondados ficam leves: cada forma (botão, campo, aba, cartão, chave)
é uma imagem pequena desenhada uma vez com o Pillow e esticada pelo próprio Tk
(imagem em 9 partes: os cantos ficam fixos e o meio estica). Ao trocar o tema, as
mesmas imagens são redesenhadas no lugar, sem recriar nenhum controle.

Integrações nativas do Windows (ctypes, sem dependências):
- nitidez em monitores com escala (SetProcessDpiAwareness);
- barra de título escura e cantos arredondados da janela no Windows 11 (DwmSetWindowAttribute);
- tema do sistema (registro AppsUseLightTheme);
- fonte do sistema (Segoe UI).
"""
import sys
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

WIN = sys.platform.startswith("win")

# paleta neutra (tons de cinza)
CLARO = {
    "fundo": "#f6f6f7", "barra": "#ededef", "cartao": "#ffffff", "campo": "#ffffff", "borda": "#e2e2e6",
    "borda_forte": "#c4c4cb", "texto": "#1c1c1f", "suave": "#5c5c66", "desativado": "#a3a3ab",
    "botao": "#ffffff", "botao_hover": "#f0f0f2", "botao_press": "#e4e4e8",
    "botao_texto": "#1c1c1f", "botao_borda": "#e2e2e6", "botao_borda_hover": "#c4c4cb",
    "primario": "#2a2a2e", "primario_hover": "#404046", "primario_texto": "#fafafa",
    "selecao": "#e4e4e8", "trilho": "#d4d4da",
    "perigo": "#c2253a", "perigo_fundo": "#e5484d", "perigo_hover": "#d63c42",
    "ok": "#1e7a46", "alerta": "#a35c00", "nivel": "#71717a",
}
ESCURO = {
    "fundo": "#19191c", "barra": "#141416", "cartao": "#232327", "campo": "#26262b", "borda": "#34343b",
    "borda_forte": "#4b4b54", "texto": "#f2f2f4", "suave": "#b4b4bd", "desativado": "#90909a",
    # botões com mais contraste: corpo e contorno destacados do fundo, texto branco em seminegrito
    "botao": "#33333a", "botao_hover": "#3d3d46", "botao_press": "#474750",
    "botao_texto": "#ffffff", "botao_borda": "#62626d", "botao_borda_hover": "#7c7c88",
    "primario": "#ececef", "primario_hover": "#ffffff", "primario_texto": "#19191c",
    "selecao": "#3a3a42", "trilho": "#4a4a53",
    "perigo": "#ff9aa2", "perigo_fundo": "#c42b36", "perigo_hover": "#b0232d",  # branco a 5,6:1 e 6,7:1
    "ok": "#7ee2a8", "alerta": "#f5c46b", "nivel": "#c4c4cc",
}
# cores suaves de cada estado: fundo e borda do cartão, texto e ponto
ESTADOS_COR = {
    "pronto": {"claro": ("#eefaf3", "#cdeedb", "#17663b", "#2fb36a"),
               "escuro": ("#15261d", "#21412f", "#8be0ae", "#3ccf7c")},
    "gravando": {"claro": ("#fff1f2", "#fdd5da", "#b4233a", "#ef4058"),
                 "escuro": ("#2c1619", "#4f2229", "#ffa3ae", "#ff5468")},
    "salvando": {"claro": ("#fff8eb", "#f8e1b0", "#93560a", "#eea12c"),
                 "escuro": ("#2a2213", "#4a3a17", "#f6cd7c", "#f3b23e")},
    "pausado": {"claro": ("#eff4fc", "#d3e0f5", "#2d4f8c", "#6d8fd0"),
                "escuro": ("#182132", "#273752", "#a9c3f0", "#7c9ee0")},
}
COR_ESTADO = {"pronto": "ok", "gravando": "perigo", "salvando": "alerta", "pausado": "suave"}
COR_BANDEJA = {"pronto": "#2fb36a", "gravando": "#ef4058", "salvando": "#eea12c", "pausado": "#6d8fd0"}

RAIO = {"botao": 9, "campo": 8, "aba": 8, "grupo": 12, "estado": 16, "barra": 4}

P = dict(CLARO)          # paleta em uso
_escala = 1.0
_janelas = []            # janelas abertas, para trocar o tema de todas
_IMG = {}                # nome -> PhotoImage (redesenhada no lugar ao trocar o tema)
_FORMAS = {}             # nome -> função que desenha a imagem com a paleta atual


# --------------------------------------------------------------- Windows nativo
def ativar_dpi():
    """Texto nítido em monitores com escala (125%, 150%). Chamar antes de criar a janela."""
    if not WIN:
        return
    import ctypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def sistema_escuro():
    """O Windows está no modo escuro para aplicativos?"""
    if not WIN:
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
    except OSError:
        return False


def _moldura(janela, escuro):
    """Barra de título clara ou escura e cantos arredondados (Windows 10 1809+ e 11)."""
    if not WIN:
        return
    try:
        import ctypes
        janela.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(janela.winfo_id()) or janela.winfo_id()
        dwm = ctypes.windll.dwmapi
        valor = ctypes.c_int(1 if escuro else 0)
        for atributo in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (novo e antigo)
            if dwm.DwmSetWindowAttribute(hwnd, atributo, ctypes.byref(valor), ctypes.sizeof(valor)) == 0:
                break
        canto = ctypes.c_int(2)  # DWMWCP_ROUND: cantos arredondados no Windows 11
        dwm.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(canto), ctypes.sizeof(canto))
        ctypes.windll.user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0020)
    except Exception:
        pass


# ----------------------------------------------------------------- medidas
def px(n):
    """Pixels lógicos (96 dpi) -> pixels da tela."""
    return int(round(n * _escala))


# ------------------------------------------------------------------ formas
def _com_margem(img, direita):
    """Espaço entre o indicador (chave, opção) e o texto ao lado."""
    from PIL import Image
    nova = Image.new("RGB", (img.width + direita, img.height), P["fundo"])
    nova.paste(img, (0, 0))
    return nova


def _opaca(img, base=None):
    """Assenta a forma sobre a cor de fundo: imagem sem transparência é copiada direto pelo
    Tk, sem misturar pixel a pixel com o que está atrás (bem mais rápido)."""
    from PIL import Image
    fundo = Image.new("RGB", img.size, base or P["fundo"])
    fundo.paste(img, (0, 0), img)
    return fundo


# Tamanho final de cada forma. O Tk repete (em ladrilhos) o miolo da imagem para preencher o
# controle; com o miolo do tamanho típico do controle, basta um ladrilho e o desenho é rápido.
TAMANHO = {"botao": (240, 48), "campo": (360, 44), "aba": (120, 36), "grupo": (640, 360),
           "estado": (360, 160), "barra": (480, 8), "passos": (480, 4)}


def _nove_partes(pequena, largura, altura, borda):
    """Aumenta a forma mantendo os cantos e esticando bordas e miolo (que são de cor lisa)."""
    from PIL import Image
    w, h = pequena.size
    W, H = max(px(largura), w), max(px(altura), h)
    b = min(borda, (w - 1) // 2, (h - 1) // 2)  # deixa ao menos 1 px de miolo para esticar
    nova = Image.new(pequena.mode, (W, H))
    xs = ((0, b, 0, b), (b, w - b, b, W - b), (w - b, w, W - b, W))
    ys = ((0, b, 0, b), (b, h - b, b, H - b), (h - b, h, H - b, H))
    for x0, x1, X0, X1 in xs:
        for y0, y1, Y0, Y1 in ys:
            if x1 > x0 and y1 > y0 and X1 > X0 and Y1 > Y0:
                nova.paste(pequena.crop((x0, y0, x1, y1)).resize((X1 - X0, Y1 - Y0), Image.NEAREST), (X0, Y0))
    return nova


def _forma(largura, altura, raio, fundo, contorno=None, espessura=1, base=None, tamanho=None):
    """Retângulo arredondado com bordas suaves (desenhado 4x maior e reduzido)."""
    from PIL import Image, ImageDraw
    e = 4
    w, h = px(largura), px(altura)
    img = Image.new("RGBA", (w * e, h * e), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    r = px(raio) * e
    if contorno:
        d.rounded_rectangle((0, 0, w * e - 1, h * e - 1), radius=r, fill=contorno)
        m = max(1, int(round(espessura * _escala))) * e
        d.rounded_rectangle((m, m, w * e - 1 - m, h * e - 1 - m), radius=max(0, r - m), fill=fundo)
    else:
        d.rounded_rectangle((0, 0, w * e - 1, h * e - 1), radius=r, fill=fundo)
    img = _opaca(img.resize((w, h), Image.BOX), base)
    if tamanho:
        img = _nove_partes(img, *TAMANHO[tamanho], px(raio) + 2)
    return img


def _chave(ligada, ativa):
    """Chave liga/desliga (no lugar da caixa de marcar)."""
    from PIL import Image, ImageDraw
    e = 4
    w, h = px(34), px(20)
    img = Image.new("RGBA", (w * e, h * e), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    trilho = (P["primario"] if ligada else P["trilho"]) if ativa else P["selecao"]
    d.rounded_rectangle((0, 0, w * e - 1, h * e - 1), radius=h * e // 2, fill=trilho)
    m = px(3) * e
    r = h * e - 2 * m
    x = w * e - m - r if ligada else m
    bola = P["primario_texto"] if ligada else "#ffffff"
    if not ativa:
        bola = P["fundo"]
    d.ellipse((x, m, x + r, m + r), fill=bola)
    return _com_margem(_opaca(img.resize((w, h), Image.BOX)), px(8))


def _opcao_redonda(marcada, ativa):
    from PIL import Image, ImageDraw
    e = 4
    t = px(18)
    g = t * e
    img = Image.new("RGBA", (g, g), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cor = (P["primario"] if marcada else P["borda_forte"]) if ativa else P["selecao"]
    d.ellipse((0, 0, g - 1, g - 1), fill=cor)
    m = max(1, int(round(1.5 * _escala))) * e
    d.ellipse((m, m, g - 1 - m, g - 1 - m), fill=P["campo"] if ativa else P["fundo"])
    if marcada:
        r = g * .23
        d.ellipse((g / 2 - r, g / 2 - r, g / 2 + r, g / 2 + r), fill=cor)
    return _com_margem(_opaca(img.resize((t, t), Image.BOX)), px(7))


def _definir_formas():
    """Cada forma lê a paleta P na hora de desenhar (por isso o tema troca no lugar)."""
    rb, rc, ra, rg, re = RAIO["botao"], RAIO["campo"], RAIO["aba"], RAIO["grupo"], RAIO["estado"]
    tb = 2 * rb + 6
    f = _FORMAS
    # botão comum
    f["btn"] = lambda: _forma(tb, tb, rb, P["botao"], P["botao_borda"], tamanho="botao")
    f["btn_hover"] = lambda: _forma(tb, tb, rb, P["botao_hover"], P["botao_borda_hover"], tamanho="botao")
    f["btn_press"] = lambda: _forma(tb, tb, rb, P["botao_press"], P["botao_borda_hover"], tamanho="botao")
    f["btn_off"] = lambda: _forma(tb, tb, rb, P["fundo"], P["borda"], tamanho="botao")
    f["btn_foco"] = lambda: _forma(tb, tb, rb, P["botao"], P["suave"], tamanho="botao")
    # botão principal (neutro escuro no claro, claro no escuro) e botão de parar (vermelho suave)
    for nome, normal, hover in (("prim", "primario", "primario_hover"), ("perigo", "perigo_fundo", "perigo_hover")):
        f[nome] = (lambda n=normal: _forma(tb, tb, rb, P[n], tamanho="botao"))
        f[nome + "_hover"] = (lambda h=hover: _forma(tb, tb, rb, P[h], tamanho="botao"))
    f["prim_off"] = lambda: _forma(tb, tb, rb, P["selecao"], tamanho="botao")
    # botão discreto da barra inferior
    f["link"] = lambda: _forma(tb, tb, rb, P["barra"], base=P["barra"], tamanho="botao")
    f["link_hover"] = lambda: _forma(tb, tb, rb, P["botao_hover"], base=P["barra"], tamanho="botao")
    # campos (texto, listas, captura de atalho)
    tc = 2 * rc + 6
    f["campo"] = lambda: _forma(tc, tc, rc, P["campo"], P["borda_forte"], tamanho="campo")
    f["campo_hover"] = lambda: _forma(tc, tc, rc, P["campo"], P["suave"], tamanho="campo")
    f["campo_foco"] = lambda: _forma(tc, tc, rc, P["campo"], P["texto"], 1.5, tamanho="campo")
    f["campo_off"] = lambda: _forma(tc, tc, rc, P["fundo"], P["borda"], tamanho="campo")
    # campo do ticket com lembrete (contorno âmbar)
    f["campo_alerta"] = lambda: _forma(tc, tc, rc, P["campo"], P["alerta"], 1.5, tamanho="campo")
    # medidores ao vivo dentro do cartão "Gravando"
    # botão claro dentro do cartão "gravando" (ações do aviso de som): cantos sobre a cor do cartão
    f["btn_cartao"] = lambda: _forma(tb, tb, rb, P["botao"], P["botao_borda"], base=cor_estado("gravando")[0],
                                     tamanho="botao")
    f["btn_cartao_hover"] = lambda: _forma(tb, tb, rb, P["botao_hover"], P["botao_borda_hover"],
                                           base=cor_estado("gravando")[0], tamanho="botao")
    # medidores do painel de diagnóstico (fora do cartão, sobre o fundo neutro)
    f["med_trilho"] = lambda: _forma(12, 6, 3, P["selecao"], tamanho="barra")
    f["med_barra"] = lambda: _forma(12, 6, 3, cor_estado("pronto")[3], tamanho="barra")
    # indicadores do diagnóstico: pílula apagada ou na cor do nível (normal, instável, erro)
    f["chip_off"] = lambda: _forma(tb, tb, rb, P["fundo"], P["borda"], tamanho="botao")
    for nivel, estado in (("normal", "pronto"), ("instavel", "salvando"), ("erro", "gravando")):
        f["chip_" + nivel] = (lambda est=estado: _forma(tb, tb, rb, *cor_estado(est)[:2], tamanho="botao"))
    # opções lado a lado (chips)
    f["seg"] = lambda: _forma(tb, tb, rb, P["botao"], P["botao_borda"], tamanho="botao")
    f["seg_hover"] = lambda: _forma(tb, tb, rb, P["botao_hover"], P["botao_borda_hover"], tamanho="botao")
    f["seg_sel"] = lambda: _forma(tb, tb, rb, P["primario"], tamanho="botao")
    f["seg_off"] = lambda: _forma(tb, tb, rb, P["fundo"], P["borda"], tamanho="botao")
    f["seg_sel_off"] = lambda: _forma(tb, tb, rb, P["selecao"], tamanho="botao")
    # abas em formato de pílula
    ta = 2 * ra + 6
    f["aba"] = lambda: _forma(ta, ta, ra, P["fundo"], tamanho="aba")
    f["aba_hover"] = lambda: _forma(ta, ta, ra, P["botao_hover"], tamanho="aba")
    f["aba_sel"] = lambda: _forma(ta, ta, ra, P["cartao"], P["borda"], tamanho="aba")
    # grupos (contorno arredondado) e cartões de estado
    tg = 2 * rg + 6
    f["grupo"] = lambda: _forma(tg, tg, rg, P["fundo"], P["borda"], tamanho="grupo")
    te = 2 * re + 6
    for estado in ESTADOS_COR:
        f["est_" + estado] = (lambda est=estado: _forma(te, te, re, *cor_estado(est)[:2], tamanho="estado"))
    # barras de nível e de passos
    f["nivel_trilho"] = lambda: _forma(12, 8, RAIO["barra"], P["campo"], P["borda"], tamanho="barra")
    f["nivel_barra"] = lambda: _forma(12, 8, RAIO["barra"], P["nivel"], tamanho="barra")
    f["passos_trilho"] = lambda: _forma(10, 4, 2, P["selecao"], tamanho="passos")
    f["passos_barra"] = lambda: _forma(10, 4, 2, P["texto"], tamanho="passos")
    # chave e opção redonda
    for lig in (False, True):
        for at in (False, True):
            f[f"chave_{int(lig)}{int(at)}"] = (lambda a=lig, b=at: _chave(a, b))
            f[f"radio_{int(lig)}{int(at)}"] = (lambda a=lig, b=at: _opcao_redonda(a, b))


def cor_estado(estado):
    return ESTADOS_COR[estado]["escuro" if P.get("_escuro") else "claro"]


def _desenhar_formas(root):
    from PIL import ImageTk
    for nome, desenhar in _FORMAS.items():
        img = desenhar()
        if nome in _IMG:
            _IMG[nome].paste(img)
        else:
            _IMG[nome] = ImageTk.PhotoImage(img, master=root)


def _criar_elementos(s):
    """Elementos de imagem (uma vez só) e os layouts que usam cada um."""
    i = _IMG
    rb, rc, ra, rg, re = (px(RAIO[k]) + 2 for k in ("botao", "campo", "aba", "grupo", "estado"))

    def minimo(b):
        # tamanho pedido pelo elemento: só os cantos; o resto vem do texto e do espaçamento
        # padding pequeno: a borda da imagem não vira espaço interno (o espaçamento vem do estilo)
        return {"width": 2 * b + 2, "height": 2 * b + 2, "padding": px(2)}

    def botao(elemento, normal, hover, press, off, foco=None):
        estados = [("disabled", i[off]), ("pressed", i[press]), ("active", i[hover])]
        if foco:
            estados.append(("focus", i[foco]))
        s.element_create(elemento, "image", i[normal], *estados, border=rb, sticky="nswe", **minimo(rb))

    botao("G.Btn.border", "btn", "btn_hover", "btn_press", "btn_off", "btn_foco")
    botao("G.Prim.border", "prim", "prim_hover", "prim_hover", "prim_off")
    botao("G.Perigo.border", "perigo", "perigo_hover", "perigo_hover", "prim_off")
    botao("G.Link.border", "link", "link_hover", "link_hover", "link")
    botao("G.Cartao.border", "btn_cartao", "btn_cartao_hover", "btn_cartao_hover", "btn_cartao")
    for nivel in ("off", "normal", "instavel", "erro"):
        s.element_create(f"G.Chip{nivel}.border", "image", i["chip_" + nivel], border=rb, sticky="nswe",
                         **minimo(rb))
    s.element_create("G.Campo.field", "image", i["campo"], ("disabled", i["campo_off"]), ("focus", i["campo_foco"]),
                     ("active", i["campo_hover"]), border=rc, sticky="nswe", **minimo(rc))
    s.element_create("G.CampoAlerta.field", "image", i["campo_alerta"], ("focus", i["campo_foco"]),
                     border=rc, sticky="nswe", **minimo(rc))
    s.element_create("G.CampoBtn.border", "image", i["campo"], ("pressed", i["campo_foco"]),
                     ("focus", i["campo_foco"]), ("active", i["campo_hover"]), border=rc, sticky="nswe", **minimo(rc))
    s.element_create("G.Seg.border", "image", i["seg"], ("selected", "disabled", i["seg_sel_off"]),
                     ("disabled", i["seg_off"]), ("selected", i["seg_sel"]), ("active", i["seg_hover"]),
                     border=rb, sticky="nswe", **minimo(rb))
    s.element_create("G.Aba.tab", "image", i["aba"], ("selected", i["aba_sel"]), ("active", i["aba_hover"]),
                     border=ra, sticky="nswe", **minimo(ra))
    s.element_create("G.Grupo.bg", "image", i["grupo"], border=rg, sticky="nswe", **minimo(rg))
    for estado in ESTADOS_COR:
        s.element_create(f"G.Est{estado}.bg", "image", i["est_" + estado], border=re, sticky="nswe", **minimo(re))
    bn, bp = px(RAIO["barra"]), px(2)
    s.element_create("G.Nivel.trough", "image", i["nivel_trilho"], border=bn, sticky="nswe", width=2 * bn,
                     height=2 * bn)
    s.element_create("G.Nivel.pbar", "image", i["nivel_barra"], border=bn, sticky="nswe", width=2 * bn,
                     height=2 * bn)
    bm = px(3)
    s.element_create("G.Med.trough", "image", i["med_trilho"], border=bm, sticky="nswe", width=2 * bm,
                     height=2 * bm)
    s.element_create("G.Med.pbar", "image", i["med_barra"], border=bm, sticky="nswe", width=2 * bm,
                     height=2 * bm)
    s.element_create("G.Passos.trough", "image", i["passos_trilho"], border=bp, sticky="nswe", width=2 * bp,
                     height=2 * bp)
    s.element_create("G.Passos.pbar", "image", i["passos_barra"], border=bp, sticky="nswe", width=2 * bp,
                     height=2 * bp)
    s.element_create("G.Chave.indicator", "image", i["chave_01"], ("selected", "disabled", i["chave_10"]),
                     ("disabled", i["chave_00"]), ("selected", i["chave_11"]), sticky="")
    s.element_create("G.Radio.indicator", "image", i["radio_01"], ("selected", "disabled", i["radio_10"]),
                     ("disabled", i["radio_00"]), ("selected", i["radio_11"]), sticky="")

    def layout_botao(estilo, elemento, base="Button"):
        s.layout(estilo, [(elemento, {"sticky": "nswe", "children": [
            (f"{base}.padding", {"sticky": "nswe", "children": [(f"{base}.label", {"sticky": "nswe"})]})]})])

    layout_botao("TButton", "G.Btn.border")
    for st in ("Primario.TButton", "PrimarioGrande.TButton", "CartaoPrim.TButton"):
        layout_botao(st, "G.Prim.border")
    for st in ("Perigo.TButton", "PerigoGrande.TButton"):
        layout_botao(st, "G.Perigo.border")
    layout_botao("Link.TButton", "G.Link.border")
    layout_botao("Cartao.TButton", "G.Cartao.border")
    layout_botao("Acao.TButton", "G.Btn.border")
    layout_botao("AcaoPrim.TButton", "G.Prim.border")
    for nivel in ("off", "normal", "instavel", "erro"):
        layout_botao(f"Chip{nivel}.TLabel", f"G.Chip{nivel}.border", base="Label")
    layout_botao("Campo.TButton", "G.CampoBtn.border")
    layout_botao("Segmento.TRadiobutton", "G.Seg.border", "Radiobutton")
    s.layout("TEntry", [("G.Campo.field", {"sticky": "nswe", "children": [
        ("Entry.padding", {"sticky": "nswe", "children": [("Entry.textarea", {"sticky": "nswe"})]})]})])
    s.layout("Lembrete.TEntry", [("G.CampoAlerta.field", {"sticky": "nswe", "children": [
        ("Entry.padding", {"sticky": "nswe", "children": [("Entry.textarea", {"sticky": "nswe"})]})]})])
    s.layout("Medidor.Horizontal.TProgressbar", [("G.Med.trough", {"sticky": "nswe", "children": [
        ("G.Med.pbar", {"side": "left", "sticky": "ns"})]})])
    s.layout("TCombobox", [("G.Campo.field", {"sticky": "nswe", "children": [
        ("Combobox.downarrow", {"side": "right", "sticky": "ns"}),
        ("Combobox.padding", {"expand": "1", "sticky": "nswe", "children": [
            ("Combobox.textarea", {"sticky": "nswe"})]})]})])
    s.layout("TCheckbutton", [("Checkbutton.padding", {"sticky": "nswe", "children": [
        ("G.Chave.indicator", {"side": "left", "sticky": ""}),
        ("Checkbutton.label", {"side": "left", "sticky": "w"})]})])
    s.layout("TRadiobutton", [("Radiobutton.padding", {"sticky": "nswe", "children": [
        ("G.Radio.indicator", {"side": "left", "sticky": ""}),
        ("Radiobutton.label", {"side": "left", "sticky": "w"})]})])
    s.layout("TNotebook", [("Notebook.client", {"sticky": "nswe"})])
    s.layout("TNotebook.Tab", [("G.Aba.tab", {"sticky": "nswe", "children": [
        ("Notebook.padding", {"side": "top", "sticky": "nswe", "children": [
            ("Notebook.label", {"side": "top", "sticky": ""})]})]})])
    s.layout("Grupo.TFrame", [("G.Grupo.bg", {"sticky": "nswe"})])
    for estado in ESTADOS_COR:
        s.layout(f"Est{estado}.TFrame", [(f"G.Est{estado}.bg", {"sticky": "nswe"})])
    s.layout("Nivel.Horizontal.TProgressbar", [("G.Nivel.trough", {"sticky": "nswe", "children": [
        ("G.Nivel.pbar", {"side": "left", "sticky": "ns"})]})])
    s.layout("Passos.Horizontal.TProgressbar", [("G.Passos.trough", {"sticky": "nswe", "children": [
        ("G.Passos.pbar", {"side": "left", "sticky": "ns"})]})])


# ------------------------------------------------------------------- tema
def iniciar(root, nome_tema):
    """Fontes, formas, estilo e cores. Chamar uma vez, logo depois de criar a janela principal."""
    global _escala
    try:
        _escala = max(1.0, root.winfo_fpixels("1i") / 96.0)
    except tk.TclError:
        _escala = 1.0
    familia = "Segoe UI" if WIN else "DejaVu Sans"
    base = 10 if WIN else 9
    for nome in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont", "TkCaptionFont"):
        try:
            tkfont.nametofont(nome).configure(family=familia, size=base)
        except tk.TclError:
            pass
    semi = "Segoe UI Semibold" if WIN else familia
    root.fontes = {
        "normal": tkfont.Font(root, family=familia, size=base),
        "negrito": tkfont.Font(root, family=semi, size=base, weight="normal" if WIN else "bold"),
        "pequena": tkfont.Font(root, family=familia, size=base - 1),
        "pequena_negrito": tkfont.Font(root, family=semi, size=base - 1, weight="normal" if WIN else "bold"),
        "titulo": tkfont.Font(root, family=semi, size=base + 3, weight="normal" if WIN else "bold"),
        "cronometro": tkfont.Font(root, family="Segoe UI Light" if WIN else familia, size=base + 20),
        "cronometro_p": tkfont.Font(root, family="Segoe UI Light" if WIN else familia, size=base + 9),
        "luz": tkfont.Font(root, family=familia, size=base + 7),
        "ticket": tkfont.Font(root, family=familia, size=base + 4),
        "botao_grande": tkfont.Font(root, family=semi, size=base + 1, weight="normal" if WIN else "bold"),
    }
    estilo = ttk.Style(root)
    estilo.theme_use("clam")
    root.estilo = estilo
    P.update(CLARO)
    _definir_formas()
    registrar(root)
    aplicar(root, nome_tema, primeira=True)


def escuro_para(nome_tema):
    return nome_tema == "escuro" or (nome_tema == "sistema" and sistema_escuro())


def aplicar(root, nome_tema, primeira=False):
    """Aplica (ou troca na hora) o tema claro ou escuro em todas as janelas."""
    escuro = escuro_para(nome_tema)
    P.clear()
    P.update(ESCURO if escuro else CLARO)
    P["_escuro"] = escuro
    _desenhar_formas(root)
    if primeira:
        _criar_elementos(root.estilo)
    _configurar_estilos(root)
    root.option_add("*TCombobox*Listbox.background", P["campo"])
    root.option_add("*TCombobox*Listbox.foreground", P["texto"])
    root.option_add("*TCombobox*Listbox.selectBackground", P["selecao"])
    root.option_add("*TCombobox*Listbox.selectForeground", P["texto"])
    root.option_add("*TCombobox*Listbox.font", root.fontes["normal"])
    root.option_add("*TCombobox*Listbox.borderWidth", 0)
    for janela in list(_janelas):
        try:
            if janela.winfo_exists():
                janela.configure(bg=P["fundo"])
                _moldura(janela, escuro)
            else:
                _janelas.remove(janela)
        except tk.TclError:
            _janelas.remove(janela)
    if hasattr(root, "estado_visual"):
        estilo_estado(root, root.estado_visual)


def registrar(janela):
    janela.configure(bg=P.get("fundo", "#f6f6f7"))
    _janelas.append(janela)
    if "_escuro" in P:
        _moldura(janela, P["_escuro"])


def estilo_estado(root, estado):
    """Cores do cartão de estado da janela principal (fundo suave, texto e ponto)."""
    root.estado_visual = estado
    fundo, _borda, texto, ponto = cor_estado(estado)
    s = root.estilo
    s.configure("Est.TFrame", background=fundo)
    s.configure("E.TLabel", background=fundo, foreground=texto, font=root.fontes["titulo"])
    s.configure("EPonto.TLabel", background=fundo, foreground=ponto, font=root.fontes["titulo"])
    s.configure("ECrono.TLabel", background=fundo, foreground=P["texto"], font=root.fontes["cronometro"])
    s.configure("ECronoP.TLabel", background=fundo, foreground=P["texto"], font=root.fontes["cronometro_p"])
    s.configure("ETextoP.TLabel", background=fundo, foreground=P["suave"], font=root.fontes["pequena"])
    s.configure("ETexto.TLabel", background=fundo, foreground=P["suave"], font=root.fontes["normal"])
    s.configure("EPequeno.TLabel", background=fundo, foreground=texto, font=root.fontes["pequena"])
    s.configure("EMed.TLabel", background=fundo, foreground=P["suave"], font=root.fontes["pequena"])
    s.configure("EAlerta.TLabel", background=fundo, foreground=P["perigo"], font=root.fontes["negrito"])
    s.configure("EAviso.TLabel", background=fundo, foreground=P["alerta"], font=root.fontes["negrito"])
    for st in ("Cartao.TButton", "CartaoPrim.TButton"):
        s.configure(st, background=fundo)
    return f"Est{estado}.TFrame"


def ponto_piscar(root, aceso):
    """Ponto 'ao vivo' durante a gravação: alterna entre a cor cheia e a cor do fundo do cartão."""
    fundo, _b, _t, ponto = cor_estado(getattr(root, "estado_visual", "gravando"))
    root.estilo.configure("EPonto.TLabel", foreground=ponto if aceso else _b)


def _configurar_estilos(root):
    s = root.estilo
    f = root.fontes
    c = P
    s.configure(".", background=c["fundo"], foreground=c["texto"], bordercolor=c["borda"],
                lightcolor=c["fundo"], darkcolor=c["fundo"], troughcolor=c["campo"], focuscolor=c["fundo"],
                selectbackground=c["selecao"], selectforeground=c["texto"], insertcolor=c["texto"],
                fieldbackground=c["campo"], font=f["normal"], relief="flat")
    s.map(".", foreground=[("disabled", c["desativado"])])

    # rótulos
    s.configure("TLabel", background=c["fundo"], foreground=c["texto"])
    s.configure("Suave.TLabel", foreground=c["suave"])
    s.configure("Pequeno.TLabel", foreground=c["suave"], font=f["pequena"])
    s.configure("Negrito.TLabel", font=f["negrito"])
    s.configure("Titulo.TLabel", font=f["titulo"])
    s.configure("Grupo.TLabel", foreground=c["suave"], font=f["negrito"])
    for nome in ("ok", "alerta", "perigo", "suave"):
        s.configure(f"{nome.capitalize()}Cor.TLabel", foreground=c[nome])
    s.configure("Barra.TFrame", background=c["barra"])
    s.configure("Barra.TLabel", background=c["barra"], foreground=c["suave"], font=f["pequena"])
    s.configure("TFrame", background=c["fundo"])
    s.configure("Grupo.TFrame", background=c["fundo"])
    for estado in ESTADOS_COR:
        s.configure(f"Est{estado}.TFrame", background=c["fundo"])
    s.configure("TSeparator", background=c["borda"])

    # botões (a forma vem das imagens; aqui só texto e espaçamento)
    pad = (px(12), px(6))
    # no escuro, texto fino sobre fundo escuro parece mais fino: botões em seminegrito
    escuro = c["fundo"] == ESCURO["fundo"]
    fonte_btn = f["negrito"] if escuro else f["normal"]
    s.configure("TButton", background=c["fundo"], foreground=c["botao_texto"], padding=pad, anchor="center",
                font=fonte_btn)
    s.map("TButton", foreground=[("disabled", c["desativado"])])
    for nome, texto in (("Primario", c["primario_texto"]), ("Perigo", "#ffffff")):
        s.configure(f"{nome}.TButton", background=c["fundo"], foreground=texto, font=f["negrito"], padding=pad)
        s.configure(f"{nome}Grande.TButton", background=c["fundo"], foreground=texto, font=f["botao_grande"],
                    padding=(px(12), px(10)))
        for st in (f"{nome}.TButton", f"{nome}Grande.TButton"):
            s.map(st, foreground=[("disabled", c["desativado"])])
    s.configure("Link.TButton", background=c["barra"], foreground=c["botao_texto"], padding=(px(8), px(3)),
                font=f["pequena_negrito"] if escuro else f["pequena"])
    # painel de diagnóstico: indicadores, mensagem e ações compactas
    for nivel, estado in (("normal", "pronto"), ("instavel", "salvando"), ("erro", "gravando")):
        s.configure(f"Chip{nivel}.TLabel", background=c["fundo"], foreground=cor_estado(estado)[2],
                    font=f["pequena_negrito"], padding=(px(10), px(3)), anchor="center")
    s.configure("Chipoff.TLabel", background=c["fundo"], foreground=c["desativado"], font=f["pequena"],
                padding=(px(10), px(3)), anchor="center")
    for nivel, cor in (("normal", "ok"), ("instavel", "alerta"), ("erro", "perigo"), ("off", "suave")):
        s.configure(f"Diag{nivel}.TLabel", foreground=c[cor], font=f["pequena"])
    s.configure("Med.TLabel", foreground=c["suave"], font=f["pequena"])
    s.configure("Dica.TLabel", background=c["texto"], foreground=c["fundo"], font=f["pequena"],
                padding=(px(8), px(5)))
    s.configure("AlertaNegrito.TLabel", foreground=c["alerta"], font=f["negrito"])
    # semáforo do áudio na janela principal: luz apagada ou acesa na cor do nível
    s.configure("Luzoff.TLabel", foreground=c["borda_forte"], font=f["luz"], padding=(px(1), 0))
    for nivel, estado in (("normal", "pronto"), ("instavel", "salvando"), ("erro", "gravando")):
        s.configure(f"Luz{nivel}.TLabel", foreground=cor_estado(estado)[3], font=f["luz"], padding=(px(1), 0))
    s.configure("Medidor.Horizontal.TProgressbar", background=c["fundo"], thickness=px(6))
    s.configure("Acao.TButton", foreground=c["botao_texto"], font=f["pequena_negrito"], padding=(px(10), px(4)))
    s.configure("AcaoPrim.TButton", foreground=c["primario_texto"], font=f["pequena_negrito"],
                padding=(px(10), px(4)))
    s.configure("Cartao.TButton", foreground=c["botao_texto"], font=f["pequena_negrito"],
                padding=(px(10), px(4)))
    s.configure("CartaoPrim.TButton", foreground=c["primario_texto"], font=f["pequena_negrito"],
                padding=(px(10), px(4)))
    s.configure("Campo.TButton", background=c["fundo"], foreground=c["texto"], font=f["negrito"],
                padding=(px(12), px(6)))

    # chave, opção redonda e chips
    for st in ("TCheckbutton", "TRadiobutton"):
        s.configure(st, background=c["fundo"], foreground=c["texto"], padding=(0, px(3), px(6), px(3)),
                    indicatormargin=0)
        s.map(st, background=[("active", c["fundo"])], foreground=[("disabled", c["desativado"])])
    s.configure("TCheckbutton", padding=(0, px(3), px(6), px(3)))
    s.configure("Segmento.TRadiobutton", background=c["fundo"], foreground=c["botao_texto"],
                padding=(px(12), px(5)), anchor="center", font=fonte_btn)
    s.map("Segmento.TRadiobutton", foreground=[("disabled", "selected", c["suave"]), ("disabled", c["desativado"]),
                                                ("selected", c["primario_texto"])],
          background=[("active", c["fundo"])])

    # campos
    s.configure("TEntry", fieldbackground=c["campo"], foreground=c["texto"], insertcolor=c["texto"],
                padding=(px(10), px(6)), background=c["fundo"])
    s.configure("Ticket.TEntry", padding=(px(12), px(8)))
    s.configure("Lembrete.TEntry", fieldbackground=c["campo"], foreground=c["texto"], insertcolor=c["texto"],
                padding=(px(12), px(8)), background=c["fundo"])
    # lista de gravações
    s.configure("Treeview", background=c["campo"], fieldbackground=c["campo"], foreground=c["texto"],
                bordercolor=c["borda"], lightcolor=c["campo"], darkcolor=c["campo"], rowheight=px(28),
                font=f["normal"])
    s.map("Treeview", background=[("selected", c["selecao"])], foreground=[("selected", c["texto"])])
    s.configure("Treeview.Heading", background=c["fundo"], foreground=c["suave"], bordercolor=c["borda"],
                lightcolor=c["fundo"], darkcolor=c["fundo"], font=f["negrito"], padding=(px(6), px(4)),
                relief="flat")
    s.map("Treeview.Heading", background=[("active", c["botao_hover"])])
    s.configure("TCombobox", fieldbackground=c["campo"], background=c["campo"], foreground=c["texto"],
                arrowcolor=c["suave"], bordercolor=c["campo"], lightcolor=c["campo"], darkcolor=c["campo"],
                padding=(px(10), px(5)), arrowsize=px(12))
    s.map("TCombobox", fieldbackground=[("readonly", c["campo"]), ("disabled", c["fundo"])],
          background=[("disabled", c["fundo"]), ("active", c["campo"])],
          bordercolor=[("disabled", c["fundo"])], lightcolor=[("disabled", c["fundo"])],
          darkcolor=[("disabled", c["fundo"])],
          foreground=[("disabled", c["desativado"])], selectbackground=[("readonly", c["campo"])],
          selectforeground=[("readonly", c["texto"])], arrowcolor=[("disabled", c["desativado"])])

    # abas em pílula
    s.configure("TNotebook", background=c["fundo"], bordercolor=c["fundo"], lightcolor=c["fundo"],
                darkcolor=c["fundo"], tabmargins=(0, 0, 0, px(8)))
    s.configure("TNotebook.Tab", background=c["fundo"], foreground=c["suave"], padding=(px(10), px(5)))
    s.map("TNotebook.Tab", foreground=[("selected", c["texto"])], font=[("selected", f["negrito"])])

    s.configure("Nivel.Horizontal.TProgressbar", background=c["fundo"], thickness=px(8))
    s.configure("Passos.Horizontal.TProgressbar", background=c["fundo"], thickness=px(4))
    s.configure("Vertical.TScrollbar", background=c["botao"], troughcolor=c["fundo"], bordercolor=c["fundo"],
                arrowcolor=c["suave"], lightcolor=c["botao"], darkcolor=c["botao"])


# ------------------------------------------------------------- componentes
def janela(master, titulo, largura, altura, topo=None):
    """Janela secundária já no tema, centralizada sobre a principal.

    Fica sempre acima da janela que a abriu (janela dona), inclusive quando a principal está em
    "Manter na frente". topo=True: também acima dos outros programas (perguntas que pedem atenção);
    None: acompanha a principal (na frente dos outros programas só se a principal estiver)."""
    w = tk.Toplevel(master)
    w.withdraw()
    w.title(titulo)
    w.resizable(False, False)
    dono = master.winfo_toplevel()
    try:
        # com a principal escondida na bandeja, a janela dona esconderia a pergunta junto
        if dono.winfo_viewable():
            w.transient(dono)
        principal_na_frente = bool(int(master._root().attributes("-topmost")))
    except (tk.TclError, ValueError):
        principal_na_frente = False
    if topo or principal_na_frente:
        w.attributes("-topmost", True)
    try:
        if master.winfo_viewable():
            x = master.winfo_rootx() + (master.winfo_width() - px(largura)) // 2
            y = master.winfo_rooty() + px(60)
        else:
            x = (master.winfo_screenwidth() - px(largura)) // 2
            y = (master.winfo_screenheight() - px(altura)) // 3
    except tk.TclError:
        x = y = 100
    w.geometry(f"{px(largura)}x{px(altura)}+{max(0, x)}+{max(0, y)}")
    icone = getattr(master, "icone_path", None)
    if WIN and icone:
        try:
            w.iconbitmap(icone)
        except tk.TclError:
            pass
    registrar(w)
    w.deiconify()
    return w


def grupo(pai, titulo=None, padding=(12, 8, 12, 10), espaco=12):
    """Título discreto + quadro de contorno arredondado (já posicionado). Devolve o quadro."""
    if titulo:
        ttk.Label(pai, text=titulo, style="Grupo.TLabel").pack(anchor="w", padx=px(2), pady=(0, px(4)))
    g = ttk.Frame(pai, style="Grupo.TFrame", padding=tuple(px(v) for v in padding))
    g.pack(fill="x", pady=(0, px(espaco)))
    return g


def combo(pai, variavel, valores, largura=16, comando=None):
    cb = ttk.Combobox(pai, textvariable=variavel, values=list(valores), state="readonly", width=largura)
    if comando:
        cb.bind("<<ComboboxSelected>>", lambda e: comando())
    return cb


def segmentos(pai, variavel, valores, comando=None):
    """Opções lado a lado (chips); devolve o quadro (com .botoes para ligar ou desligar)."""
    q = ttk.Frame(pai)
    q.botoes = []
    for i, v in enumerate(valores):
        b = ttk.Radiobutton(q, text=v, value=v, variable=variavel, style="Segmento.TRadiobutton",
                            command=(lambda: comando()) if comando else None)
        b.grid(row=0, column=i, padx=(0 if i == 0 else px(6), 0), sticky="ew")
        q.botoes.append(b)
    return q


def ativar(widget, ligado):
    """Liga ou desliga um controle (ou todos os botões de um quadro de segmentos)."""
    alvos = getattr(widget, "botoes", None) or [widget]
    for w in alvos:
        try:
            if isinstance(w, ttk.Combobox):
                w.configure(state="readonly" if ligado else "disabled")
            else:
                w.state(["!disabled"] if ligado else ["disabled"])
        except tk.TclError:
            pass


def dica(pai, texto, largura=480, **kw):
    return ttk.Label(pai, text=texto, style="Pequeno.TLabel", wraplength=px(largura), justify="left", **kw)


# ------------------------------------------------------------------ ícones
COR_ALERTA_BANDEJA = {"instavel": "#f5b031", "erro": "#ff3b30"}


def imagem_bandeja(estado, alerta=None):
    """Ícone perto do relógio: quadrado arredondado cinza-escuro com um ponto na cor do estado. Com
    `alerta` ("instavel" ou "erro"), um selo âmbar ou vermelho no canto: o semáforo, com a janela fechada."""
    from PIL import Image, ImageDraw
    t = 256
    img = Image.new("RGBA", (t, t), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((8, 8, t - 8, t - 8), radius=64, fill="#2a2a2e")
    m = 76
    d.ellipse((m, m, t - m, t - m), fill=COR_BANDEJA.get(estado, "#a1a1aa"))
    if alerta in COR_ALERTA_BANDEJA:
        d.ellipse((140, 0, 256, 116), fill="#ffffff")
        d.ellipse((152, 12, 244, 104), fill=COR_ALERTA_BANDEJA[alerta])
        d.rounded_rectangle((190, 30, 206, 72), radius=6, fill="#ffffff")   # "!"
        d.ellipse((190, 78, 206, 94), fill="#ffffff")
    return img.resize((64, 64), Image.BOX)


class DicaFlutuante:
    """Dica ao parar o mouse sobre um ou mais controles; o texto vem de uma função (sempre atual)."""

    def __init__(self, widgets, texto):
        self.texto = texto
        self.janela = None
        self._agendado = None
        for w in widgets:
            w.bind("<Enter>", self._entrar, add="+")
            w.bind("<Leave>", self._sair, add="+")
            w.bind("<ButtonPress>", self._sair, add="+")
        self.w = widgets[0]

    def _entrar(self, evento):
        self._cancelar()
        self._agendado = self.w.after(400, lambda: self._mostrar(evento.widget))

    def _mostrar(self, w):
        texto = self.texto()
        if not texto:
            return
        self.janela = tk.Toplevel(w)
        self.janela.overrideredirect(True)
        self.janela.attributes("-topmost", True)
        ttk.Label(self.janela, text=texto, style="Dica.TLabel", wraplength=px(260), justify="left").pack()
        x = w.winfo_rootx()
        y = w.winfo_rooty() + w.winfo_height() + px(4)
        self.janela.geometry(f"+{x}+{y}")

    def _cancelar(self):
        if self._agendado:
            self.w.after_cancel(self._agendado)
            self._agendado = None
        if self.janela is not None:
            self.janela.destroy()
            self.janela = None

    def _sair(self, _evento=None):
        self._cancelar()
