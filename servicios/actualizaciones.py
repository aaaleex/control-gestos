"""Buscar actualizaciones: ¿hay una versión de control-gestos más nueva que esta?

Privacidad (ver README y web/privacidad.html):
- Solo se conecta si el usuario lo pide: pulsando «Buscar actualizaciones» en Ajustes o
  activando «Avisarme cuando haya una versión nueva» (apagado por defecto).
- Solo descarga https://control-gestos.vercel.app/versiones.json, el mismo archivo que usa la
  web. No envía ningún dato: ni la versión instalada, ni un identificador, ni cookies (la
  petición es un GET sin parámetros y con un User-Agent genérico).
- No descarga ni instala nada: si hay una versión nueva, solo lo dice y ofrece abrir la web.

La consulta va en otro hilo (QThread) para no congelar la interfaz.
"""
import json
import re
import urllib.request

from PySide6.QtCore import QThread, Signal

URL_VERSIONES = "https://control-gestos.vercel.app/versiones.json"
URL_DESCARGAS = "https://control-gestos.vercel.app/#instalar"
TIEMPO_MAXIMO = 15   # segundos
TAMANO_MAXIMO = 1 << 20   # 1 MB: versiones.json ocupa unos pocos KB
SEMVER = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:-(alpha|beta|rc)\.(\d+))?$")
ORDEN_PRUEBA = {"alpha": 0, "beta": 1, "rc": 2}


def clave(version):
    """Para comparar: 2.0.0-beta.1 < 2.0.0-rc.1 < 2.0.0 < 2.0.1. None si no es una versión."""
    m = SEMVER.match(str(version).strip())
    if not m:
        return None
    mayor, menor, parche, tipo, n = m.groups()
    return int(mayor), int(menor), int(parche), 1 if tipo is None else 0, ORDEN_PRUEBA.get(tipo, 0), int(n or 0)


def es_prueba(version):
    return "-" in str(version)


def mas_nueva(actual, datos):
    """La versión más nueva que la actual en versiones.json, o None.

    Con una versión estable instalada solo cuentan las estables; con una beta o rc
    instalada, también las betas (quien prueba betas quiere enterarse de la siguiente)."""
    propia = clave(actual)
    if propia is None:
        return None
    candidatas = []
    for v in (datos or {}).get("versiones") or []:
        if not isinstance(v, dict):
            continue   # entrada rara en versiones.json: se ignora
        k = clave(v.get("version", ""))
        if k is None or k <= propia:
            continue
        if v.get("canal") != "estable" and not es_prueba(actual):
            continue
        candidatas.append((k, v))
    return max(candidatas, key=lambda c: c[0])[1] if candidatas else None


def descargar_versiones(abrir=urllib.request.urlopen):
    """Descarga y lee versiones.json. Lanza OSError o ValueError si falla."""
    peticion = urllib.request.Request(URL_VERSIONES, headers={"User-Agent": "control-gestos",
                                                              "Accept": "application/json",
                                                              "Cache-Control": "no-cache"})
    with abrir(peticion, timeout=TIEMPO_MAXIMO) as respuesta:
        contenido = respuesta.read(TAMANO_MAXIMO + 1)
    if len(contenido) > TAMANO_MAXIMO:
        raise ValueError("versiones.json es demasiado grande")
    datos = json.loads(contenido.decode("utf-8"))
    if not isinstance(datos, dict) or not isinstance(datos.get("versiones"), list):
        raise ValueError("versiones.json no tiene el formato esperado")
    return datos


class BuscadorActualizaciones(QThread):
    """Busca en segundo plano. Al acabar emite `encontrada` (dict de la versión nueva o None)
    o `fallo` (texto del error)."""
    encontrada = Signal(object)
    fallo = Signal(str)

    def __init__(self, version_actual, parent=None, descargar=descargar_versiones):
        super().__init__(parent)
        self.version_actual = version_actual
        self._descargar = descargar

    def run(self):
        try:
            datos = self._descargar()
        except (OSError, ValueError) as error:
            self.fallo.emit(str(getattr(error, "reason", None) or error))
            return
        self.encontrada.emit(mas_nueva(self.version_actual, datos))
