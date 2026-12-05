"""Publicar versiones: leer CHANGELOG.md y scripts/publicar.py (en un repo git temporal)."""
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import changelog  # noqa: E402
import publicar  # noqa: E402

EJEMPLO = """# Registro de cambios

## [Sin publicar]

### Añadido

- Algo nuevo.

## [2.0.0] - 2026-12-05

### Corregido

- Un fallo.

## [2.0.0-beta.1] - 2026-12-01

- Primera beta.

[2.0.0]: https://github.com/aaaleex/control-gestos/releases/tag/v2.0.0
"""


def test_notas_de_una_version():
    assert changelog.notas("2.0.0", EJEMPLO) == "### Corregido\n\n- Un fallo."
    assert changelog.notas("2.0.0-beta.1", EJEMPLO) == "- Primera beta."   # sin los enlaces del final
    assert changelog.notas("9.9.9", EJEMPLO) is None


def test_convertir_sin_publicar():
    nuevo = changelog.publicar_sin_publicar("2.1.0", EJEMPLO, hoy="2026-12-24")
    assert "## [Sin publicar]\n\n## [2.1.0] - 2026-12-24" in nuevo
    assert changelog.notas("2.1.0", nuevo) == "### Añadido\n\n- Algo nuevo."
    assert changelog.notas("Sin publicar", nuevo) is None
    vacio = changelog.publicar_sin_publicar("2.2.0", nuevo)
    assert vacio is None   # no hay nada sin publicar


def test_el_changelog_real_se_puede_leer():
    texto = changelog.RUTA.read_text(encoding="utf-8")
    assert "## [Sin publicar]" in texto or changelog.secciones(texto)


@pytest.mark.parametrize("menor,mayor", [("2.0.0-beta.1", "2.0.0-beta.2"), ("2.0.0-beta.2", "2.0.0-rc.1"),
                                         ("2.0.0-rc.1", "2.0.0"), ("2.0.0", "2.0.1"), ("2.0.9", "2.1.0")])
def test_orden_de_versiones(menor, mayor):
    assert publicar.clave(menor) < publicar.clave(mayor)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    def g(*a):
        subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True)
    g("init", "-q", "-b", "main")
    g("config", "user.email", "prueba@example.com")
    g("config", "user.name", "Prueba")
    g("config", "core.autocrlf", "false")
    (tmp_path / "version.py").write_text('"""Versión."""\n__version__ = "2.0.0"\n', encoding="utf-8")
    (tmp_path / "CHANGELOG.md").write_text(EJEMPLO, encoding="utf-8")
    g("add", ".")
    g("commit", "-q", "-m", "inicio")
    monkeypatch.setattr(publicar, "RAIZ", tmp_path)
    monkeypatch.setattr(publicar, "RUTA_VERSION", tmp_path / "version.py")
    monkeypatch.setattr(changelog, "RUTA", tmp_path / "CHANGELOG.md")
    monkeypatch.setattr("builtins.input", lambda *_: "s")   # responde «sí» a todo
    return tmp_path


def test_publicar_hace_commit_y_tag(repo):
    tag, rama = publicar.publicar("2.1.0-beta.1")
    assert (tag, rama) == ("v2.1.0-beta.1", "main")
    assert '__version__ = "2.1.0-beta.1"' in (repo / "version.py").read_text(encoding="utf-8")
    assert "## [2.1.0-beta.1] - " in (repo / "CHANGELOG.md").read_text(encoding="utf-8")
    salida = subprocess.run(["git", "log", "--oneline", "--decorate", "-1"], cwd=repo, capture_output=True, text=True, encoding="utf-8")
    assert "tag: v2.1.0-beta.1" in salida.stdout and "Versión 2.1.0-beta.1" in salida.stdout
    assert subprocess.run(["git", "status", "--porcelain"], cwd=repo, capture_output=True, text=True, encoding="utf-8").stdout == ""


def test_publicar_exige_arbol_limpio(repo):
    (repo / "nuevo.txt").write_text("x")
    with pytest.raises(publicar.Error, match="cambios sin guardar"):
        publicar.publicar("2.1.0")


def test_publicar_rechaza_versiones_raras_y_tags_repetidos(repo):
    with pytest.raises(publicar.Error, match="no es una versión válida"):
        publicar.publicar("2.1")
    publicar.publicar("2.0.0")   # ya tiene sección en el CHANGELOG: solo commit y tag
    with pytest.raises(publicar.Error, match="ya existe"):
        publicar.publicar("2.0.0")


def test_simular_no_cambia_nada(repo):
    publicar.publicar("2.1.0", simular=True)
    assert '"2.0.0"' in (repo / "version.py").read_text(encoding="utf-8")
    assert subprocess.run(["git", "tag"], cwd=repo, capture_output=True, text=True, encoding="utf-8").stdout == ""


def test_avisa_si_la_version_no_es_mayor_que_la_ultima_publicada(repo, monkeypatch, capsys):
    publicar.publicar("2.0.0")
    monkeypatch.setattr("builtins.input", lambda *_: "n")   # no seguir
    with pytest.raises(publicar.Error, match="Cancelado"):
        publicar.publicar("2.0.0-beta.2")
    assert "no es mayor que la última versión con tag (2.0.0)" in capsys.readouterr().out
