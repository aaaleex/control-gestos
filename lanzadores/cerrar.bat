@echo off
rem Cierra control-gestos del todo, aunque no responda o no se vea su ventana.
cd /d "%~dp0.."
if not exist ".venv\Scripts\python.exe" (
    echo No encuentro el entorno virtual .venv. Sigue los pasos de instalacion del README.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" sistema\cerrar.py
rem Espera 3 segundos para que se pueda leer el mensaje
ping -n 4 127.0.0.1 >nul
