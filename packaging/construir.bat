@echo off
rem Construye control-gestos en tu PC: el programa, el ZIP portable y el instalador.
rem Resultado en dist\ (control-gestos-setup-<version>.exe, ...-portable.zip y SHA256SUMS.txt).
rem
rem Necesita:
rem   - el entorno .venv del README con las dependencias de construccion:
rem       .venv\Scripts\python -m pip install -r requirements-build.txt
rem   - Inno Setup 6 para el instalador:  winget install --id JRSoftware.InnoSetup -e
rem     (sin el, usa:  construir.bat --sin-instalador)
rem Los modelos se descargan solos a models\ si faltan.
rem
rem Opciones (se pasan a construir.py): --sin-instalador  --sin-comprobar  --solo-modelos
setlocal
cd /d "%~dp0.."
if not exist ".venv\Scripts\python.exe" (
    echo No encuentro el entorno virtual .venv. Sigue los pasos de instalacion del README.
    exit /b 1
)
".venv\Scripts\python.exe" -c "import PyInstaller" 2>nul
if errorlevel 1 (
    echo Instalando las dependencias de construccion ^(PyInstaller^)...
    ".venv\Scripts\python.exe" -m pip install -r requirements-build.txt || exit /b 1
)
".venv\Scripts\python.exe" packaging\construir.py %*
if errorlevel 1 (
    echo.
    echo La construccion ha fallado. Revisa los mensajes de arriba.
    exit /b 1
)
echo.
echo Listo. Mira la carpeta dist\
endlocal
