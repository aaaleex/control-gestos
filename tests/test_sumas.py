"""SHA256SUMS.txt (packaging/construir.py): formato de `sha256sum` y finales de línea LF."""
import hashlib
import importlib.util
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def _construir():
    spec = importlib.util.spec_from_file_location("construir", RAIZ / "packaging" / "construir.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def test_sumas_en_formato_sha256sum_y_con_lf(tmp_path):
    archivos = []
    for nombre, contenido in [("control-gestos-setup-9.9.9.exe", b"instalador"),
                              ("control-gestos-9.9.9-portable.zip", b"zip")]:
        ruta = tmp_path / nombre
        ruta.write_bytes(contenido)
        archivos.append(ruta)
    destino = tmp_path / "SHA256SUMS.txt"

    _construir().escribir_sumas(destino, archivos)

    datos = destino.read_bytes()
    assert b"\r" not in datos, "con CRLF, `sha256sum -c` de Linux no encuentra los archivos"
    assert datos.endswith(b"\n")
    lineas = datos.decode("utf-8").splitlines()
    assert len(lineas) == len(archivos)
    for linea, ruta in zip(lineas, archivos):
        m = re.fullmatch(r"([0-9a-f]{64})  (\S+)", linea)
        assert m, linea
        assert m[2] == ruta.name
        assert m[1] == hashlib.sha256(ruta.read_bytes()).hexdigest()
