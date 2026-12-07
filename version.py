"""Versión de control-gestos: la única fuente de verdad.

La usan la app (Ajustes, Acerca de), el empaquetado (PyInstaller, Inno Setup) y la
publicación (scripts/publicar.py y .github/workflows/release.yml, que comprueba que el
tag vX.Y.Z coincide con este número). Formato SemVer: 2.0.0, 2.1.0-beta.1...
"""
__version__ = "2.0.0-beta.1"
