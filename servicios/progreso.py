"""Progreso de mantener un gesto, para el anillo de Inicio.

El detector (motor/detector.py) no informa de cuánto falta: aquí se calcula aparte, solo
para enseñarlo, con lo que ya llega del hilo de la cámara (la pose que se ve y la mano).
No decide nada: el gesto se dispara cuando lo dice el detector, y entonces el anillo
vuelve a empezar. Es una aproximación (el detector también aplica sus pausas).
"""

TOLERANCIA = 0.25   # segundos sin ver la pose que se perdonan (parpadeos del reconocimiento)


class SeguidorProgreso:
    def __init__(self, config, es_delicada=lambda accion: False):
        self.config = config
        self.es_delicada = es_delicada
        self.etiqueta = None
        self.desde = 0.0
        self.visto = 0.0

    def _gesto_para(self, etiqueta, mano):
        """Primer gesto activo de tipo pose que se haría con esta pose y esta mano."""
        for gesto in self.config["gestos"]:
            if (gesto["activo"] and gesto["tipo"] == "pose" and gesto.get("pose") == etiqueta
                    and gesto.get("mano", "cualquiera") in ("cualquiera", mano)):
                return gesto
        return None

    def tiempo_necesario(self, gesto):
        extra = self.config["deteccion"].get("extra_delicadas", 1.0) if self.es_delicada(gesto["accion"]) else 0.0
        return gesto["tiempo_mantenido"] + extra

    def actualizar(self, etiqueta, mano, ahora):
        """Devuelve (gesto, progreso de 0 a 1) o (None, 0) si no se está haciendo ninguno."""
        if etiqueta in (None, "None"):
            if self.etiqueta is not None and ahora - self.visto > TOLERANCIA:
                self.etiqueta = None
            return None, 0.0
        if etiqueta != self.etiqueta:
            self.etiqueta, self.desde = etiqueta, ahora
        self.visto = ahora
        gesto = self._gesto_para(etiqueta, mano)
        if gesto is None:
            return None, 0.0
        tiempo = self.tiempo_necesario(gesto)
        if tiempo <= 0:
            return gesto, 1.0
        return gesto, min(1.0, (ahora - self.desde) / tiempo)

    def disparado(self, ahora):
        """El detector ha ejecutado el gesto: el anillo vuelve a empezar."""
        self.desde = ahora
