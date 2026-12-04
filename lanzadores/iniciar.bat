@echo off
rem Abre control-gestos (sin ventana de consola).
rem Si ya estaba abierto en la bandeja, simplemente muestra su ventana.
rem Los mensajes quedan en datos\control-gestos.log
rem (este archivo esta en lanzadores\: se sube a la carpeta del proyecto)
cd /d "%~dp0.."
if not exist ".venv\Scripts\pythonw.exe" (
    echo No encuentro el entorno virtual .venv. Sigue los pasos de instalacion del README.
    pause
    exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" main.py
