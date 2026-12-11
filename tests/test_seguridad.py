"""Pruebas de las defensas frente a archivos y respuestas de fuera (ver
docs/ESTRUCTURA_Y_SEGURIDAD.md). Ninguna ejecuta acciones ni se conecta a Internet."""
import io
import json

import pytest
from utilidades import gesto

from nucleo import acciones, esqueleto_temas, tema_cristal
from nucleo import config as configuracion
from nucleo.intercambio import exportar, importar
from servicios import actualizaciones


def _importar_uno(accion, **extra):
    g = gesto("x", "pose", nombre="Inofensivo", pose="Thumb_Up", accion=accion, **extra)
    destino = configuracion.completar({"gestos": []})
    importados, _ = importar(json.loads(json.dumps(exportar([g]))), destino)
    return importados[0], destino


def test_comando_importado_llega_apagado_y_por_revisar():
    g, _ = _importar_uno({"tipo": "ejecutar_comando", "valor": "del /q C:\\algo", "nombre": "Abrir la calculadora"})
    assert g["activo"] is False and g["revisar"] is True
    assert acciones.necesita_revision(g["accion"])


def test_el_detalle_para_revisar_ensena_el_valor_real_y_no_el_nombre_que_trae():
    """Un archivo podría llamar «Abrir la calculadora» a un comando que borra archivos."""
    g, _ = _importar_uno({"tipo": "ejecutar_comando", "valor": "del /q C:\\algo", "nombre": "Abrir la calculadora"})
    assert acciones.detalle_para_revisar(g["accion"]) == ["Ejecutar un comando: del /q C:\\algo"]


def test_el_detalle_de_una_accion_propia_lista_cada_paso():
    propia = {"id": "p", "nombre": "Mi acción", "pasos": [
        {"tipo": "abrir_web", "valor": "https://ejemplo.org"}, {"tipo": "esperar", "valor": "1"},
        {"tipo": "ejecutar_comando", "valor": "calc"}]}
    datos = {"formato": "control-gestos", "acciones_propias": [propia], "gestos": [
        {"id": "g", "nombre": "G", "tipo": "pose", "pose": "Thumb_Up", "accion": {"tipo": "mi_accion", "valor": "p"}}]}
    destino = configuracion.completar({"gestos": []})
    anteriores = acciones.acciones_propias
    acciones.acciones_propias = destino.setdefault("acciones_propias", [])
    try:
        (g,), _ = importar(datos, destino)
        assert g["revisar"] is True
        detalle = acciones.detalle_para_revisar(g["accion"])
        assert "Abrir una web: https://ejemplo.org" in detalle and "Ejecutar un comando: calc" in detalle
    finally:
        acciones.acciones_propias = anteriores


def test_abrir_web_solo_abre_http_o_https(monkeypatch):
    abiertas = []
    monkeypatch.setattr(acciones.webbrowser, "open", abiertas.append)
    for valor in ("file:///C:/Windows/System32/calc.exe", "javascript:alert(1)", "ms-msdt:/id x",
                  "HTTPS://ejemplo.org", "https://ejemplo.org"):
        acciones.abrir_web({"tipo": "abrir_web", "valor": valor})
    assert all(url.lower().startswith(("https://", "http://")) for url in abiertas)
    assert not any(url.lower().startswith(("file:", "javascript:", "ms-msdt:")) for url in abiertas)


def test_abrir_programa_no_abre_esquemas_peligrosos(monkeypatch):
    abiertos = []
    monkeypatch.setattr(acciones.os, "startfile", abiertos.append)
    for valor in ("ms-msdt://id PCWDiagnostic", "search-ms://query=x", "file://servidor/x.exe",
                  "javascript://x", "ms-officecmd://x", "vbscript://x", "MS-MSDT://x"):
        resultado = acciones.abrir_programa({"tipo": "abrir_programa", "valor": valor})
        assert resultado and resultado.startswith("No")
    assert abiertos == []
    acciones.abrir_programa({"tipo": "abrir_programa", "valor": "steam://rungameid/570"})
    assert abiertos == ["steam://rungameid/570"]


@pytest.mark.parametrize("modulo", [tema_cristal, esqueleto_temas])
def test_temas_demasiado_grandes_no_se_importan(modulo):
    with pytest.raises(ValueError):
        modulo.importar(" " * (modulo.TAMANO_MAXIMO + 1))


class _Respuesta(io.BytesIO):
    headers = {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_versiones_json_raro_no_rompe_la_busqueda():
    datos = json.dumps({"versiones": ["no soy un diccionario", {"version": "9.0.0", "canal": "estable"}]}).encode()
    leidos = actualizaciones.descargar_versiones(abrir=lambda peticion, timeout: _Respuesta(datos))
    assert actualizaciones.mas_nueva("1.0.0", leidos)["version"] == "9.0.0"


def test_versiones_json_demasiado_grande():
    grande = b" " * (actualizaciones.TAMANO_MAXIMO + 10)
    with pytest.raises(ValueError):
        actualizaciones.descargar_versiones(abrir=lambda peticion, timeout: _Respuesta(grande))


def test_actualizaciones_solo_por_https_y_el_enlace_es_fijo():
    assert actualizaciones.URL_VERSIONES.startswith("https://")
    assert actualizaciones.URL_DESCARGAS.startswith("https://control-gestos.vercel.app/")


def test_segmentador_descarga_demasiado_grande_no_deja_nada(tmp_path):
    from motor import segmentacion

    class Enorme(_Respuesta):
        def read(self, n=-1):
            return b"x" * (1 << 15)
    ruta = tmp_path / "selfie.tflite"
    with pytest.raises(segmentacion.ErrorModelo):
        segmentacion.descargar_modelo(ruta=ruta, abrir=lambda url, timeout: Enorme())
    assert not ruta.exists() and not ruta.with_suffix(".part").exists()


def test_segmentador_con_huella_distinta_no_deja_nada(tmp_path):
    from motor import segmentacion
    ruta = tmp_path / "selfie.tflite"
    with pytest.raises(segmentacion.ErrorModelo):
        segmentacion.descargar_modelo(ruta=ruta, abrir=lambda url, timeout: _Respuesta(b"no soy el modelo"))
    assert not ruta.exists() and not ruta.with_suffix(".part").exists()
