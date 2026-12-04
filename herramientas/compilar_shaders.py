"""Compila los shaders de interfaz/shaders (.frag y .vert) a .qsb con la herramienta qsb de
PySide6, para Direct3D (HLSL), OpenGL (GLSL) y Metal. Los .qsb se suben al repositorio: solo
hace falta volver a compilar si cambias un shader.

    python -m herramientas.compilar_shaders
"""
import subprocess
import sys
from pathlib import Path

import PySide6

CARPETA = Path(__file__).resolve().parent.parent / "interfaz" / "shaders"


def qsb():
    for nombre in ("qsb.exe", "qsb"):
        ruta = Path(PySide6.__file__).parent / nombre
        if ruta.exists():
            return str(ruta)
    return "pyside6-qsb"


def compilar():
    ok = True
    for fuente in sorted(list(CARPETA.glob("*.frag")) + list(CARPETA.glob("*.vert"))):
        destino = fuente.with_name(fuente.name + ".qsb")
        r = subprocess.run([qsb(), "--glsl", "100 es,120,150", "--hlsl", "50", "--msl", "12",
                            "-o", str(destino), str(fuente)], capture_output=True, text=True)
        print(("ok    " if r.returncode == 0 else "ERROR ") + fuente.name, r.stderr.strip())
        ok &= r.returncode == 0
    return ok


if __name__ == "__main__":
    sys.exit(0 if compilar() else 1)
