"""requirements-build.lock (con hashes) tiene que fijar las mismas versiones que
requirements.txt y requirements-build.txt. Si cambias una versión (o lo hace Dependabot),
regenera el lock en Windows con Python 3.12:

    pip install pip-tools
    pip-compile --generate-hashes --strip-extras --allow-unsafe --no-emit-index-url ^
        --output-file requirements-build.lock requirements-build.txt
"""
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FIJADA = re.compile(r"^([A-Za-z0-9_.\-]+)==([^\s;\\]+)", re.M)


def _fijadas(ruta):
    texto = ruta.read_text(encoding="utf-8")
    return {nombre.lower().replace("_", "-"): version for nombre, version in FIJADA.findall(texto)}


def test_el_lock_fija_las_mismas_versiones():
    lock = _fijadas(RAIZ / "requirements-build.lock")
    for archivo in ("requirements.txt", "requirements-build.txt"):
        for nombre, version in _fijadas(RAIZ / archivo).items():
            assert lock.get(nombre) == version, (
                f"{archivo} pide {nombre}=={version} y el lock tiene {lock.get(nombre)}: regenera el lock "
                "(ver tests/test_dependencias.py)")


def test_todo_el_lock_lleva_hash():
    texto = (RAIZ / "requirements-build.lock").read_text(encoding="utf-8")
    bloques = [b for b in re.split(r"\n(?=[A-Za-z0-9])", texto) if FIJADA.match(b)]
    assert bloques and all("--hash=sha256:" in b for b in bloques)
