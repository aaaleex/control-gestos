"""Construye control-gestos para Windows: carpeta del programa, ZIP portable e instalador.

Lo usan packaging\\construir.bat (en tu PC) y .github/workflows/release.yml (en GitHub), así
las dos construyen exactamente igual.

    python packaging/construir.py                 todo (modelos, PyInstaller, ZIP, instalador)
    python packaging/construir.py --solo-modelos  solo descarga los modelos a models/
    python packaging/construir.py --sin-instalador   sin Inno Setup (solo carpeta y ZIP)

Por etapas (lo usa release.yml para firmar entre medias; ver CODE_SIGNING_POLICY.md):
    --solo-programa                  modelos, PyInstaller, licencias y autocomprobación
    --preparar-desinstalador CARPETA deja en CARPETA el desinstalador de Inno sin firmar
    --empaquetar                     instalador y ZIP con el programa ya construido (sin sumas)
    --desinstalador-firmado CARPETA  el instalador usa el desinstalador firmado de CARPETA
    --signtool "ORDEN $f"            firma con un certificado propio en este PC (signtool.exe):
                                     Inno firma el instalador y el desinstalador al compilar
    --solo-sumas                     SHA256SUMS.txt de lo que ya hay en dist/

Regla de oro al firmar: no se toca ningún archivo después de firmarlo, y los nombres no
cambian nunca (control-gestos.exe, control-gestos-setup-<versión>.exe): la reputación de
SmartScreen va ligada al editor y al archivo.

Resultado en dist/:
    dist/control-gestos/                         el programa (control-gestos.exe + _internal)
    dist/control-gestos-<versión>-portable.zip
    dist/control-gestos-setup-<versión>.exe
    dist/SHA256SUMS.txt
"""
import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from importlib import metadata
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PACKAGING = RAIZ / "packaging"
DIST = RAIZ / "dist"
BUILD = RAIZ / "build"
PROGRAMA = DIST / "control-gestos"
MODELOS = RAIZ / "models"

# Modelo de gestos: versión fija (no "latest") y huella conocida. Si Google cambiara el archivo,
# la construcción se para en vez de empaquetar un modelo que nadie ha revisado.
URL_GESTOS = ("https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/"
              "float16/1/gesture_recognizer.task")
SHA_GESTOS = "97952348cf6a6a4915c2ea1496b4b37ebabc50cbbf80571435643c455f2b0482"
TAMANO_MAXIMO_DESCARGA = 64 * 1024 * 1024   # los dos modelos juntos ocupan menos de 9 MB
# Modelo del recorte de la mano (modo pantalla): versión fija y huella conocida (motor/segmentacion.py)
URL_SEGMENTADOR = ("https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_segmenter/"
                   "float16/1/selfie_segmenter.tflite")
SHA_SEGMENTADOR = "191ac9529ae506ee0beefa6b2c945a172dab9d07d1e802a290a4e4038226658b"

# Licencias que se copian junto al programa (la LGPL de Qt y pynput pide incluir su texto)
PAQUETES_CON_LICENCIA = ["PySide6", "PySide6_Essentials", "PySide6_Addons", "shiboken6",
                         "PySideSix-Frameless-Window", "mediapipe", "opencv-contrib-python", "numpy",
                         "pynput", "pywin32", "pillow", "dxcam", "comtypes", "flatbuffers", "absl-py",
                         "protobuf", "sounddevice", "attrs", "jax", "matplotlib", "contourpy", "cycler",
                         "kiwisolver", "fonttools", "pyparsing", "python-dateutil", "six", "packaging"]
ISCC_POSIBLES = [
    Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Inno Setup 6" / "ISCC.exe",
    Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Inno Setup 6" / "ISCC.exe",
    Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe",
]


def paso(texto):
    print(f"\n=== {texto} ===", flush=True)


def version():
    return re.search(r'__version__\s*=\s*"([^"]+)"', (RAIZ / "version.py").read_text(encoding="utf-8"))[1]


def sha256(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def descargar(url, destino):
    print(f"Descargando {url}")
    temporal = destino.with_suffix(destino.suffix + ".part")
    if not url.startswith("https://"):
        raise SystemExit(f"Solo se descarga por HTTPS: {url}")
    leidos = 0
    with urllib.request.urlopen(url, timeout=60) as r, open(temporal, "wb") as f:  # noqa: S310 (solo https, comprobado arriba)
        for bloque in iter(lambda: r.read(1 << 20), b""):
            leidos += len(bloque)
            if leidos > TAMANO_MAXIMO_DESCARGA:
                f.close()
                temporal.unlink(missing_ok=True)
                raise SystemExit(f"{url}: la descarga es demasiado grande")
            f.write(bloque)
    temporal.replace(destino)   # atómico: o el archivo entero o nada


def descargar_modelos():
    paso("Modelos")
    MODELOS.mkdir(exist_ok=True)
    gestos = MODELOS / "gesture_recognizer.task"
    if not gestos.exists() or sha256(gestos) != SHA_GESTOS:
        descargar(URL_GESTOS, gestos)
    if sha256(gestos) != SHA_GESTOS:
        gestos.unlink()
        raise SystemExit("gesture_recognizer.task descargado no tiene la huella esperada")
    print(f"{gestos.name}: ok (huella comprobada)")
    segmentador = MODELOS / "selfie_segmenter.tflite"
    if not segmentador.exists() or sha256(segmentador) != SHA_SEGMENTADOR:
        descargar(URL_SEGMENTADOR, segmentador)
    if sha256(segmentador) != SHA_SEGMENTADOR:
        segmentador.unlink()
        raise SystemExit("selfie_segmenter.tflite descargado no tiene la huella esperada")
    print(f"{segmentador.name}: ok (huella comprobada)")


def pyinstaller():
    paso("PyInstaller")
    shutil.rmtree(PROGRAMA, ignore_errors=True)
    subprocess.run([sys.executable, "-m", "PyInstaller", str(PACKAGING / "control-gestos.spec"),
                    "--noconfirm", "--clean", "--distpath", str(DIST), "--workpath", str(BUILD / "pyinstaller")],
                   cwd=RAIZ, check=True)


def copiar_licencias():
    paso("Licencias y documentos")
    for nombre in ("LICENSE", "THIRD_PARTY_NOTICES.md", "CHANGELOG.md"):
        shutil.copy2(RAIZ / nombre, PROGRAMA / nombre)
    carpeta = PROGRAMA / "licencias"
    shutil.rmtree(carpeta, ignore_errors=True)
    for paquete in PAQUETES_CON_LICENCIA:
        try:
            distribucion = metadata.distribution(paquete)
        except metadata.PackageNotFoundError:
            continue
        archivos = [f for f in distribucion.files or []
                    if re.search(r"(LICEN[CS]E|COPYING|NOTICE)", f.name, re.I) and ".dist-info" in str(f)]
        for f in archivos:
            destino = carpeta / paquete / f.name
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f.locate(), destino)
    lucide = RAIZ / "interfaz" / "tema" / "iconos" / "LICENSE-lucide.txt"
    (carpeta / "lucide").mkdir(parents=True, exist_ok=True)
    shutil.copy2(lucide, carpeta / "lucide" / lucide.name)
    print(f"Licencias de {len(list(carpeta.iterdir()))} componentes en {carpeta}")


def comprobar_exe():
    paso("Autocomprobación del .exe")
    informe = BUILD / "comprobacion.txt"
    informe.parent.mkdir(exist_ok=True)
    informe.unlink(missing_ok=True)
    r = subprocess.run([str(PROGRAMA / "control-gestos.exe"), "--comprobar", str(informe)], timeout=300)
    print(informe.read_text(encoding="utf-8") if informe.exists() else "(sin informe)")
    if r.returncode != 0:
        raise SystemExit(f"La autocomprobación del .exe ha fallado (código {r.returncode})")


def zip_portable(v):
    paso("ZIP portable")
    destino = DIST / f"control-gestos-{v}-portable.zip"
    destino.unlink(missing_ok=True)
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for ruta in sorted(PROGRAMA.rglob("*")):
            if ruta.is_file():
                z.write(ruta, Path("control-gestos") / ruta.relative_to(PROGRAMA))
    print(f"{destino.name}: {destino.stat().st_size / 1e6:.1f} MB")
    return destino


def iscc():
    encontrado = shutil.which("ISCC") or shutil.which("iscc")
    if encontrado:
        return Path(encontrado)
    return next((p for p in ISCC_POSIBLES if p.exists()), None)


def instalador(v, desinstalador_firmado=None, signtool=None, preparar_desinstalador=None):
    """Compila el instalador. `preparar_desinstalador`: carpeta donde Inno deja su
    desinstalador sin firmar (esa compilación termina con error a propósito: no hay firma)."""
    paso("Instalador (Inno Setup)" + (": preparar el desinstalador para firmarlo" if preparar_desinstalador else ""))
    compilador = iscc()
    if compilador is None:
        raise SystemExit("No encuentro Inno Setup 6 (ISCC.exe). Instálalo con:\n"
                         "    winget install --id JRSoftware.InnoSetup -e\n"
                         "o construye sin instalador: construir.bat --sin-instalador")
    numerica = ".".join(re.match(r"(\d+)\.(\d+)\.(\d+)", v).groups()) + ".0"
    # Inno Setup solo lee bien los .txt en UTF-8 si llevan BOM (si no, salen mal las tildes)
    textos = BUILD / "inno"
    textos.mkdir(parents=True, exist_ok=True)
    for nombre in ("LICENSE", "THIRD_PARTY_NOTICES"):
        origen = next(RAIZ.glob(f"{nombre}*"))
        (textos / f"{nombre}.txt").write_text(origen.read_text(encoding="utf-8"), encoding="utf-8-sig")
    orden = [str(compilador), f"/DVersion={v}", f"/DVersionNumerica={numerica}",
             f"/DCarpetaPrograma={PROGRAMA}", f"/DSalida={DIST}", f"/DTextos={textos}"]
    carpeta_firma = preparar_desinstalador or desinstalador_firmado
    if carpeta_firma:
        Path(carpeta_firma).mkdir(parents=True, exist_ok=True)
        orden.append(f"/DFirmaDesinstalador={Path(carpeta_firma).resolve()}")
    if signtool:
        orden += [f"/Sfirma={signtool}", "/DConSignTool"]
    orden.append(str(PACKAGING / "instalador.iss"))
    if preparar_desinstalador:
        subprocess.run(orden, cwd=PACKAGING)   # falla a propósito: aún no hay firma
        sin_firmar = sorted(Path(preparar_desinstalador).glob("uninst*"))
        if not sin_firmar:
            raise SystemExit("Inno Setup no ha dejado el desinstalador para firmar en " + str(preparar_desinstalador))
        print("Desinstalador para firmar:", ", ".join(f.name for f in sin_firmar))
        return sin_firmar
    subprocess.run(orden, cwd=PACKAGING, check=True)
    destino = DIST / f"control-gestos-setup-{v}.exe"
    print(f"{destino.name}: {destino.stat().st_size / 1e6:.1f} MB")
    return destino


def escribir_sumas(destino, archivos):
    """SHA256SUMS.txt en el formato de `sha256sum`: una línea «<sha256>  <nombre>» por archivo,
    con finales de línea LF aunque se construya en Windows (con CRLF, `sha256sum -c` de Linux
    no encuentra los archivos)."""
    lineas = [f"{sha256(a)}  {a.name}" for a in archivos]
    destino.write_text("\n".join(lineas) + "\n", encoding="utf-8", newline="\n")
    return lineas


def sumas(archivos):
    paso("SHA256SUMS.txt")
    print("\n".join(escribir_sumas(DIST / "SHA256SUMS.txt", archivos)))


def main(argumentos=None):
    p = argparse.ArgumentParser(description="Construye control-gestos para Windows.")
    p.add_argument("--solo-modelos", action="store_true", help="solo descarga los modelos a models/")
    p.add_argument("--sin-instalador", action="store_true", help="no compila el instalador (Inno Setup)")
    p.add_argument("--sin-comprobar", action="store_true", help="no ejecuta la autocomprobación del .exe")
    p.add_argument("--solo-programa", action="store_true", help="solo el programa (para firmarlo después)")
    p.add_argument("--preparar-desinstalador", metavar="CARPETA", help="deja el desinstalador sin firmar en CARPETA")
    p.add_argument("--empaquetar", action="store_true", help="instalador y ZIP del programa ya construido")
    p.add_argument("--desinstalador-firmado", metavar="CARPETA", help="usa el desinstalador firmado de CARPETA")
    p.add_argument("--signtool", metavar="ORDEN", help="firma con signtool en este PC (orden con $f)")
    p.add_argument("--solo-sumas", action="store_true", help="solo SHA256SUMS.txt de lo que hay en dist/")
    a = p.parse_args(argumentos)
    sys.stdout.reconfigure(encoding="utf-8")
    v = version()
    print(f"control-gestos {v}")
    publicados = [DIST / f"control-gestos-setup-{v}.exe", DIST / f"control-gestos-{v}-portable.zip"]
    if a.solo_sumas:
        sumas([f for f in publicados if f.exists()])
        return 0
    if a.preparar_desinstalador:
        instalador(v, preparar_desinstalador=a.preparar_desinstalador)
        return 0
    if not a.empaquetar:
        descargar_modelos()
        if a.solo_modelos:
            return 0
        DIST.mkdir(exist_ok=True)
        for viejo in DIST.glob("control-gestos-*"):   # resultados de construcciones anteriores
            viejo.unlink()
        pyinstaller()
        copiar_licencias()
        if not a.sin_comprobar:
            comprobar_exe()
        if a.solo_programa:
            paso(f"Programa listo en {PROGRAMA} (falta empaquetarlo: --empaquetar)")
            return 0
    elif not (PROGRAMA / "control-gestos.exe").exists():
        raise SystemExit(f"No hay programa en {PROGRAMA}: construye antes con --solo-programa")
    archivos = []
    if not a.sin_instalador:
        archivos.append(instalador(v, desinstalador_firmado=a.desinstalador_firmado, signtool=a.signtool))
    archivos.append(zip_portable(v))
    if a.empaquetar:
        paso(f"Empaquetado: {', '.join(x.name for x in archivos)} (las sumas, después de firmar: --solo-sumas)")
        return 0
    sumas(archivos)
    paso(f"Listo: {', '.join(x.name for x in archivos)} en {DIST}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
