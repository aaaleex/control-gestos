@echo off
rem Arranca control-gestos en segundo plano (sin ventana de consola).
rem Los mensajes quedan en control-gestos.log
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
    echo No encuentro el entorno virtual .venv. Sigue los pasos de instalacion del README.
    pause
    exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" main.py
