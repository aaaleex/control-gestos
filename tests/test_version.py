"""Versión única (version.py): formato SemVer y que la interfaz usa esa misma versión."""
import re

from version import __version__

SEMVER = re.compile(r"^\d+\.\d+\.\d+(?:-(?:alpha|beta|rc)\.\d+)?$")


def test_formato_semver():
    assert SEMVER.match(__version__), __version__


def test_la_ventana_usa_version_py():
    from interfaz import ventana
    assert ventana.VERSION == __version__
