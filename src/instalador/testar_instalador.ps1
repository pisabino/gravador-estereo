# Teste do instalador do Gravador Estereo no Windows: instala sem perguntas, confere, desinstala e confere de novo.
# Uso: powershell -ExecutionPolicy Bypass -File instalador\testar_instalador.ps1 [-Msi caminho] [-ManterInstalado]
param([string]$Msi = "", [switch]$ManterInstalado)

$ErrorActionPreference = "Stop"
$raiz = Split-Path -Parent $PSScriptRoot
if (-not $Msi) {
    $Msi = Get-ChildItem (Join-Path $raiz "dist") -Filter "GravadorEstereo-*.msi" |
        Sort-Object LastWriteTime -Descending | Select-Object -First 1 -ExpandProperty FullName
}
if (-not $Msi -or -not (Test-Path $Msi)) { Write-Host "MSI nao encontrado. Rode gerar_instalador.bat antes."; exit 1 }

$nome = "Gravador Est$([char]0xE9)reo"
$pasta = Join-Path $env:LOCALAPPDATA "Programs\GravadorEstereo"
$exe = Join-Path $pasta "GravadorEstereo.exe"
$menu = Join-Path ([Environment]::GetFolderPath("Programs")) "$nome.lnk"
$desktop = Join-Path ([Environment]::GetFolderPath("Desktop")) "$nome.lnk"
$chave = "HKCU:\Software\GravadorEstereo"
$dados = Join-Path $env:APPDATA "GravadorEstereo"
$log = Join-Path $env:TEMP "GravadorEstereo_teste_msi.log"
$falhas = 0

function Confere($nome, $ok) {
    if ($ok) { Write-Host "OK     $nome" -ForegroundColor Green }
    else { Write-Host "FALHA  $nome" -ForegroundColor Red; $script:falhas++ }
}
function Instalado {
    # sessao elevada (como no GitHub Actions): o registro pode ficar em HKLM, mesmo por usuario
    Get-ChildItem "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall",
        "HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall",
        "HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall" -ErrorAction SilentlyContinue |
        Get-ItemProperty | Where-Object { $_.DisplayName -eq $nome }
}

Write-Host "Instalador: $Msi"
Get-Process GravadorEstereo -ErrorAction SilentlyContinue | Stop-Process -Force
$dadosAntes = Test-Path $dados

Write-Host "`n== Instalacao (sem perguntas, sem administrador)"
$p = Start-Process msiexec.exe -ArgumentList "/i `"$Msi`" /qn /l*v `"$log`"" -Wait -PassThru
Confere "msiexec terminou sem erro (codigo $($p.ExitCode))" ($p.ExitCode -eq 0)
Confere "programa em $pasta" (Test-Path $exe)
Confere "atalho no Menu Iniciar" (Test-Path $menu)
Confere "atalho na Area de Trabalho" (Test-Path $desktop)
Confere "registro do instalador (HKCU)" (Test-Path $chave)
$ent = Instalado
Confere "aparece em Aplicativos instalados" ($null -ne $ent)
if ($ent) { Write-Host "       versao $($ent.DisplayVersion), editor $($ent.Publisher)" }
Confere "nao pediu administrador (instalacao por usuario)" ((Get-Content $log -Raw) -notmatch "ALLUSERS = 1")

Write-Host "`n== O programa abre"
$proc = Start-Process $exe -PassThru
Start-Sleep -Seconds 6
Confere "GravadorEstereo.exe em execucao" (-not $proc.HasExited)
if (-not $proc.HasExited) { Stop-Process -Id $proc.Id -Force }

if ($ManterInstalado) { Write-Host "`nMantido instalado (-ManterInstalado)."; exit $falhas }

Write-Host "`n== Desinstalacao"
$p = Start-Process msiexec.exe -ArgumentList "/x `"$Msi`" /qn" -Wait -PassThru
Confere "msiexec terminou sem erro (codigo $($p.ExitCode))" ($p.ExitCode -eq 0)
Confere "pasta do programa removida" (-not (Test-Path $pasta))
Confere "atalhos removidos" (-not (Test-Path $menu) -and -not (Test-Path $desktop))
Confere "saiu de Aplicativos instalados" ($null -eq (Instalado))
if ($dadosAntes) { Confere "configuracao do usuario mantida ($dados)" (Test-Path $dados) }

Write-Host ""
if ($falhas -eq 0) { Write-Host "TUDO OK" -ForegroundColor Green } else { Write-Host "$falhas FALHA(S). Log: $log" -ForegroundColor Red }
exit $falhas
