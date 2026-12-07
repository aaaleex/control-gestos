"""Una o dos manos: qué mano es cada una y cómo se procesa cada fotograma.

Lateralidad
    Cada mano se asigna a "izquierda" o "derecha" por la lateralidad que da MediaPipe,
    nunca por el orden en que se detectan. MediaPipe da la lateralidad suponiendo una imagen
    en espejo (como un selfie). Como el fotograma se voltea antes de analizarlo, su etiqueta
    ya es la real; si no se volteara, habría que invertirla (`lateralidad`).
    Si MediaPipe dice que las dos son la misma mano (pasa a veces con las manos cruzadas o
    de canto), se la queda la más segura y la otra pasa a ser la contraria.

Procesar un fotograma (`Procesador`)
    - Cada mano tiene sus poses, su seguidor de movimientos personalizados, su suavizado y su
      propio detector (motor/detector.py): un gesto de una mano se reconoce igual haya una
      mano en pantalla o dos.
    - Los gestos de mano "izquierda"/"derecha" solo los ve el detector de esa mano; los de
      "cualquiera", los dos.
    - Con las dos manos a la vista, un tercer detector se ocupa de los gestos de "las dos a la
      vez" (mano "ambas"): las poses predefinidas cuentan si están en las dos manos, y los
      personalizados de dos manos los puntúa motor/dos_manos.py.
    - Los detectores comparten la pausa: cuando uno dispara, los demás quedan bloqueados.
      Así una segunda mano nunca repite el mismo gesto. Si en un mismo fotograma dispararían
      varios, gana el de las dos manos (es el más concreto) y luego la derecha.
    - Mientras la mano que hizo un gesto lo siga manteniendo, la otra no puede repetirlo
      (p. ej. la derecha hace Victoria, y al rato la izquierda también: es el mismo gesto).
"""
from motor import dos_manos, personalizados
from motor.caracteristicas import analizar
from motor.detector import Detector
from motor.suavizado import Suavizador

MANOS = ("izquierda", "derecha")
CONTRARIA = {"izquierda": "derecha", "derecha": "izquierda"}
ETIQUETAS = {"Left": "izquierda", "Right": "derecha"}
ORDEN = ("ambas", "derecha", "izquierda")   # quién gana si varios disparan a la vez


def lateralidad(etiqueta, volteada=True):
    """Etiqueta de MediaPipe ("Left"/"Right") -> "izquierda"/"derecha" de verdad.

    volteada: si el fotograma se volteó (espejo) antes de analizarlo, como hace el programa.
    """
    mano = ETIQUETAS.get(etiqueta)
    if mano and not volteada:
        mano = CONTRARIA[mano]
    return mano


def asignar_manos(detecciones):
    """[(mano, seguridad, lectura)] -> {mano: lectura}, como mucho una de cada lado.

    Si dos detecciones dicen ser la misma mano, se queda la más segura y la otra pasa a ser
    la contraria (si esa no está ya ocupada)."""
    manos = {}
    for mano, _, lectura in sorted(detecciones, key=lambda d: -d[1]):
        if mano not in MANOS:
            continue
        if mano in manos:
            mano = CONTRARIA[mano]
            if mano in manos:
                continue
        lectura["mano"] = mano
        manos[mano] = lectura
    return manos


def combinar_poses(izq, der):
    """Poses de "las dos manos a la vez": una pose cuenta lo que cuente en la peor de las dos."""
    return {p: min(izq[p], der[p]) for p in izq.keys() & der.keys()
            if not p.startswith("custom:")}


def lectura_doble(izq, der):
    """Lectura para el detector de las dos manos (sus campos de una mano son los de la derecha,
    que no se usan: ese detector no tiene deslizamientos)."""
    return {**der, "mano": "ambas", "izquierda": izq, "derecha": der}


def es_de_una_mano(gesto):
    return gesto.get("mano", "cualquiera") != "ambas"


def es_de_dos_manos(gesto):
    return gesto.get("mano") == "ambas"


class Procesador:
    """Todo lo que se hace con cada fotograma después de MediaPipe. Sin cámara ni reloj: se
    le pasan las lecturas y el instante, así que se puede probar (tests/test_dos_manos.py)."""

    def __init__(self, gestos, deteccion, acciones_delicadas=()):
        self.gestos = gestos  # referencia: los cambios de la interfaz se aplican al momento
        self.detectores = {mano: Detector(gestos, deteccion, acciones_delicadas, es_de_una_mano) for mano in MANOS}
        self.detectores["ambas"] = Detector(gestos, deteccion, acciones_delicadas, es_de_dos_manos)
        self.seguidores = {mano: personalizados.Seguidor() for mano in MANOS}
        self.seguidor_dos = dos_manos.SeguidorDos()
        self.suavizadores = {mano: Suavizador() for mano in (*MANOS, "ambas")}
        self.principal = None
        self.disparo_reciente = False
        self.sostenidos = {}  # id de gesto -> mano que lo disparó (mientras lo mantiene)

    def _personalizados(self):
        """Gestos personalizados que hay que puntuar: poses (las usan también las secuencias)
        y movimientos activos."""
        return [g for g in list(self.gestos) if g.get("personalizado") and (g["tipo"] == "pose" or g["activo"])]

    def _elegir_principal(self, lecturas):
        """La mano que se enseña en la interfaz de una mano (Inicio, práctica, modo pantalla...):
        la de antes si sigue, si no la derecha, si no la izquierda."""
        if self.principal not in lecturas:
            self.principal = next((m for m in ("derecha", "izquierda") if m in lecturas), None)
        return self.principal

    def procesar(self, lecturas, ahora):
        """lecturas: {mano: lectura} (0, 1 o 2 manos). Devuelve un diccionario con:
        disparados (ids de gestos, 0 o 1), poses {mano: poses}, principal (mano o None)."""
        personales = self._personalizados()
        poses = {}
        for mano in MANOS:
            lectura = lecturas.get(mano)
            if lectura is None:
                self.seguidores[mano].vaciar()
                self.suavizadores[mano].reiniciar()
                continue
            crudas = analizar(lectura)
            self.seguidores[mano].anadir(ahora, lectura)
            crudas.update(personalizados.puntuar(lectura, personales, self.seguidores[mano], ahora))
            poses[mano] = crudas

        lectura_ambas = None
        if len(poses) == 2:
            izq, der = lecturas["izquierda"], lecturas["derecha"]
            self.seguidor_dos.anadir(ahora, izq, der)
            crudas = combinar_poses(poses["izquierda"], poses["derecha"])
            crudas.update(dos_manos.puntuar(izq, der, personales, self.seguidor_dos, ahora))
            poses["ambas"] = self.suavizadores["ambas"].actualizar(crudas)
            lectura_ambas = lectura_doble(izq, der)
        else:
            self.seguidor_dos.vaciar()
            self.suavizadores["ambas"].reiniciar()
        for mano in MANOS:
            if mano in poses:
                poses[mano] = self.suavizadores[mano].actualizar(poses[mano])

        disparados = self._detectar({**lecturas, "ambas": lectura_ambas}, poses, ahora)
        self.disparo_reciente = any(d.disparo_reciente for d in self.detectores.values())
        if self.disparo_reciente:
            # Tras un gesto (o durante su pausa) los movimientos empiezan de cero
            for seguidor in (*self.seguidores.values(), self.seguidor_dos):
                seguidor.vaciar()
        return {"disparados": disparados, "poses": poses, "principal": self._elegir_principal(lecturas)}

    def progreso(self, ahora):
        """(id, fracción) del gesto mantenido más avanzado de todas las manos, o (None, 0.0)."""
        return max((d.progreso(ahora) for d in self.detectores.values()), key=lambda p: (p[0] is not None, p[1]))

    def _detectar(self, lecturas, poses, ahora):
        por_id = {g["id"]: g for g in list(self.gestos)}
        # Gestos que la mano que los hizo ya no mantiene: se pueden volver a hacer con otra
        for gesto_id, mano in list(self.sostenidos.items()):
            gesto = por_id.get(gesto_id)
            if gesto is None or not self.detectores[mano].mantiene(gesto, ahora):
                del self.sostenidos[gesto_id]

        disparados, quien, pausa = [], None, 0.0
        for mano in ORDEN:
            detector = self.detectores[mano]
            if disparados:
                detector.bloquear(ahora, pausa)  # otra mano ya ha disparado en este fotograma
            resultado = detector.actualizar(lecturas.get(mano), poses.get(mano, {}), ahora)
            if resultado and self.sostenidos.get(resultado[0], mano) != mano:
                # Lo sigue haciendo la mano que lo disparó: no es un gesto nuevo
                detector.gastar(por_id[resultado[0]], ahora)
                resultado = []
            if resultado and not disparados:
                disparados, quien, pausa = resultado, mano, detector.pausa_hasta - ahora
        if disparados:
            self.sostenidos[disparados[0]] = quien
            for mano, detector in self.detectores.items():
                if mano != quien:
                    detector.bloquear(ahora, pausa)
        return disparados
