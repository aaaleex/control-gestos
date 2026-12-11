# -*- mode: python ; coding: utf-8 -*-
"""Empaquetado de control-gestos con PyInstaller.

No lo lances a mano: usa packaging\\construir.bat (en local) o el workflow de release, que
llaman a packaging/construir.py. Si lo lanzas a mano:

    .venv\\Scripts\\python -m PyInstaller packaging\\control-gestos.spec --noconfirm

Decisiones:
- Modo carpeta (onedir), NO un solo archivo (onefile): Qt (PySide6) y pynput son LGPL v3 y
  la LGPL pide que se puedan sustituir sus bibliotecas. En una carpeta las DLL de Qt quedan a
  la vista (en _internal\\PySide6) y se pueden cambiar; además arranca más rápido.
- Sin consola (console=False): es una app de ventana y bandeja.
- Recursos (iconos, idiomas, QML, shaders, modelo) en las mismas rutas relativas que en el
  código: el código los busca con Path(__file__).parent, que en el .exe apunta a _internal.
- Los datos del usuario NO van aquí: van a %APPDATA%\\control-gestos (ver nucleo/rutas.py).
"""
import re
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, copy_metadata
from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct, StringTable,
                                                 VarFileInfo, VarStruct, VSVersionInfo)

RAIZ = Path(SPECPATH).resolve().parent   # noqa: F821 (SPECPATH lo define PyInstaller)
VERSION = re.search(r'__version__\s*=\s*"([^"]+)"', (RAIZ / "version.py").read_text(encoding="utf-8"))[1]
MODELO = RAIZ / "models" / "gesture_recognizer.task"
SEGMENTADOR = RAIZ / "models" / "selfie_segmenter.tflite"   # opcional (si falta, la app lo descarga)

if not MODELO.exists():
    raise SystemExit(f"Falta {MODELO}: descárgalo antes de empaquetar (ver README, «Instalación»).")

# ---------- Datos (recursos de solo lectura) ----------
datas = [
    (str(RAIZ / "interfaz" / "idiomas" / "*.json"), "interfaz/idiomas"),
    (str(RAIZ / "interfaz" / "tema" / "iconos" / "*"), "interfaz/tema/iconos"),
    (str(RAIZ / "interfaz" / "tema" / "logo" / "*"), "interfaz/tema/logo"),   # de packaging/generar_icono.py
    (str(RAIZ / "interfaz" / "qml" / "*.qml"), "interfaz/qml"),
    (str(RAIZ / "interfaz" / "shaders" / "*.qsb"), "interfaz/shaders"),
    (str(MODELO), "models"),
]
if SEGMENTADOR.exists():
    datas.append((str(SEGMENTADOR), "models"))

# MediaPipe carga libmediapipe.dll con importlib.resources desde mediapipe/tasks/c: tiene que
# quedar en esa misma ruta. Sus .txt/.fbs también se leen como recursos.
binaries = collect_dynamic_libs("mediapipe")
datas += collect_data_files("mediapipe", excludes=["**/__pycache__"])

# «Acerca de» muestra la versión de cada librería con importlib.metadata
for paquete in ("PySide6", "PySideSix-Frameless-Window", "mediapipe", "opencv-contrib-python", "numpy",
                "pynput", "pywin32", "pillow"):
    datas += copy_metadata(paquete)

hiddenimports = [
    # pynput elige su motor (win32) en tiempo de ejecución
    "pynput.keyboard._win32", "pynput.mouse._win32",
    # pywin32: se importan dentro de funciones o con win32com.client.Dispatch
    "win32com.shell.shell", "win32com.shell.shellcon", "pythoncom", "pywintypes", "win32timezone",
    # Captura del escritorio (refracción del cristal) y su COM
    "dxcam", "comtypes", "comtypes.client",
    "mediapipe.tasks.python.vision", "mediapipe.tasks.python.core",
]

# Lo que no usa la app y pesa mucho (PySide6 trae módulos de sobra)
excludes = [
    # (unittest NO: matplotlib -> pyparsing lo importa)
    "tkinter", "pytest", "psutil", "PyInstaller",
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick", "PySide6.QtWebChannel",
    "PySide6.Qt3DCore", "PySide6.Qt3DRender", "PySide6.Qt3DExtras", "PySide6.QtCharts", "PySide6.QtDataVisualization",
    "PySide6.QtGraphs", "PySide6.QtPdf", "PySide6.QtPdfWidgets", "PySide6.QtBluetooth", "PySide6.QtNfc",
    "PySide6.QtPositioning", "PySide6.QtLocation", "PySide6.QtSensors", "PySide6.QtSerialPort", "PySide6.QtSql",
    "PySide6.QtTest", "PySide6.QtDesigner", "PySide6.QtHelp", "PySide6.QtRemoteObjects", "PySide6.QtScxml",
    "PySide6.QtTextToSpeech", "PySide6.QtWebSockets", "PySide6.QtHttpServer",
    # (matplotlib NO: mediapipe.tasks.python.vision lo importa siempre)
    "scipy", "pandas", "IPython", "jax", "jaxlib", "sounddevice",
]

# ---------- Información de versión del .exe (Propiedades → Detalles en Windows) ----------
numeros = tuple(int(n) for n in re.match(r"(\d+)\.(\d+)\.(\d+)", VERSION).groups()) + (0,)
version_exe = VSVersionInfo(
    ffi=FixedFileInfo(filevers=numeros, prodvers=numeros),
    kids=[
        StringFileInfo([StringTable("040A04B0", [
            StringStruct("CompanyName", "Àlex Angulo Valdés"),
            StringStruct("FileDescription", "control-gestos"),
            StringStruct("FileVersion", VERSION),
            StringStruct("InternalName", "control-gestos"),
            StringStruct("LegalCopyright", "© 2026 Àlex Angulo Valdés · Licencia MIT"),
            StringStruct("OriginalFilename", "control-gestos.exe"),
            StringStruct("ProductName", "control-gestos"),
            StringStruct("ProductVersion", VERSION),
        ])]),
        VarFileInfo([VarStruct("Translation", [0x040A, 1200])]),
    ],
)

a = Analysis(  # noqa: F821
    [str(RAIZ / "main.py")],
    pathex=[str(RAIZ)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=excludes,
    noarchive=False,
    optimize=0,   # sin -O: el código usa assert y docstrings
)
pyz = PYZ(a.pure)  # noqa: F821

exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,   # onedir
    name="control-gestos",
    icon=str(RAIZ / "packaging" / "icono.ico"),
    version=version_exe,
    console=False,
    disable_windowed_traceback=False,
    upx=False,   # UPX dispara falsos positivos de antivirus y rompe DLL de Qt
)
coll = COLLECT(  # noqa: F821
    exe,
    a.binaries,
    a.datas,
    upx=False,
    name="control-gestos",
)
