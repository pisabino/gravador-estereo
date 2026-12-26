@echo off
setlocal
rem Gera o instalador dist\GravadorEstereo-X.Y.Z.msi (por usuario, sem pedir administrador).
rem Precisa: Windows, Python 3.12 ou 3.13 e o WiX Toolset (4 ou mais novo; o 3 tambem serve).
rem   WiX 4+ (recomendado): instale o .NET SDK 8 e rode: dotnet tool install --global wix --version 5.0.2
rem   WiX 3: instale o WiX Toolset 3.14 (wixtoolset.org)
cd /d "%~dp0"

rem 1) Executavel (mesmo processo do gerar_executavel.bat, sem pausas)
where py >nul 2>nul || (echo Python nao encontrado. Instale o Python 3.12 ou 3.13 em python.org marcando "Add python.exe to PATH". & pause & exit /b 1)
if not exist .venv_build py -m venv .venv_build
call .venv_build\Scripts\activate.bat
python -m pip install --upgrade pip >nul
python -m pip install -r requirements.txt pyinstaller || (echo Falha ao instalar dependencias. & pause & exit /b 1)
python -m PyInstaller --noconfirm --clean --onefile --windowed --name GravadorEstereo --icon icone.ico --add-data "icone.ico;." --collect-submodules g55 --collect-submodules pycaw --hidden-import comtypes.stream --hidden-import pystray._win32 --hidden-import pyaudiowpatch --hidden-import PIL.ImageTk gravador_estereo.py || (echo Falha ao gerar o executavel. & pause & exit /b 1)

rem 2) Versao do programa com tres partes (6.4 vira 6.4.0)
for /f "delims=" %%v in ('python -c "from g55 import VERSAO as v; p=v.split('.'); print('.'.join((p+['0','0'])[:3]))"') do set VERSAO=%%v
echo Versao do instalador: %VERSAO%
set SAIDA=dist\GravadorEstereo-%VERSAO%.msi

rem 3) MSI
where wix >nul 2>nul && goto wix4
if defined WIX if exist "%WIX%bin\candle.exe" goto wix3
echo.
echo WiX nao encontrado. Instale o .NET SDK 8 e rode: dotnet tool install --global wix --version 5.0.2
echo (ou instale o WiX Toolset 3.14). Depois rode este arquivo de novo.
pause & exit /b 1

:wix4
if not exist build mkdir build
copy /y instalador\GravadorEstereo.wxs build\GravadorEstereo.wxs >nul
rem a fonte usa a sintaxe do WiX 3; o WiX 4+ converte uma copia
wix convert build\GravadorEstereo.wxs >nul 2>nul
wix build build\GravadorEstereo.wxs -d Versao=%VERSAO% -d Origem=dist -d Raiz=. -o %SAIDA% || (echo Falha ao gerar o MSI. & pause & exit /b 1)
goto pronto

:wix3
"%WIX%bin\candle.exe" -nologo -dVersao=%VERSAO% -dOrigem=dist -dRaiz=. -out build\ instalador\GravadorEstereo.wxs || (echo Falha ao compilar o instalador. & pause & exit /b 1)
"%WIX%bin\light.exe" -nologo -cultures:pt-BR -out %SAIDA% build\GravadorEstereo.wixobj || (echo Falha ao gerar o MSI. & pause & exit /b 1)

:pronto
echo.
echo Pronto: %SAIDA%
echo Para testar: testar_instalador.bat
explorer dist
pause
rem o explorer devolve 1 mesmo quando abre
exit /b 0
