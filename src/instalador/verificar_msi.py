"""Confere um MSI do Gravador Estéreo sem instalar (Linux, com msitools): regras do Windows Installer para
instalação por usuário (ICE38, ICE43, ICE64, ICE91), atualização entre versões e arquivos empacotados.
Uso: python verificar_msi.py GravadorEstereo-6.4.0.msi [GravadorEstereo-6.4.1.msi]"""
import subprocess
import sys

UPGRADE = "{0C2D5B1E-93A7-4F60-8E1B-7A64D2F9C358}"
PERFIL = {"LocalAppDataFolder", "ProgramMenuFolder", "DesktopFolder", "AppDataFolder", "PersonalFolder"}
falhas = []


def tabela(msi, nome):
    saida = subprocess.run(["msiinfo", "export", msi, nome], capture_output=True, text=True).stdout
    return [linha.split("\t") for linha in saida.splitlines()[3:] if linha.strip()]


def confere(nome, ok, detalhe=""):
    print(("OK    " if ok else "FALHA ") + nome + (f"  ({detalhe})" if detalhe and not ok else ""))
    if not ok:
        falhas.append(nome)


def propriedades(msi):
    return {l[0]: l[1] for l in tabela(msi, "Property")}


def verificar(msi):
    print(f"== {msi}")
    p = propriedades(msi)
    confere("UpgradeCode fixo", p.get("UpgradeCode") == UPGRADE, p.get("UpgradeCode"))
    confere("instalação por usuário (sem ALLUSERS)", "ALLUSERS" not in p, p.get("ALLUSERS"))
    confere("idioma português (1046)", p.get("ProductLanguage") == "1046")
    pais = {l[0]: l[1] for l in tabela(msi, "Directory")}

    def no_perfil(d):
        while d:
            if d in PERFIL:
                return True
            d = pais.get(d)
        return False
    chaves = {l[0]: l for l in tabela(msi, "Registry")}
    remove = {l[3] for l in tabela(msi, "RemoveFile")}
    for comp, _guid, pasta, _attr, _cond, chave in tabela(msi, "Component"):
        if no_perfil(pasta):
            reg = chaves.get(chave)
            confere(f"ICE38 {comp}: chave no HKCU", bool(reg) and reg[1] == "1", chave)
    for d in pais:
        if no_perfil(d) and d not in PERFIL:
            confere(f"ICE64 pasta {d} removida ao desinstalar", d in remove)
    arquivos = {l[2].split("|")[-1] for l in tabela(msi, "File")}
    confere("GravadorEstereo.exe empacotado", "GravadorEstereo.exe" in arquivos, arquivos)
    atalhos = {l[1] for l in tabela(msi, "Shortcut")}
    confere("atalhos no Menu Iniciar e na Área de Trabalho", {"ProgramMenuFolder", "DesktopFolder"} <= atalhos)
    seq = {l[0]: int(l[2]) for l in tabela(msi, "InstallExecuteSequence")}
    confere("procura a versão anterior", "FindRelatedProducts" in seq)
    confere("remove a anterior logo após validar", seq.get("InstallValidate", 0) < seq.get(
        "RemoveExistingProducts", 0) < seq.get("InstallInitialize", 0))
    return p


p1 = verificar(sys.argv[1])
if len(sys.argv) > 2:
    p2 = verificar(sys.argv[2])
    print("== atualização")
    confere("mesmo UpgradeCode", p1["UpgradeCode"] == p2["UpgradeCode"])
    confere("ProductCode diferente", p1["ProductCode"] != p2["ProductCode"])
    v_ant = tuple(int(x) for x in p1["ProductVersion"].split("."))
    linhas = tabela(sys.argv[2], "Upgrade")
    detecta = []
    for code, vmin, vmax, _lang, attr, _rem, prop in linhas:
        dentro = True
        if vmin:
            a = tuple(int(x) for x in vmin.split("."))
            dentro &= v_ant > a or (v_ant == a and int(attr) & 256)
        if vmax:
            b = tuple(int(x) for x in vmax.split("."))
            dentro &= v_ant < b or (v_ant == b and int(attr) & 512)
        if dentro:
            detecta.append(prop)
    confere(f"{p2['ProductVersion']} substitui {p1['ProductVersion']}", detecta == ["WIX_UPGRADE_DETECTED"],
            detecta)
print("\n" + ("TUDO OK" if not falhas else f"{len(falhas)} FALHA(S): " + "; ".join(falhas)))
sys.exit(1 if falhas else 0)
