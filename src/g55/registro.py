"""Registro das gravações (registro_gravacoes.csv), correção de ticket e prazo de guarda (LGPD).

O CSV fica na pasta das gravações: separador ';', UTF-8 com BOM (abre direto no Excel).
Toda escrita passa por uma trava e por um arquivo temporário trocado no fim, para que
duas gravações salvas ao mesmo tempo não se atrapalhem.
"""
import csv
import datetime
import hashlib
import os
import re
import threading

NOME_CSV = "registro_gravacoes.csv"
COLUNAS = ["Ticket", "Data", "Início", "Fim", "Duração", "Usuário", "Início da gravação", "Arquivo",
           "Observações", "SHA-256"]
_TRAVA = threading.Lock()


class RegistroOcupado(Exception):
    """O CSV está aberto em outro programa (por exemplo, no Excel)."""


def caminho_csv(cfg):
    return os.path.join(cfg["pasta"], NOME_CSV)


def hash_arquivo(caminho):
    """Impressão digital SHA-256: mostra que o arquivo não foi alterado depois de salvo."""
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


# ------------------------------------------------------------------ leitura e escrita
def ler(cfg):
    """Linhas do CSV como dicionários (colunas atuais; as que faltam vêm vazias)."""
    caminho = caminho_csv(cfg)
    if not os.path.exists(caminho):
        return []
    with open(caminho, newline="", encoding="utf-8-sig") as f:
        linhas = list(csv.reader(f, delimiter=";"))
    if not linhas:
        return []
    cab = linhas[0]
    return [{c: (l[cab.index(c)] if c in cab and cab.index(c) < len(l) else "") for c in COLUNAS}
            for l in linhas[1:] if any(l)]


def _gravar_tudo(cfg, linhas):
    caminho = caminho_csv(cfg)
    tmp = caminho + ".tmp"
    with open(tmp, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(COLUNAS)
        for l in linhas:
            w.writerow([l.get(c, "") for c in COLUNAS])
    try:
        os.replace(tmp, caminho)
    except PermissionError as e:
        os.remove(tmp)
        raise RegistroOcupado("O registro está aberto em outro programa. Feche o Excel e tente de novo.") from e


def acrescentar(cfg, linha):
    """Acrescenta uma gravação. Converte o CSV antigo (sem SHA-256) na primeira vez."""
    with _TRAVA:
        caminho = caminho_csv(cfg)
        os.makedirs(cfg["pasta"], exist_ok=True)
        if os.path.exists(caminho):
            with open(caminho, newline="", encoding="utf-8-sig") as f:
                cab = next(csv.reader(f, delimiter=";"), [])
            if cab != COLUNAS:  # versão antiga: reescreve com as colunas novas
                _gravar_tudo(cfg, ler(cfg) + [linha])
                return
        novo = not os.path.exists(caminho)
        try:
            with open(caminho, "a", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f, delimiter=";")
                if novo:
                    w.writerow(COLUNAS)
                w.writerow([linha.get(c, "") for c in COLUNAS])
        except PermissionError as e:
            raise RegistroOcupado("O registro está aberto em outro programa. Feche o Excel e tente de novo.") from e


def atualizar(cfg, arquivo_rel, mudancas, nota=""):
    """Altera a linha da gravação `arquivo_rel` (caminho relativo à pasta). Retorna True se achou."""
    with _TRAVA:
        linhas = ler(cfg)
        achou = False
        for l in linhas:
            if os.path.normcase(l["Arquivo"]) == os.path.normcase(arquivo_rel):
                l.update(mudancas)
                if nota:
                    l["Observações"] = (l["Observações"] + " " + nota).strip()
                achou = True
        if achou:
            _gravar_tudo(cfg, linhas)
        return achou


def relativo(cfg, caminho):
    return os.path.relpath(caminho, cfg["pasta"])


def inicio_da_linha(linha):
    try:
        return datetime.datetime.strptime(f"{linha['Data']} {linha['Início']}", "%d/%m/%Y %H:%M:%S")
    except ValueError:
        return None


# ------------------------------------------------------------------ consulta
def do_periodo(cfg, dias=1, usuario=None, hoje=None):
    """Gravações dos últimos `dias` (1 = só hoje), mais recentes primeiro."""
    hoje = hoje or datetime.date.today()
    desde = hoje - datetime.timedelta(days=dias - 1)
    usuario = usuario if usuario is not None else os.environ.get("USERNAME", "")
    saida = []
    for l in ler(cfg):
        ini = inicio_da_linha(l)
        if ini is None or not (desde <= ini.date() <= hoje):
            continue
        if usuario and l["Usuário"] and l["Usuário"] != usuario:
            continue
        l["_inicio"] = ini
        l["_caminho"] = os.path.join(cfg["pasta"], l["Arquivo"]) if l["Arquivo"] else ""
        saida.append(l)
    saida.sort(key=lambda x: x["_inicio"], reverse=True)
    return saida


def segundos(duracao):
    partes = [int(p) for p in (duracao or "0").split(":") if p.isdigit()]
    total = 0
    for p in partes:
        total = total * 60 + p
    return total


# ------------------------------------------------------------------ correção de ticket
def motivo_erro(e):
    """Erro de arquivo em palavras simples (o mais comum: o MP3 aberto no player)."""
    if isinstance(e, PermissionError) or getattr(e, "winerror", None) in (5, 32, 33):
        return "o arquivo está aberto em outro programa (por exemplo, no player). Feche e tente de novo."
    if isinstance(e, FileNotFoundError):
        return "o arquivo não está mais na pasta."
    return str(e)


def corrigir_ticket(cfg, caminho, novo_ticket):
    """Troca o ticket de uma gravação já salva: renomeia o MP3, ajusta as etiquetas do arquivo e
    a linha do CSV (com o ticket antigo nas observações). Retorna o caminho novo."""
    from . import audio
    novo_ticket = audio.limpar_ticket(novo_ticket)
    rel = relativo(cfg, caminho)
    linha = next((l for l in ler(cfg) if os.path.normcase(l["Arquivo"]) == os.path.normcase(rel)), None)
    if linha is None:
        raise ValueError("Gravação não encontrada no registro.")
    antigo = linha["Ticket"]
    if antigo == novo_ticket:
        return caminho
    inicio = inicio_da_linha(linha) or datetime.datetime.fromtimestamp(os.path.getmtime(caminho))
    _pasta, nome = audio.nome_amigavel(inicio, novo_ticket)
    destino = audio.caminho_livre(os.path.dirname(caminho), nome)
    os.replace(caminho, destino)
    _ajustar_etiquetas(destino, novo_ticket, inicio)
    agora = datetime.datetime.now()
    atualizar(cfg, rel, {"Ticket": novo_ticket, "Arquivo": relativo(cfg, destino),
                         "SHA-256": hash_arquivo(destino)},
              nota=f"Ticket corrigido em {agora:%d/%m/%Y %H:%M} (antes: {antigo or 'sem ticket'}).")
    return destino


def _ajustar_etiquetas(caminho, ticket, inicio):
    try:
        from mutagen.id3 import COMM, ID3, TIT2, TPE1
        tags = ID3(caminho)
        rotulo = f"Ticket {ticket}" if ticket else "Sem ticket"
        tags.setall("TIT2", [TIT2(encoding=3, text=f"{rotulo} - {inicio:%d/%m/%Y %H:%M}")])
        tags.setall("TPE1", [TPE1(encoding=3, text=rotulo)])
        comentarios = tags.getall("COMM")
        if comentarios:
            texto = str(comentarios[0].text[0])
            alvo = f"do ticket {ticket}" if ticket else "da ligação sem ticket informado"
            texto = re.sub(r"d[oa] (ticket \d+|ligação sem ticket informado)", alvo, texto, count=1)
            tags.setall("COMM", [COMM(encoding=3, lang="por", desc="", text=texto)])
        tags.save(caminho)
    except Exception:
        pass  # sem etiquetas o áudio continua válido


# ------------------------------------------------------------------ prazo de guarda (LGPD)
_PASTA_MES = re.compile(r"^(\d{4})-(\d{2})\b")
_ARQUIVO = re.compile(r"^(\d{2})-(\d{2}) (\d{2})h(\d{2})")


def data_da_gravacao(caminho):
    """Data da gravação pelo nome ('2026-12 Dezembro\\03-12 15h30 - ...'); senão, pela data do arquivo."""
    pasta = os.path.basename(os.path.dirname(caminho))
    m_p, m_a = _PASTA_MES.match(pasta), _ARQUIVO.match(os.path.basename(caminho))
    if m_p and m_a:
        try:
            return datetime.date(int(m_p.group(1)), int(m_a.group(2)), int(m_a.group(1)))
        except ValueError:
            pass
    return datetime.date.fromtimestamp(os.path.getmtime(caminho))


def vencidas(cfg, dias=None, hoje=None):
    """MP3 com mais de `dias` dias. Retorna [(caminho, data, bytes)], mais antigas primeiro."""
    dias = dias or cfg.get("retencao_dias", 90)
    hoje = hoje or datetime.date.today()
    limite = hoje - datetime.timedelta(days=dias)
    raiz = cfg["pasta"]
    saida = []
    if not os.path.isdir(raiz):
        return saida
    for pasta, _subs, arquivos in os.walk(raiz):
        for nome in arquivos:
            if not nome.lower().endswith(".mp3"):
                continue
            caminho = os.path.join(pasta, nome)
            try:
                data = data_da_gravacao(caminho)
                if data < limite:
                    saida.append((caminho, data, os.path.getsize(caminho)))
            except OSError:
                continue
    saida.sort(key=lambda x: x[1])
    return saida


def excluir(cfg, lista, dias=None, nota=None):
    """Exclui de vez (sem passar pela Lixeira) e anota no CSV. Retorna (excluidas, bytes, erros).
    `lista`: (caminho, data, tamanho). `nota`: texto da anotação (padrão: prazo de guarda)."""
    dias = dias or cfg.get("retencao_dias", 90)
    hoje = datetime.date.today()
    feitas, total, erros, rels = 0, 0, [], []
    for caminho, _data, tamanho in lista:
        try:
            os.remove(caminho)
            feitas += 1
            total += tamanho
            rels.append(os.path.normcase(relativo(cfg, caminho)))
        except OSError as e:
            erros.append(f"{os.path.basename(caminho)}: {motivo_erro(e)}")
    if rels:
        nota = nota or f"Áudio excluído em {hoje:%d/%m/%Y} (prazo de guarda de {dias} dias)."
        with _TRAVA:
            linhas = ler(cfg)
            for l in linhas:
                if os.path.normcase(l["Arquivo"]) in rels:
                    l["Observações"] = (l["Observações"] + " " + nota).strip()
            try:
                _gravar_tudo(cfg, linhas)
            except RegistroOcupado as e:
                erros.append(str(e))
    # pastas de mês que ficaram vazias
    for pasta, subs, arquivos in os.walk(cfg["pasta"], topdown=False):
        if pasta != cfg["pasta"] and not subs and not arquivos and _PASTA_MES.match(os.path.basename(pasta)):
            try:
                os.rmdir(pasta)
            except OSError:
                pass
    return feitas, total, erros


def tamanho_legivel(n):
    if n >= 1 << 30:
        return f"{n / (1 << 30):.1f} GB".replace(".", ",")
    if n >= 1 << 20:
        return f"{n / (1 << 20):.0f} MB"
    return f"{max(1, n // 1024)} KB"


# ------------------------------------------------------------------ ticket na área de transferência
def extrair_ticket(texto):
    """Número de ticket num texto copiado: '12345', '#12345', 'Ticket 12345' ou o link do sistema de tickets
    ('.../Ticket/Edit/12345'). Retorna None se não parecer um ticket."""
    t = (texto or "").strip()
    if not t or len(t) > 300:
        return None
    m = re.fullmatch(r"#?\s*(\d{4,8})", t)
    if m:
        return m.group(1)
    m = re.search(r"(?i)ticket\D{0,12}?(\d{4,8})\b", t)
    return m.group(1) if m else None
