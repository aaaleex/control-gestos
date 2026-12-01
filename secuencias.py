"""Detección de gestos como transiciones entre dos poses (por ejemplo palma -> puño).

Esta parte no sabe nada de cámaras ni de relojes: recibe el gesto de cada
fotograma y el instante actual en segundos. Así se puede probar sin cámara.

Reglas:
- Una pose cuenta como "confirmada" cuando se mantiene igual `tiempo_estable` segundos.
- Una secuencia (origen -> destino) se dispara si, tras confirmar el origen, el
  destino empieza como mucho `tiempo_max_cambio` segundos después de dejar de verse
  el origen, y luego se confirma. Entre medias puede haber fotogramas "None".
- Tras disparar una acción hay una pausa (`pausa_tras_accion`) sin disparos.
- Si la mano desaparece más de `tiempo_sin_mano` segundos, todo se reinicia.
"""

SIN_GESTO = "None"  # el modelo ve la mano pero no reconoce ninguna pose


class DetectorSecuencias:
    def __init__(self, secuencias, tiempo_estable=0.15, tiempo_max_cambio=1.0,
                 pausa_tras_accion=1.0, tiempo_sin_mano=0.3):
        # secuencias: {(gesto_origen, gesto_destino): nombre_accion}
        self.secuencias = secuencias
        self.tiempo_estable = tiempo_estable
        self.tiempo_max_cambio = tiempo_max_cambio
        self.pausa_tras_accion = pausa_tras_accion
        self.tiempo_sin_mano = tiempo_sin_mano

        self.pausa_hasta = 0.0
        self.reiniciar()

    def reiniciar(self):
        """Olvida todo lo visto (se usa cuando desaparece la mano)."""
        self.candidato = None          # pose que se está viendo ahora mismo
        self.candidato_desde = 0.0     # cuándo empezó a verse
        self.pose_anterior = None      # última pose confirmada
        self.anterior_visto_hasta = 0.0  # último instante en que se vio esa pose
        self.ultima_mano = None        # último instante en que había mano

    def actualizar(self, gesto, ahora):
        """Procesa un fotograma. Devuelve el nombre de la acción a ejecutar o None.

        gesto: nombre de la pose, SIN_GESTO si hay mano sin pose clara,
               o None si no hay mano en la imagen.
        """
        # --- Mano ausente ---
        if gesto is None:
            if self.ultima_mano is not None and ahora - self.ultima_mano > self.tiempo_sin_mano:
                self.reiniciar()
            return None
        self.ultima_mano = ahora

        # --- Seguimiento de la pose actual ---
        if gesto != self.candidato:
            self.candidato = gesto
            self.candidato_desde = ahora

        # Mientras se siga viendo la pose confirmada, apuntamos hasta cuándo
        if gesto == self.pose_anterior:
            self.anterior_visto_hasta = ahora
            return None

        # "None" sirve de transición entre poses, pero nunca se confirma
        if gesto == SIN_GESTO:
            return None

        # ¿La nueva pose ya es estable?
        if ahora - self.candidato_desde < self.tiempo_estable:
            return None

        # Durante la pausa tras una acción no se confirma nada
        if ahora < self.pausa_hasta:
            return None

        # Pose nueva confirmada: ¿completa alguna secuencia?
        accion = self.secuencias.get((self.pose_anterior, gesto))
        a_tiempo = self.candidato_desde - self.anterior_visto_hasta <= self.tiempo_max_cambio

        self.pose_anterior = gesto
        self.anterior_visto_hasta = ahora

        if accion is not None and a_tiempo:
            self.pausa_hasta = ahora + self.pausa_tras_accion
            # Tras la pausa, la pose actual tendrá que volver a confirmarse
            self.pose_anterior = None
            return accion
        return None
