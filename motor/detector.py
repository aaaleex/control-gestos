"""Decide qué gesto se ha hecho a partir de las poses de cada fotograma.

No sabe nada de cámaras ni de relojes: recibe las poses y el instante actual,
así que se puede probar sin cámara (ver tests/test_detector.py).

Tipos de gesto:
- pose:       una pose mantenida `tiempo_mantenido` segundos.
- secuencia:  pose `desde` mantenida, y en menos de `tiempo_max_cambio` segundos,
              pose `hasta` mantenida (como palma -> puño).
- movimiento: deslizar la mano en una dirección.

Reglas para evitar conflictos:
- Se dispara como mucho un gesto por fotograma; prioridad: secuencia > movimiento > pose.
- Una pose que forma parte de una secuencia activa exige mantenerse al menos
  PRIORIDAD_SECUENCIA segundos, para que la secuencia tenga tiempo de completarse.
- Tras un gesto hay una pausa (la del gesto) sin disparos, y la pose que se estaba
  haciendo queda "gastada": hay que soltarla y volver a hacerla.
- Las acciones delicadas exigen mantener la pose `extra_delicadas` segundos más.
- Si la mano desaparece más de `tiempo_sin_mano` segundos, todo se reinicia.

Un Detector sigue UNA mano (o la pareja de manos, en los gestos de las dos a la vez). Con
dos manos en pantalla hay un detector por mano, coordinados por motor/manos.py: cuando uno
dispara, los demás quedan bloqueados (`bloquear`) con la misma pausa.
"""
from collections import deque

from motor.caracteristicas import etiqueta_principal
from motor.movimiento import Trayectoria, clasificar, umbral_movimiento

TOLERANCIA = 0.15           # huecos más cortos no rompen una pose mantenida (parpadeos)
PRIORIDAD_SECUENCIA = 1.0   # segundos mínimos para una pose que forma parte de una secuencia
MEMORIA = 3.0               # segundos de historial que se guardan
HISTERESIS = 0.12           # margen por debajo del umbral para seguir contando una pose ya hecha
SUPERA_MOVIMIENTO = 0.5     # puntuación de un movimiento personalizado que ya cumple forma y recorrido


def umbral_pose(sensibilidad):
    """Puntuación mínima de la pose: más sensible = acepta poses menos claras."""
    return round(1.0 - sensibilidad, 2)


class Requisito:
    """Seguimiento de una pose concreta (con su mano y umbral) a lo largo del tiempo."""

    def __init__(self, pose, mano, umbral):
        self.pose, self.mano, self.umbral = pose, mano, umbral
        self.desde = None      # inicio de la vez actual (o última) que se mantiene
        self.visto = None      # último instante en que se vio
        self.tramos = deque()  # [inicio, fin] de las últimas veces que se mantuvo

    def actualizar(self, presente, ahora):
        if presente:
            if self.visto is None or ahora - self.visto > TOLERANCIA:
                self.desde = ahora
                self.tramos.append([ahora, ahora])
            self.visto = ahora
            self.tramos[-1][1] = ahora
        while self.tramos and ahora - self.tramos[0][1] > MEMORIA:
            self.tramos.popleft()

    def mantenida(self, ahora):
        return self.visto is not None and ahora - self.visto <= TOLERANCIA

    def duracion(self, ahora):
        return self.visto - self.desde if self.mantenida(ahora) else 0.0


def extra(gesto, deteccion, acciones_delicadas):
    """Tiempo adicional que se exige si la acción es delicada.

    acciones_delicadas: conjunto de tipos de acción, o una función accion -> bool
    (las acciones propias son delicadas si alguno de sus pasos lo es)."""
    if callable(acciones_delicadas):
        delicada = acciones_delicadas(gesto["accion"])
    else:
        delicada = gesto["accion"]["tipo"] in acciones_delicadas
    return deteccion.get("extra_delicadas", 1.0) if delicada else 0.0


class Detector:
    def __init__(self, gestos, deteccion, acciones_delicadas=(), filtro=None):
        # Se guardan referencias: si la interfaz cambia un gesto, se aplica al momento
        self.gestos = gestos
        self.filtro = filtro or (lambda gesto: True)  # qué gestos le tocan a este detector
        self.deteccion = deteccion
        self.acciones_delicadas = (acciones_delicadas if callable(acciones_delicadas)
                                   else set(acciones_delicadas))
        self.trayectoria = Trayectoria()
        self.pausa_hasta = 0.0
        self.fin_pausa = 0.0
        self.reiniciar()

    def reiniciar(self):
        self.requisitos = {}
        self.gastado = {}       # requisito -> inicio de la vez que ya disparó un gesto
        self.etiquetas = deque()  # [etiqueta, inicio, fin]: para ver qué pasó entre dos poses
        self.ultima_mano = None
        self.ultimo_gesto = None
        self.disparo_reciente = False
        self.trayectoria.vaciar()

    # ---------- Utilidades ----------

    def _requisito(self, pose, mano, sensibilidad):
        clave = (pose, mano, umbral_pose(sensibilidad))
        if clave not in self.requisitos:
            self.requisitos[clave] = Requisito(*clave)
        return self.requisitos[clave]

    def _requisitos_de(self, gesto):
        mano, sens = gesto["mano"], gesto["sensibilidad"]
        if gesto["tipo"] == "pose":
            return [self._requisito(gesto["pose"], mano, sens)]
        if gesto["tipo"] == "secuencia":
            return [self._requisito(gesto["desde"], mano, sens),
                    self._requisito(gesto["hasta"], mano, sens)]
        return []

    def _anotar_etiqueta(self, etiqueta, ahora):
        if self.etiquetas and self.etiquetas[-1][0] == etiqueta:
            self.etiquetas[-1][2] = ahora
        else:
            self.etiquetas.append([etiqueta, ahora, ahora])
        while self.etiquetas and ahora - self.etiquetas[0][2] > MEMORIA:
            self.etiquetas.popleft()

    def _hubo_otra_pose(self, desde, hasta, permitidas):
        """¿Se mantuvo otra pose con nombre entre `desde` y `hasta`? (rompe una secuencia)"""
        estable = self.deteccion["tiempo_estable"]
        for etiqueta, inicio, fin in self.etiquetas:
            if etiqueta in permitidas or etiqueta == "None":
                continue
            if fin > desde and inicio < hasta and fin - inicio >= estable:
                return True
        return False

    def _disparar(self, gesto, ahora):
        self.bloquear(ahora, gesto["pausa"])
        self.ultimo_gesto = gesto["id"]
        return [gesto["id"]]

    def bloquear(self, ahora, pausa):
        """Pausa sin disparos, y lo que se está haciendo queda gastado (hay que soltarlo y
        repetirlo). La usa el propio detector al disparar, y el de la otra mano cuando
        dispara él: así una segunda mano no repite el mismo gesto."""
        self.pausa_hasta = self.fin_pausa = max(self.pausa_hasta, ahora + pausa)
        for req in self.requisitos.values():
            if req.mantenida(ahora):
                self.gastado[id(req)] = req.desde
        self.trayectoria.vaciar()
        self.disparo_reciente = True  # avisa para vaciar también el seguidor de movimientos

    def mantiene(self, gesto, ahora):
        """¿Se sigue haciendo este gesto (su pose, o la pose final de su secuencia)?"""
        requisitos = self._requisitos_de(gesto)
        return bool(requisitos) and requisitos[-1].mantenida(ahora)

    def gastar(self, gesto, ahora):
        """Este gesto ya lo ha hecho otra mano: lo que esta mano mantiene de él queda gastado
        (tendrá que soltarlo y volver a hacerlo)."""
        for req in self._requisitos_de(gesto):
            if req.mantenida(ahora):
                self.gastado[id(req)] = req.desde

    # ---------- Cada fotograma ----------

    def actualizar(self, lectura, poses, ahora):
        """Procesa un fotograma. Devuelve la lista de ids de gestos disparados (0 o 1).

        lectura: lo que devuelve el reconocedor (None si no hay mano).
        poses:   {pose: puntuación} calculado con caracteristicas.analizar().
        """
        if lectura is None:
            if self.ultima_mano is not None and ahora - self.ultima_mano > self.deteccion["tiempo_sin_mano"]:
                self.reiniciar()
            # (sin esto, un aviso viejo se quedaría puesto mientras esta mano no se ve)
            self.disparo_reciente = ahora < self.pausa_hasta
            return []
        self.ultima_mano = ahora
        self.trayectoria.anadir(ahora, lectura["puntos"], lectura["aspecto"])
        self._anotar_etiqueta(etiqueta_principal(poses), ahora)

        activos = [g for g in list(self.gestos) if g["activo"] and self.filtro(g)]
        poses_en_secuencias = {p for g in activos if g["tipo"] == "secuencia"
                               for p in (g["desde"], g["hasta"])}

        # Actualizar el seguimiento de cada pose que interesa a algún gesto
        actualizados = set()
        for gesto in activos:
            for req in self._requisitos_de(gesto):
                if id(req) in actualizados:
                    continue
                actualizados.add(id(req))
                mano_ok = req.mano == "cualquiera" or req.mano == lectura["mano"]
                puntuacion = poses.get(req.pose, 0)
                # Histéresis: una pose que ya se está manteniendo aguanta un poco por debajo del
                # umbral, para que no "parpadee" al rozarlo
                umbral = req.umbral - HISTERESIS if req.mantenida(ahora) else req.umbral
                req.actualizar(mano_ok and puntuacion >= umbral, ahora)

        self.disparo_reciente = False
        if ahora < self.pausa_hasta:
            self.disparo_reciente = True  # durante la pausa no se acumula movimiento
            # Durante la pausa solo se permite que un gesto "repetir" se repita
            return self._repeticiones(activos, ahora)

        orden = {"secuencia": 0, "movimiento": 1, "pose": 2}
        for gesto in sorted(activos, key=lambda g: orden[g["tipo"]]):
            if gesto["tipo"] == "secuencia" and self._secuencia_completa(gesto, ahora):
                return self._disparar(gesto, ahora)
            if gesto["tipo"] == "movimiento" and self._movimiento_hecho(gesto, lectura, poses):
                return self._disparar(gesto, ahora)
            if gesto["tipo"] == "pose" and self._pose_mantenida(gesto, ahora, poses_en_secuencias):
                return self._disparar(gesto, ahora)
        return self._repeticiones(activos, ahora)

    # ---------- Comprobación de cada tipo ----------

    def _tiempo(self, gesto):
        return gesto["tiempo_mantenido"] + extra(gesto, self.deteccion, self.acciones_delicadas)

    def _vez_nueva(self, req, ahora):
        """La pose se mantiene ahora, empezó después de la última pausa y no está gastada."""
        return (req.mantenida(ahora) and req.desde >= self.fin_pausa
                and self.gastado.get(id(req)) != req.desde)

    def _secuencia_completa(self, gesto, ahora):
        origen, destino = self._requisitos_de(gesto)
        if not self._vez_nueva(destino, ahora) or origen.mantenida(ahora):
            return False
        if destino.duracion(ahora) < self._tiempo(gesto):
            return False
        # Última vez que el origen se mantuvo lo suficiente, antes de empezar el destino
        tramo = None
        for inicio, fin in reversed(origen.tramos):
            if fin <= destino.desde + TOLERANCIA and fin - inicio >= gesto["tiempo_mantenido"]:
                tramo = (inicio, fin)
                break
        if tramo is None or destino.desde - tramo[1] > self.deteccion["tiempo_max_cambio"]:
            return False
        permitidas = {gesto["desde"], gesto["hasta"]}
        if not any(p.startswith("Dedos_") for p in permitidas):
            if self._hubo_otra_pose(tramo[1], destino.desde, permitidas):
                return False
        origen.tramos.clear()  # este origen ya se ha usado
        return True

    def _movimiento_hecho(self, gesto, lectura, poses):
        if gesto["mano"] not in ("cualquiera", lectura["mano"]):
            return False
        if gesto.get("personalizado"):
            # Movimiento grabado por el usuario: su puntuación viene ya calculada en `poses`
            # y llega a 0,5 solo si la forma de la mano Y el recorrido superan su umbral
            # (cada uno el suyo, con la sensibilidad ya aplicada: ver personalizados.py)
            return poses.get(f"custom:{gesto['id']}", 0) >= SUPERA_MOVIMIENTO
        dx, dy = self.trayectoria.desplazamiento()
        return clasificar(dx, dy, umbral_movimiento(gesto["sensibilidad"])) == gesto["movimiento"]

    def _tiempo_pose(self, gesto, poses_en_secuencias):
        tiempo = self._tiempo(gesto)
        if gesto["pose"] in poses_en_secuencias:
            tiempo = max(tiempo, PRIORIDAD_SECUENCIA)
        return tiempo

    def _pose_mantenida(self, gesto, ahora, poses_en_secuencias):
        (req,) = self._requisitos_de(gesto)
        return self._vez_nueva(req, ahora) and req.duracion(ahora) >= self._tiempo_pose(gesto, poses_en_secuencias)

    def progreso(self, ahora):
        """(id, fracción de 0 a 1) del gesto de pose que se está manteniendo y más cerca está
        de dispararse, o (None, 0.0). Es la misma cuenta que decide el disparo: la usa el
        anillo de Inicio para enseñar cuánto falta."""
        if ahora < self.pausa_hasta:
            return None, 0.0
        activos = [g for g in list(self.gestos) if g["activo"] and self.filtro(g)]
        poses_en_secuencias = {p for g in activos if g["tipo"] == "secuencia" for p in (g["desde"], g["hasta"])}
        mejor = (None, 0.0)
        for gesto in activos:
            if gesto["tipo"] != "pose":
                continue
            (req,) = self._requisitos_de(gesto)
            if not self._vez_nueva(req, ahora):
                continue
            tiempo = self._tiempo_pose(gesto, poses_en_secuencias)
            fraccion = 1.0 if tiempo <= 0 else min(1.0, req.duracion(ahora) / tiempo)
            if mejor[0] is None or fraccion > mejor[1]:
                mejor = (gesto["id"], fraccion)
        return mejor

    def _repeticiones(self, activos, ahora):
        """Un gesto de pose con "repetir" se vuelve a disparar cada `pausa` mientras se mantiene."""
        for gesto in activos:
            if gesto["tipo"] != "pose" or not gesto.get("repetir") or gesto["id"] != self.ultimo_gesto:
                continue
            (req,) = self._requisitos_de(gesto)
            if req.mantenida(ahora) and self.gastado.get(id(req)) == req.desde and ahora >= self.pausa_hasta:
                return self._disparar(gesto, ahora)
        return []
