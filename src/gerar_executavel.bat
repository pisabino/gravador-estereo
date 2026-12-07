@echo off
rem Gera o GravadorEstereo.exe. Rode uma vez, em qualquer Windows com Python 3.12 ou 3.13.
cd /d "%~dp0"
where py >nul 2>nul || (echo Python nao encontrado. Instale o Python 3.12 ou 3.13 em python.org marcando "Add python.exe to PATH". & pause & exit /b 1)
if not exist .venv_build py -m venv .venv_build
call .venv_build\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller || (echo Falha ao instalar dependencias. & pause & exit /b 1)
python -m PyInstaller --noconfirm --clean --onefile --windowed --name GravadorEstereo --icon icone.ico --add-data "icone.ico;." --collect-data customtkinter --collect-submodules g55 --collect-submodules pycaw --hidden-import comtypes.stream --hidden-import pystray._win32 --hidden-import pyaudiowpatch gravador_estereo.py || (echo Falha ao gerar o executavel. & pause & exit /b 1)
echo.
echo Pronto: dist\GravadorEstereo.exe
explorer dist
pause
