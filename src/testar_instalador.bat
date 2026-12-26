@echo off
rem Testa o instalador mais recente de dist\: instala, confere, abre o programa, desinstala e confere.
rem Para deixar instalado no fim: testar_instalador.bat -ManterInstalado
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File instalador\testar_instalador.ps1 %*
pause
