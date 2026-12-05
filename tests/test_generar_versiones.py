"""web/versiones.json a partir de las releases de GitHub (con datos simulados, sin red)."""
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import generar_versiones as gv  # noqa: E402

SHA_SETUP = "a" * 64
SHA_ZIP = "b" * 64
URL = "https://github.com/aaaleex/control-gestos/releases/download"


def release(tag, prerelease=False, draft=False, cuerpo="### Añadido\n\n- **Algo** nuevo con `código` y [enlace](https://x).",
            sumas=True, fecha="2026-12-05T10:00:00Z"):
    v = tag[1:]
    activos = [
        {"name": f"control-gestos-setup-{v}.exe", "size": 120_000_000, "browser_download_url": f"{URL}/{tag}/s.exe",
         "digest": "sha256:" + "f" * 64},
        {"name": f"control-gestos-{v}-portable.zip", "size": 150_000_000, "browser_download_url": f"{URL}/{tag}/p.zip"},
    ]
    if sumas:
        activos.append({"name": "SHA256SUMS.txt", "size": 200, "browser_download_url": f"{URL}/{tag}/SHA256SUMS.txt"})
    return {"tag_name": tag, "prerelease": prerelease, "draft": draft, "body": cuerpo, "published_at": fecha,
            "html_url": f"https://github.com/aaaleex/control-gestos/releases/tag/{tag}", "assets": activos}


def sumas_falsas(url):
    v = url.split("/")[-2][1:]
    return f"{SHA_SETUP}  control-gestos-setup-{v}.exe\n{SHA_ZIP} *control-gestos-{v}-portable.zip\n"


def test_orden_canal_y_borradores():
    datos = gv.generar([release("v2.0.0-beta.1", prerelease=True), release("v2.0.0"), release("v2.1.0-rc.1", True),
                        release("v9.9.9", draft=True), release("no-es-version")], sumas_falsas)
    assert [v["version"] for v in datos["versiones"]] == ["2.1.0-rc.1", "2.0.0", "2.0.0-beta.1"]
    assert [v["canal"] for v in datos["versiones"]] == ["beta", "estable", "beta"]
    assert datos["versiones"][1]["fecha"] == "2026-12-05"


def test_archivos_con_tamano_y_sha256():
    v = gv.generar([release("v2.0.0")], sumas_falsas)["versiones"][0]
    assert [a["tipo"] for a in v["archivos"]] == ["instalador", "portable"]   # SHA256SUMS.txt no es un archivo más
    instalador, portable = v["archivos"]
    assert instalador == {"nombre": "control-gestos-setup-2.0.0.exe", "tipo": "instalador", "url": f"{URL}/v2.0.0/s.exe",
                          "tamano": 120_000_000, "sha256": SHA_SETUP}
    assert portable["sha256"] == SHA_ZIP
    assert v["sumas"].endswith("SHA256SUMS.txt")


def test_sin_sha256sums_usa_la_huella_de_github():
    v = gv.generar([release("v2.0.0", sumas=False)], sumas_falsas)["versiones"][0]
    assert v["archivos"][0]["sha256"] == "f" * 64
    assert v["archivos"][1]["sha256"] is None


def test_notas_en_texto_plano():
    assert gv.texto_plano("### Añadido\n\n* **Algo** nuevo con `código` y [enlace](https://x).") == \
        "Añadido:\n\n- Algo nuevo con código y enlace."


def test_no_reescribe_si_no_cambia(tmp_path, monkeypatch):
    origen = tmp_path / "releases.json"
    origen.write_text(json.dumps([release("v2.0.0", sumas=False)]), encoding="utf-8")
    salida = tmp_path / "versiones.json"
    assert gv.main(["--desde", str(origen), "--salida", str(salida)]) == 0
    antes = salida.stat().st_mtime_ns
    assert gv.main(["--desde", str(origen), "--salida", str(salida)]) == 0
    assert salida.stat().st_mtime_ns == antes
    assert json.loads(salida.read_text(encoding="utf-8"))["versiones"][0]["version"] == "2.0.0"
