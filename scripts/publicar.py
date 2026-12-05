"""Prepara una versión nueva de control-gestos para publicarla.

    .venv\\Scripts\\python scripts\\publicar.py              (pregunta la versión)
    .venv\\Scripts\\python scripts\\publicar.py 2.1.0        (o dísela directamente)
    .venv\\Scripts\\python scripts\\publicar.py 2.1.0 --simular   (no cambia nada)

Pasos:
  1. Comprueba que el árbol de git está limpio y que el tag vX.Y.Z no existe.
  2. Comprueba que CHANGELOG.md tiene una sección para esa versión. Si no la tiene pero hay
     cambios en «[Sin publicar]», te ofrece convertirla en la sección de la versión.
  3. Pone la versión en version.py, hace un commit y crea el tag vX.Y.Z.
  4. Te muestra el comando para subirlo y solo lo ejecuta si se lo confirmas. Al subir el tag,
     GitHub Actions construye el instalador, publica la release y actualiza la web.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import changelog  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
RUTA_VERSION = RAIZ / "version.py"
LINEA_VERSION = re.compile(r'^__version__\s*=\s*"([^"]*)"', re.M)
ORDEN_PRUEBA = {"alpha": 0, "beta": 1, "rc": 2}


class Error(Exception):
    pass


def git(*argumentos, comprobar=True):
    r = subprocess.run(["git", *argumentos], cwd=RAIZ, capture_output=True, text=True, encoding="utf-8")
    if comprobar and r.returncode != 0:
        raise Error(f"git {' '.join(argumentos)} ha fallado:\n{r.stderr.strip()}")
    return r.stdout.strip()


def version_actual():
    return LINEA_VERSION.search(RUTA_VERSION.read_text(encoding="utf-8"))[1]


def clave(version):
    """Para comparar versiones: 2.0.0-beta.1 < 2.0.0-rc.1 < 2.0.0 < 2.0.1."""
    base, _, prueba = version.partition("-")
    numeros = tuple(int(n) for n in base.split("."))
    if not prueba:
        return numeros, 1, 0, 0
    tipo, _, n = prueba.partition(".")
    return numeros, 0, ORDEN_PRUEBA.get(tipo, -1), int(n or 0)


def preguntar(texto, por_defecto=False):
    opciones = "[S/n]" if por_defecto else "[s/N]"
    respuesta = input(f"{texto} {opciones} ").strip().lower()
    return por_defecto if not respuesta else respuesta in ("s", "si", "sí", "y", "yes")


def escribir_version(version):
    texto = RUTA_VERSION.read_text(encoding="utf-8")
    RUTA_VERSION.write_text(LINEA_VERSION.sub(f'__version__ = "{version}"', texto, count=1), encoding="utf-8")


def publicar(version, simular=False):
    version = version.strip().removeprefix("v")
    if not changelog.SEMVER.match(version):
        raise Error(f"«{version}» no es una versión válida. Ejemplos: 2.1.0, 2.1.0-beta.1, 2.1.0-rc.2")
    tag = f"v{version}"

    # 1. Árbol limpio, rama y tag
    if git("status", "--porcelain"):
        raise Error("Hay cambios sin guardar en git. Haz commit (o descártalos) antes de publicar:\n"
                    + git("status", "--short"))
    if git("tag", "--list", tag):
        raise Error(f"El tag {tag} ya existe.")
    rama = git("rev-parse", "--abbrev-ref", "HEAD")
    if rama == "HEAD":
        raise Error("No estás en ninguna rama (HEAD separado). Cámbiate a main antes de publicar.")
    if rama != "main" and not simular and not preguntar(
            f"Estás en la rama «{rama}», no en main. ¿Seguir igualmente?"):
        raise Error("Cancelado.")
    publicadas = [t[1:] for t in git("tag", "--list", "v*").split() if changelog.SEMVER.match(t[1:])]
    ultima = max(publicadas, key=clave, default=None)
    if ultima and clave(version) <= clave(ultima):
        print(f"Aviso: {version} no es mayor que la última versión con tag ({ultima}).")
        if not simular and not preguntar("¿Seguir igualmente?"):
            raise Error("Cancelado.")

    # 2. CHANGELOG
    texto = changelog.RUTA.read_text(encoding="utf-8")
    texto_nuevo = None
    if not changelog.notas(version, texto):
        texto_nuevo = changelog.publicar_sin_publicar(version, texto)
        if texto_nuevo is None:
            raise Error(f"CHANGELOG.md no tiene una sección «## [{version}] - AAAA-MM-DD» ni cambios en "
                        f"«[{changelog.SIN_PUBLICAR}]». Apunta qué cambia en esta versión antes de publicar.")
        print(f"CHANGELOG.md no tiene sección para {version}, pero sí cambios sin publicar:\n")
        print(changelog.notas(version, texto_nuevo))
        print()
        if not simular and not preguntar(f"¿Convertir «[{changelog.SIN_PUBLICAR}]» en «[{version}]» con la fecha de hoy?",
                                         por_defecto=True):
            raise Error("Cancelado. Crea la sección a mano y vuelve a ejecutar el script.")

    if simular:
        print(f"[simulación] Todo correcto: se pondría {version} en version.py, se haría el commit "
              f"«Versión {version}» y se crearía el tag {tag}. No se ha cambiado nada.")
        return tag, rama

    # 3. version.py, commit y tag (si algo falla, se deshacen los cambios en los archivos)
    try:
        if texto_nuevo is not None:
            changelog.RUTA.write_text(texto_nuevo, encoding="utf-8")
        escribir_version(version)
        hay_cambios = bool(git("status", "--porcelain"))
        if hay_cambios:   # (si version.py y el CHANGELOG ya estaban al día, solo hace falta el tag)
            git("add", "version.py", "CHANGELOG.md")
            git("commit", "-m", f"Versión {version}")
    except Error:
        git("checkout", "--", "version.py", "CHANGELOG.md", comprobar=False)
        raise
    git("tag", "-a", tag, "-m", f"control-gestos {version}")
    hecho = f"Commit «Versión {version}» y tag {tag} creados" if hay_cambios else f"Tag {tag} creado"
    print(f"\n✔ {hecho} en local (no se ha subido nada).")
    return tag, rama


def main(argumentos=None):
    p = argparse.ArgumentParser(description="Prepara una versión nueva de control-gestos.")
    p.add_argument("version", nargs="?", help="la versión nueva, p. ej. 2.1.0 o 2.1.0-beta.1")
    p.add_argument("--simular", action="store_true", help="comprueba todo pero no cambia nada")
    a = p.parse_args(argumentos)
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        version = a.version or input(f"Versión nueva (la actual es {version_actual()}): ")
        tag, rama = publicar(version, simular=a.simular)
    except (Error, KeyboardInterrupt, EOFError) as error:
        print(f"\n✘ {error}" if str(error) else "\n✘ Cancelado.")
        return 1
    if a.simular:
        return 0

    orden = ["git", "push", "--atomic", "origin", rama, tag]
    print("\nPara publicarla, sube el commit y el tag (GitHub Actions hará el resto):\n")
    print("    " + " ".join(orden) + "\n")
    if preguntar("¿Lo ejecuto ahora?"):
        r = subprocess.run(orden, cwd=RAIZ)
        if r.returncode != 0:
            print("✘ No se ha podido subir. Revisa el error y vuelve a lanzar el comando de arriba.")
            return r.returncode
        print(f"✔ Subido. Sigue la construcción en https://github.com/aaaleex/control-gestos/actions")
    else:
        print("No se ha subido nada. Cuando quieras, lanza el comando de arriba.")
        print(f"Para deshacerlo: git tag -d {tag}  (y, si se hizo el commit de la versión, git reset --hard HEAD~1)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
