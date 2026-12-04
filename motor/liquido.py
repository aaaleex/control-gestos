"""Movimiento del cristal líquido y calidad automática (sin Qt: se prueba sin pantalla).

MovimientoLiquido: el cristal sigue a la mano con un retardo muy leve, y las puntas de los
dedos van un poco más tarde que la muñeca, así que al moverla deprisa la mano se estira y,
al pararse, recupera su forma. Con retardo 0 no cambia nada.

CalidadAutomatica: baja la calidad si los fotogramas no llegan a tiempo y la vuelve a subir
cuando sobra margen.
"""
import math

ORDEN_CALIDAD = ("bajo", "medio", "alto")


class MovimientoLiquido:
    def __init__(self):
        self._puntos = None

    def vaciar(self):
        self._puntos = None

    def aplicar(self, puntos, dt, retardo, estiramiento):
        """Puntos (x, y[, ...]) en píxeles ya proyectados -> puntos con el retardo aplicado."""
        if retardo <= 0 or dt <= 0 or self._puntos is None or len(self._puntos) != len(puntos):
            self._puntos = [tuple(p[:2]) for p in puntos]
            return [tuple(p) for p in puntos]
        muneca = puntos[0]
        lejos = max(1.0, max(math.dist(p[:2], muneca[:2]) for p in puntos))
        salida = []
        for i, (p, anterior) in enumerate(zip(puntos, self._puntos)):
            # Cuanto más lejos de la muñeca, más tarde llega (se estira hacia atrás)
            peso = math.dist(p[:2], muneca[:2]) / lejos
            tau = retardo * (1.0 + 1.5 * estiramiento * peso)
            f = 1.0 - math.exp(-dt / tau)
            x = anterior[0] + (p[0] - anterior[0]) * f
            y = anterior[1] + (p[1] - anterior[1]) * f
            salida.append((x, y) + tuple(p[2:]))
        self._puntos = [p[:2] for p in salida]
        return salida


class CalidadAutomatica:
    """Elige entre bajo, medio y alto según el tiempo real entre fotogramas pintados."""

    BAJAR_POR_DEBAJO = 27.0   # fps
    SUBIR_POR_ENCIMA = 50.0
    ESPERA_BAJAR = 1.5        # segundos seguidos por debajo antes de bajar
    ESPERA_SUBIR = 8.0        # y por encima antes de subir (subir con calma: sin vaivenes)

    def __init__(self, inicial="alto", maxima="alto"):
        self.maxima = maxima
        self.calidad = inicial
        self._desde = None
        self._fps = None

    @property
    def fps(self):
        return self._fps or 0.0

    def fotograma(self, dt, ahora):
        """Se llama en cada fotograma pintado con el tiempo desde el anterior. Devuelve la calidad."""
        if dt <= 0 or dt > 0.5:            # pausas (oculta, sin mano): no cuentan
            self._desde = None
            return self.calidad
        instantaneo = 1.0 / dt
        self._fps = instantaneo if self._fps is None else self._fps * 0.9 + instantaneo * 0.1
        i = ORDEN_CALIDAD.index(self.calidad)
        if self._fps < self.BAJAR_POR_DEBAJO and i > 0:
            estado = "bajar"
        elif self._fps > self.SUBIR_POR_ENCIMA and i < ORDEN_CALIDAD.index(self.maxima):
            estado = "subir"
        else:
            self._desde = None
            return self.calidad
        if self._desde is None or self._desde[0] != estado:
            self._desde = (estado, ahora)
        espera = self.ESPERA_BAJAR if estado == "bajar" else self.ESPERA_SUBIR
        if ahora - self._desde[1] >= espera:
            self.calidad = ORDEN_CALIDAD[i - 1 if estado == "bajar" else i + 1]
            self._desde = None
            self._fps = None
        return self.calidad


def calidad_elegida(preferencia, automatica, reducida):
    """La calidad que se usa: con transparencia reducida siempre «bajo»; en automático, la que
    diga CalidadAutomatica."""
    if reducida:
        return "bajo"
    if preferencia == "auto":
        return automatica.calidad
    return preferencia if preferencia in ORDEN_CALIDAD else "medio"
