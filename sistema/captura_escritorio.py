"""Captura del escritorio detrás de la mano de cristal (para la refracción).

PRIVACIDAD
- Solo se captura el recuadro pequeño que hay detrás de la mano, no la pantalla entera.
- La imagen se queda en memoria (una sola, que se sustituye en cada fotograma): nunca se
  guarda en disco ni se envía a ningún sitio.
- Se puede desactivar (Ajustes → Liquid Glass → «Refracción con el escritorio»); entonces el
  cristal se dibuja sin mirar lo que hay detrás.
- Mientras está activa, la píldora del modo pantalla lo indica.
- Las ventanas del programa se excluyen de la captura (`excluir_de_captura`) para que el
  cristal no se vea a sí mismo.

Usa la API de duplicación de escritorio de Windows (DXGI, a través de `dxcam`): cuesta 1-2 ms
por fotograma nuevo del escritorio y casi nada si no ha cambiado nada. Si no está disponible, `iniciar`
devuelve False y la mano se dibuja sin refracción.
"""
import ctypes
import sys
import threading

import numpy as np

ESCALA = 2   # la captura se guarda a media resolución (más ligera; el cristal la desenfoca)

WDA_NONE = 0x0
WDA_EXCLUDEFROMCAPTURE = 0x11


def excluir_de_captura(hwnd, excluir=True):
    """Que esta ventana no salga en las capturas (ni en las nuestras ni en las de otros programas)."""
    if sys.platform != "win32":
        return False
    try:
        return bool(ctypes.windll.user32.SetWindowDisplayAffinity(int(hwnd), WDA_EXCLUDEFROMCAPTURE if excluir
                                                                   else WDA_NONE))
    except Exception:
        return False


def disponible():
    try:
        import dxcam  # noqa: F401
        return sys.platform == "win32"
    except Exception:
        return False


class CapturaEscritorio:
    """Recortes del escritorio de un monitor, capturados en un hilo aparte (la captura espera a
    la GPU unos milisegundos y así no frena la interfaz). Se crea al mostrar el cristal y se
    libera al ocultarlo. El hilo pide a Windows una zona algo mayor que la mano y guarda solo
    la última, a media resolución."""

    def __init__(self):
        self._hilo = None
        self._parar = threading.Event()
        self._cerrojo = threading.Lock()
        self._pedida = None         # zona que quiere la interfaz (x0, y0, x1, y1)
        self._guardada = None       # (zona, imagen a media resolución, versión)
        self._tamano = (0, 0)
        self._monitor = None
        self.ultima = None
        self._region = None

    @property
    def activa(self):
        return self._hilo is not None and self._hilo.is_alive()

    def iniciar(self, nombre_monitor):
        """Empieza a capturar el monitor (su nombre de Windows, DISPLAY1...). False si no se puede."""
        if self.activa and self._monitor == nombre_monitor:
            return True
        self.liberar()
        if not disponible():
            return False
        listo, resultado = threading.Event(), {}
        self._parar.clear()
        self._hilo = threading.Thread(target=self._bucle, args=(nombre_monitor, listo, resultado),
                                      name="captura-escritorio", daemon=True)
        self._hilo.start()
        listo.wait(3.0)
        if not resultado.get("ok"):
            self.liberar()
            return False
        self._monitor = nombre_monitor
        return True

    def _bucle(self, nombre_monitor, listo, resultado):
        camara = None
        try:
            import dxcam
            fabrica = getattr(dxcam, "__factory")   # (getattr: dentro de una clase «__» se renombraría)
            salidas = _salidas(fabrica)
            elegida = next((x for x in salidas if x[0].devicename == nombre_monitor), salidas[0])
            camara = dxcam.create(device_idx=elegida[1], output_idx=elegida[2], output_color="BGRA")
            self._tamano = (camara.width, camara.height)
            resultado["ok"] = True
        except Exception:
            resultado["ok"] = False
        listo.set()
        version = 0
        while camara is not None and not self._parar.is_set():
            zona = self._pedida
            nueva = None
            if zona is not None:
                try:
                    nueva = camara.grab(region=zona)   # None si el escritorio no ha cambiado
                except Exception:
                    nueva = None
                guardada = self._guardada
                if nueva is None and guardada is not None and guardada[0] != zona:
                    try:   # la zona ha cambiado pero la pantalla no: la imagen que ya tiene
                        entera = camara.grab(new_frame_only=False)
                        nueva = entera[zona[1]:zona[3], zona[0]:zona[2]] if entera is not None else None
                    except Exception:
                        nueva = None
            if nueva is not None:
                version += 1
                with self._cerrojo:
                    self._guardada = (zona, np.ascontiguousarray(nueva[::ESCALA, ::ESCALA]), version)
            self._parar.wait(1 / 60)
        if camara is not None:
            try:
                camara.release()
            except Exception:
                pass

    def recortar(self, izquierda, arriba, ancho, alto):
        """Imagen BGRA (numpy, media resolución) del recuadro en píxeles reales relativos al
        monitor, o None. No espera: da la última captura del hilo. Devuelve el mismo objeto
        mientras nada cambie (así no se vuelve a subir a la GPU)."""
        if not self.activa:
            return None
        ancho_m, alto_m = self._tamano
        x0, y0 = max(0, int(izquierda)), max(0, int(arriba))
        x1, y1 = min(ancho_m, int(izquierda + ancho)), min(alto_m, int(arriba + alto))
        if x1 - x0 < 8 or y1 - y0 < 8:
            return None
        margen = max(32, (x1 - x0) // 4)
        pedida = self._pedida
        dentro = pedida and pedida[0] <= x0 and pedida[1] <= y0 and x1 <= pedida[2] and y1 <= pedida[3]
        if not dentro:   # se pide una zona nueva algo mayor (así no cambia en cada fotograma)
            self._pedida = (max(0, x0 - margen) // ESCALA * ESCALA, max(0, y0 - margen) // ESCALA * ESCALA,
                            min(ancho_m, x1 + margen), min(alto_m, y1 + margen))
        with self._cerrojo:
            guardada = self._guardada
        if guardada is None:
            return None
        z, imagen, version = guardada
        if not (z[0] <= x0 and z[1] <= y0 and x1 <= z[2] and y1 <= z[3]):
            return self.ultima   # un fotograma con lo anterior hasta que llegue la zona nueva
        cx0, cy0, cx1, cy1 = ((x0 - z[0]) // ESCALA, (y0 - z[1]) // ESCALA,
                              (x1 - z[0]) // ESCALA, (y1 - z[1]) // ESCALA)
        clave = (version, cx0, cy0, cx1, cy1)
        if clave != self._region:
            self.ultima, self._region = imagen[cy0:cy1, cx0:cx1].copy(), clave
        return self.ultima

    def liberar(self):
        """Para el hilo, suelta la captura y borra las imágenes de la memoria."""
        self._parar.set()
        if self._hilo is not None:
            self._hilo.join(2.0)
        self._hilo = None
        self._pedida = None
        self._guardada = None
        self._monitor = None
        self.ultima = None
        self._region = None


def _salidas(fabrica):
    """[(salida, índice de dispositivo, índice de salida)] de todas las tarjetas gráficas."""
    lista = []
    for d, salidas in enumerate(fabrica.outputs):
        for s, salida in enumerate(salidas):
            lista.append((salida, d, s))
    return lista
