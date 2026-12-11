"""Genera web/versiones.json con todas las versiones publicadas en GitHub Releases.

Lo ejecuta el job «actualizar-web» de .github/workflows/release.yml después de cada release.
La web (sección #instalar) lee este archivo del mismo dominio, sin llamar a GitHub, y la app
lo consulta para «Buscar actualizaciones» (solo si el usuario lo pide).

    python scripts/generar_versiones.py                 escribe web/versiones.json
    python scripts/generar_versiones.py --salida x.json
    python scripts/generar_versiones.py --desde releases.json   (pruebas: sin llamar a GitHub)

Usa la API de GitHub (con GH_TOKEN o GITHUB_TOKEN si están definidos; sin token también
funciona para un repositorio público, con un límite de 60 peticiones por hora).

Formato (sin marcas de tiempo de generación: si no cambia ninguna release, el archivo no cambia
y no se hace ningún commit):
{
  "proyecto": "control-gestos",
  "releases": "https://github.com/aaaleex/control-gestos/releases",
  "versiones": [              <- de la más nueva a la más antigua
    {"version": "2.0.0", "fecha": "2026-12-05", "canal": "estable" | "beta",
     "notas": "texto plano", "url": "página de la release",
     "archivos": [{"nombre", "tipo": "instalador" | "portable" | "otro", "url", "tamano", "sha256"}]}
  ]
}
"""
import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
REPO = os.environ.get("GITHUB_REPOSITORY", "aaaleex/control-gestos")
API = f"https://api.github.com/repos/{REPO}/releases?per_page=100"
SALIDA = RAIZ / "web" / "versiones.json"
SUMAS = "SHA256SUMS.txt"
SEMVER = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:-(alpha|beta|rc)\.(\d+))?$")
ORDEN_PRUEBA = {"alpha": 0, "beta": 1, "rc": 2}


def _token_de_gh():
    """En tu PC: el token de la CLI gh (gh auth login), si la tienes. Hace falta con el
    repositorio privado; en GitHub Actions se usa GH_TOKEN."""
    try:
        r = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, timeout=10)
        return r.stdout.strip() if r.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def _pedir(url, json_=True):
    cabeceras = {"User-Agent": "control-gestos-generar-versiones", "X-GitHub-Api-Version": "2022-11-28"}
    if json_:
        cabeceras["Accept"] = "application/vnd.github+json"
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or _token_de_gh()
    if token and url.startswith("https://api.github.com/"):
        cabeceras["Authorization"] = f"Bearer {token}"
    if not url.startswith("https://"):
        raise ValueError(f"solo https: {url}")
    with urllib.request.urlopen(urllib.request.Request(url, headers=cabeceras), timeout=60) as r:  # noqa: S310
        datos = r.read()
        siguiente = re.search(r'<([^>]+)>;\s*rel="next"', r.headers.get("Link", ""))
    return datos, siguiente[1] if siguiente else None


def releases_de_github():
    todas, url = [], API
    while url:
        datos, url = _pedir(url)
        todas += json.loads(datos)
    return todas


def clave(version):
    m = SEMVER.match(version)
    if not m:
        return (-1, -1, -1, -1, -1, -1)
    mayor, menor, parche, tipo, n = m.groups()
    estable = 1 if tipo is None else 0
    return int(mayor), int(menor), int(parche), estable, ORDEN_PRUEBA.get(tipo, 0), int(n or 0)


def texto_plano(markdown):
    """Notas de la release (Markdown) en texto plano: sin #, **, `, ni enlaces."""
    lineas = []
    for linea in (markdown or "").replace("\r\n", "\n").split("\n"):
        linea = re.sub(r"^#{1,6}\s*(.+?)\s*#*$", r"\1:", linea)           # ### Añadido -> Añadido:
        linea = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", linea)           # imágenes
        linea = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", linea)            # [texto](url) -> texto
        linea = re.sub(r"(\*\*|__)(.+?)\1", r"\2", linea)                  # negrita
        linea = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?!\w)", r"\1", linea)   # cursiva
        linea = linea.replace("`", "")
        linea = re.sub(r"^(\s*)[*+]\s+", r"\1- ", linea)                   # viñetas como «- »
        lineas.append(linea.rstrip())
    texto = "\n".join(lineas)
    return re.sub(r"\n{3,}", "\n\n", texto).strip()


def tipo_archivo(nombre):
    if re.search(r"-setup-.*\.exe$", nombre, re.I):
        return "instalador"
    if re.search(r"-portable\.zip$", nombre, re.I):
        return "portable"
    return "otro"


def leer_sumas(texto):
    """{nombre: sha256} de un SHA256SUMS.txt («<sha256>  <nombre>» por línea)."""
    sumas = {}
    for linea in texto.splitlines():
        m = re.match(r"^([0-9a-fA-F]{64})\s+\*?(.+?)\s*$", linea)
        if m:
            sumas[m[2]] = m[1].lower()
    return sumas


def version_de(release, descargar_sumas):
    version = release["tag_name"].removeprefix("v")
    activos = release.get("assets") or []
    sumas = {}
    activo_sumas = next((a for a in activos if a["name"] == SUMAS), None)
    if activo_sumas is not None:
        try:
            sumas = leer_sumas(descargar_sumas(activo_sumas["browser_download_url"]))
        except OSError as error:
            print(f"Aviso: no se ha podido leer {SUMAS} de {version}: {error}", file=sys.stderr)
    archivos = []
    for a in activos:
        if a["name"] == SUMAS:
            continue
        sha = sumas.get(a["name"])
        if not sha and str(a.get("digest") or "").startswith("sha256:"):   # huella que calcula GitHub
            sha = a["digest"].split(":", 1)[1]
        archivos.append({"nombre": a["name"], "tipo": tipo_archivo(a["name"]), "url": a["browser_download_url"],
                         "tamano": a["size"], "sha256": sha})
    orden_tipo = {"instalador": 0, "portable": 1, "otro": 2}
    archivos.sort(key=lambda x: (orden_tipo[x["tipo"]], x["nombre"]))
    fecha = (release.get("published_at") or release.get("created_at") or "")[:10]
    return {
        "version": version,
        "fecha": fecha,
        "canal": "beta" if release.get("prerelease") else "estable",
        "notas": texto_plano(release.get("body")),
        "url": release.get("html_url"),
        "archivos": archivos,
        **({"sumas": activo_sumas["browser_download_url"]} if activo_sumas else {}),
    }


def generar(releases, descargar_sumas=lambda url: _pedir(url, json_=False)[0].decode("utf-8")):
    publicadas = [r for r in releases if not r.get("draft") and SEMVER.match(r.get("tag_name", ""))]
    versiones = [version_de(r, descargar_sumas) for r in publicadas]
    versiones.sort(key=lambda v: clave(v["version"]), reverse=True)
    return {"proyecto": "control-gestos", "releases": f"https://github.com/{REPO}/releases", "versiones": versiones}


def main(argumentos=None):
    p = argparse.ArgumentParser(description="Genera web/versiones.json desde GitHub Releases.")
    p.add_argument("--salida", type=Path, default=SALIDA)
    p.add_argument("--desde", type=Path, help="JSON de releases ya descargado (para pruebas)")
    a = p.parse_args(argumentos)
    releases = json.loads(a.desde.read_text(encoding="utf-8")) if a.desde else releases_de_github()
    datos = generar(releases)
    nuevo = json.dumps(datos, ensure_ascii=False, indent=2) + "\n"
    anterior = a.salida.read_text(encoding="utf-8") if a.salida.exists() else None
    if nuevo == anterior:
        print(f"{a.salida}: sin cambios ({len(datos['versiones'])} versiones)")
        return 0
    a.salida.write_text(nuevo, encoding="utf-8", newline="\n")
    print(f"{a.salida}: {len(datos['versiones'])} versiones")
    return 0


if __name__ == "__main__":
    sys.exit(main())
