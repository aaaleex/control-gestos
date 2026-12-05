"""Lee CHANGELOG.md (formato Keep a Changelog).

Uso desde la línea de comandos (lo usa .github/workflows/release.yml para las notas de la
release):

    python scripts/changelog.py 2.0.0            -> imprime las notas de esa versión
    python scripts/changelog.py 2.0.0 --salida notas.md

Termina con error si la versión no tiene sección o la sección está vacía.
"""
import argparse
import re
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
RUTA = RAIZ / "CHANGELOG.md"
SIN_PUBLICAR = "Sin publicar"
SEMVER = re.compile(r"^\d+\.\d+\.\d+(?:-(?:alpha|beta|rc)\.\d+)?$")
# "## [2.0.0] - 2026-12-05"  o  "## [Sin publicar]"
CABECERA = re.compile(r"^## \[(?P<version>[^\]]+)\](?:\s*-\s*(?P<fecha>\d{4}-\d{2}-\d{2}))?\s*$", re.M)


def secciones(texto):
    """{versión: (fecha o None, cuerpo)} en el orden del archivo."""
    resultado = {}
    cabeceras = list(CABECERA.finditer(texto))
    for i, c in enumerate(cabeceras):
        fin = cabeceras[i + 1].start() if i + 1 < len(cabeceras) else len(texto)
        cuerpo = texto[c.end():fin]
        cuerpo = re.split(r"^\[[^\]]+\]:\s", cuerpo, flags=re.M)[0]   # sin los enlaces del final
        resultado[c["version"]] = (c["fecha"], cuerpo.strip())
    return resultado


def notas(version, texto=None):
    """Cuerpo de la sección de esa versión (sin la cabecera), o None si no está o está vacía."""
    texto = RUTA.read_text(encoding="utf-8") if texto is None else texto
    fecha, cuerpo = secciones(texto).get(version, (None, ""))
    return cuerpo or None


def publicar_sin_publicar(version, texto, hoy=None):
    """Convierte «[Sin publicar]» en «[versión] - fecha» y deja otra «[Sin publicar]» vacía
    encima. Devuelve el texto nuevo, o None si no hay nada sin publicar."""
    hoy = hoy or date.today().isoformat()
    _, cuerpo = secciones(texto).get(SIN_PUBLICAR, (None, ""))
    if not cuerpo:
        return None
    cabecera = re.compile(rf"^## \[{re.escape(SIN_PUBLICAR)}\]\s*$", re.M)
    return cabecera.sub(f"## [{SIN_PUBLICAR}]\n\n## [{version}] - {hoy}", texto, count=1)


def main(argumentos=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("version", help="p. ej. 2.0.0 o 2.1.0-beta.1 (sin la v)")
    p.add_argument("--salida", type=Path, help="escribe las notas en este archivo")
    a = p.parse_args(argumentos)
    version = a.version.removeprefix("v")
    texto = notas(version)
    if not texto:
        print(f"CHANGELOG.md no tiene notas para la versión {version}", file=sys.stderr)
        return 1
    if a.salida:
        a.salida.write_text(texto + "\n", encoding="utf-8")
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(texto)
    return 0


if __name__ == "__main__":
    sys.exit(main())
