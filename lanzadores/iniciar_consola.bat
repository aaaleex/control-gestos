@echo off
rem Arranca control-gestos con consola visible, util para ver mensajes y errores.
cd /d "%~dp0.."
if not exist ".venv\Scripts\python.exe" (
    echo No encuentro el entorno virtual .venv. Sigue los pasos de instalacion del README.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" main.py
pause
