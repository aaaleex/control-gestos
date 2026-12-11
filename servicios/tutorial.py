"""Lógica del tutorial de primera vez, sin Qt (se prueba sin pantalla: tests/test_tutorial.py).

- Los pasos y su orden, y el progreso guardado para poder seguir donde se dejó.
- Luz y distancia: cómo de bien está cada una y cuándo llevan un rato bien (avance solo).
- Lecciones: qué gestos se aprenden según el perfil, el progreso de cada uno (con el mismo
  detector que el programa de verdad), cuándo alguien se ha atascado y qué pista darle.
- La lista de «Primeros pasos» de Inicio.
"""
import copy

from motor import calidad_imagen, calidad_mano
from motor.detector import Detector, umbral_pose
from motor.movimiento import umbral_movimiento
from nucleo.config import buscar_gesto, completar_gesto

# (clave, nombre en el indicador de pasos)
PASOS = [
    ("bienvenida", "Hola"),
    ("camara", "Cámara"),
    ("luz", "Luz"),
    ("perfil", "Para qué"),
    ("gestos", "Gestos"),
    ("prueba", "Pruébalo"),
    ("bandeja", "Dónde vive"),
    ("final", "Listo"),
]
CLAVES = [clave for clave, _ in PASOS]
CON_CAMARA = {"camara", "luz", "gestos", "prueba"}

# ---------- Progreso (config["interfaz"]["tutorial_progreso"]) ----------

PROGRESO_VACIO = {"paso": "", "perfil": "", "aprendidos": []}


def progreso(interfaz):
    datos = interfaz.get("tutorial_progreso")
    if not isinstance(datos, dict):
        datos = {}
    resultado = copy.deepcopy(PROGRESO_VACIO)
    resultado.update({k: v for k, v in datos.items() if k in PROGRESO_VACIO})
    if resultado["paso"] not in CLAVES:
        resultado["paso"] = ""
    return resultado


def guardar_progreso(interfaz, paso, perfil, aprendidos):
    interfaz["tutorial_progreso"] = {"paso": paso, "perfil": perfil or "", "aprendidos": list(aprendidos)}


def borrar_progreso(interfaz):
    interfaz["tutorial_progreso"] = copy.deepcopy(PROGRESO_VACIO)


def se_puede_reanudar(interfaz):
    """¿Se dejó a medias (más allá de la bienvenida y sin llegar al final)?"""
    paso = progreso(interfaz)["paso"]
    return paso not in ("", "bienvenida", "final")


# ---------- Luz y distancia ----------

SEGUNDOS_ESTABLE = 1.5
ESCALA_DISTANCIA = calidad_mano.MUY_CERCA * 1.25   # palma que llena la escala lejos → cerca


def estado_luz(calidad):
    """("bien" | "oscura" | "quemada" | "contraluz" | None, nivel 0-1) de calidad_imagen."""
    if not calidad:
        return None, 0.0
    nivel = max(0.0, min(1.0, calidad.get("brillo", 0.0) / 255))
    for aviso in ("oscura", "quemada", "contraluz"):
        if aviso in calidad.get("avisos", ()):
            return aviso, nivel
    return "bien", nivel


def zonas_luz():
    """Dónde empieza y acaba la luz buena en la escala 0-1 del medidor."""
    return calidad_imagen.OSCURA / 255, calidad_imagen.MUY_CLARA / 255


def zonas_distancia():
    return calidad_mano.MUY_LEJOS / ESCALA_DISTANCIA, calidad_mano.MUY_CERCA / ESCALA_DISTANCIA


def estado_distancia(lectura):
    """("sin_mano" | "lejos" | "cerca" | "cortada" | "bien", posición 0-1 en la escala lejos → cerca),
    con la misma medida que el modo pantalla (motor/calidad_mano.py)."""
    if not lectura:
        return "sin_mano", 0.0
    datos = calidad_mano.evaluar(lectura)
    posicion = max(0.0, min(1.0, datos["palma"] / ESCALA_DISTANCIA))
    if datos["distancia"] != "bien":
        return datos["distancia"], posicion
    return ("cortada" if datos["cortada"] else "bien"), posicion


class Estabilidad:
    """Una condición que tiene que cumplirse sin cortes un rato para darla por buena."""

    def __init__(self, segundos=SEGUNDOS_ESTABLE):
        self.segundos = segundos
        self.desde = None

    def reiniciar(self):
        self.desde = None

    def actualizar(self, cumple, ahora):
        if not cumple:
            self.desde = None
            return False
        if self.desde is None:
            self.desde = ahora
        return ahora - self.desde >= self.segundos

    def fraccion(self, ahora):
        if self.desde is None:
            return 0.0
        return min(1.0, (ahora - self.desde) / self.segundos) if self.segundos > 0 else 1.0


# ---------- Lecciones ----------

LECCIONES = {
    "musica": ["pulgar_arriba", "victoria", "deslizar_derecha"],
    "presentaciones": ["victoria", "deslizar_derecha", "deslizar_izquierda"],
    "ventanas": ["ok", "open_palm__closed_fist", "deslizar_abajo"],
    "ninguno": ["pulgar_arriba", "deslizar_derecha"],
}
NOMBRES_CORTOS = {"pulgar_arriba": "Pulgar arriba", "victoria": "Victoria", "ok": "OK",
                  "open_palm__closed_fist": "Palma → puño", "deslizar_derecha": "Deslizar →",
                  "deslizar_izquierda": "Deslizar ←", "deslizar_abajo": "Deslizar ↓"}
# El escenario simulado de «Pruébalo»
ESCENARIOS = {"musica": "musica", "presentaciones": "diapositivas", "ventanas": "ventanas", "ninguno": "musica"}

AYUDA_TRAS = 6.0     # segundos sin conseguirlo: se da una pista
SALTAR_TRAS = 12.0   # y aquí se destaca «Saltar este gesto»

# Cómo se hace cada gesto (una frase) y qué decir si no sale
COMO_SE_HACE = {
    "Thumb_Up": "Cierra el puño y levanta el pulgar. Mantenlo un momento.",
    "Thumb_Down": "Cierra el puño y apunta el pulgar hacia abajo. Mantenlo un momento.",
    "Victory": "Levanta el índice y el corazón en forma de V. Mantenla un momento.",
    "OK": "Junta las puntas del pulgar y el índice; los otros dedos, estirados.",
    "Open_Palm": "Abre la mano con la palma hacia la cámara.",
    "Closed_Fist": "Cierra el puño mirando a la cámara.",
    "Pointing_Up": "Levanta solo el dedo índice.",
    "Pellizco": "Junta las puntas del pulgar y el índice.",
    "secuencia": "Enseña la palma abierta y luego cierra el puño.",
    "horizontal": "Con la mano abierta, muévela de lado a lado de un golpe.",
    "vertical": "Con la mano abierta, muévela de arriba abajo de un golpe.",
}
PISTAS = {
    "sin_mano": "Pon la mano delante de la cámara",
    "lejos": "Acércate un poco más a la cámara",
    "cerca": "Aléjate un poco: la mano casi no cabe",
    "cortada": "Centra la mano: se sale de la imagen",
    "Thumb_Up": "Cierra bien los otros dedos y deja solo el pulgar arriba",
    "Thumb_Down": "Cierra bien los otros dedos y deja solo el pulgar abajo",
    "Victory": "Separa bien el índice y el corazón, con la palma hacia la cámara",
    "OK": "Haz un círculo con el pulgar y el índice, con la palma hacia la cámara",
    "Open_Palm": "Con la palma hacia la cámara y los dedos separados",
    "Closed_Fist": "Cierra el puño del todo, mirando a la cámara",
    "Pointing_Up": "Deja solo el índice estirado",
    "Pellizco": "Junta del todo las puntas del pulgar y el índice",
    "secuencia": "Primero la palma abierta un momento; luego cierra el puño",
    "movimiento": "Más rápido y más largo: de un lado a otro de la imagen",
    "direccion": "En línea recta, sin subir ni bajar la mano",
}


def lecciones_de(perfil, config):
    """Los gestos (copias listas para el detector) que se aprenden con ese perfil."""
    gestos = []
    for gesto_id in LECCIONES.get(perfil, LECCIONES["ninguno"]):
        gesto = buscar_gesto(config, gesto_id)
        if gesto is not None:
            gestos.append(copia_para_practicar(gesto))
    return gestos


def copia_para_practicar(gesto):
    """Copia del gesto, activada y sin pausa larga: solo se usa para reconocerlo aquí."""
    copia = completar_gesto(copy.deepcopy(gesto))
    copia["activo"] = True
    copia["mano"] = "cualquiera"
    return copia


def como_se_hace(gesto):
    if gesto["tipo"] == "pose":
        return COMO_SE_HACE.get(gesto["pose"], COMO_SE_HACE["Open_Palm"])
    if gesto["tipo"] == "secuencia":
        return COMO_SE_HACE["secuencia"]
    return COMO_SE_HACE["vertical" if gesto.get("movimiento") in ("arriba", "abajo") else "horizontal"]


def es_estatico(gesto):
    return gesto["tipo"] == "pose"


class Leccion:
    """Aprender UN gesto: cuánto falta, si ya está, si alguien se ha atascado y qué decirle.

    Usa el mismo detector que el programa (motor/detector.py), con una copia del gesto: lo
    que aquí sale bien, sale bien después."""

    def __init__(self, gesto, deteccion, ahora):
        self.gesto = gesto
        self.detector = Detector([gesto], deteccion)
        self.inicio = ahora
        self.hecho = False
        self.progreso = 0.0
        self.pista = None
        self.ultima_lectura = None

    def reiniciar(self, ahora):
        self.detector.reiniciar()
        self.inicio = ahora
        self.hecho = False
        self.progreso = 0.0
        self.pista = None

    def actualizar(self, lectura, poses, ahora):
        """Un fotograma. Devuelve True la vez que se consigue."""
        if self.hecho:
            return False
        self.ultima_lectura = lectura
        disparados = self.detector.actualizar(lectura, poses or {}, ahora)
        if disparados:
            self.hecho = True
            self.progreso = 1.0
            self.pista = None
            return True
        self.progreso = self._progreso(lectura, poses or {}, ahora)
        self.pista = self._pista(lectura, poses or {}) if self.atascado(ahora) else None
        return False

    def atascado(self, ahora):
        return not self.hecho and ahora - self.inicio >= AYUDA_TRAS

    def ofrecer_saltar(self, ahora):
        return not self.hecho and ahora - self.inicio >= SALTAR_TRAS

    def _progreso(self, lectura, poses, ahora):
        if lectura is None:
            return 0.0
        tipo = self.gesto["tipo"]
        if tipo == "pose":
            gesto_id, fraccion = self.detector.progreso(ahora)
            return fraccion if gesto_id == self.gesto["id"] else 0.0
        if tipo == "secuencia":
            desde = poses.get(self.gesto["desde"], 0) >= umbral_pose(self.gesto["sensibilidad"])
            return 0.5 if desde or self.progreso >= 0.5 else 0.0
        dx, dy = self.detector.trayectoria.desplazamiento()
        avance = {"derecha": dx, "izquierda": -dx, "abajo": dy, "arriba": -dy}.get(self.gesto.get("movimiento"), 0)
        return max(0.0, min(0.95, avance / umbral_movimiento(self.gesto["sensibilidad"])))

    def _pista(self, lectura, poses):
        distancia, _ = estado_distancia(lectura)
        if distancia != "bien":
            return distancia
        tipo = self.gesto["tipo"]
        if tipo == "pose":
            return self.gesto["pose"] if self.gesto["pose"] in PISTAS else "Open_Palm"
        if tipo == "secuencia":
            return "secuencia"
        dx, dy = self.detector.trayectoria.desplazamiento()
        horizontal = self.gesto.get("movimiento") in ("derecha", "izquierda")
        torcido = abs(dy) > abs(dx) if horizontal else abs(dx) > abs(dy)
        return "direccion" if torcido and max(abs(dx), abs(dy)) > 0.6 else "movimiento"


class Curso:
    """Las lecciones de un perfil, una detrás de otra (se pueden saltar)."""

    def __init__(self, gestos, deteccion, ahora, aprendidos=()):
        self.gestos = gestos
        self.deteccion = deteccion
        self.aprendidos = [g for g in aprendidos if any(x["id"] == g for x in gestos)]
        self.saltados = []
        self.indice = 0
        while self.indice < len(gestos) and gestos[self.indice]["id"] in self.aprendidos:
            self.indice += 1
        self.leccion = self._crear(ahora)

    def _crear(self, ahora):
        return Leccion(self.gestos[self.indice], self.deteccion, ahora) if not self.terminado else None

    @property
    def terminado(self):
        return self.indice >= len(self.gestos)

    @property
    def actual(self):
        return None if self.terminado else self.gestos[self.indice]

    def actualizar(self, lectura, poses, ahora):
        """True la vez que se consigue el gesto de ahora (luego hay que llamar a siguiente)."""
        if self.leccion is None:
            return False
        if self.leccion.actualizar(lectura, poses, ahora):
            if self.actual["id"] not in self.aprendidos:
                self.aprendidos.append(self.actual["id"])
            return True
        return False

    def siguiente(self, ahora, saltar=False):
        if self.terminado:
            return
        if saltar and self.actual["id"] not in self.aprendidos:
            self.saltados.append(self.actual["id"])
        self.indice += 1
        self.leccion = self._crear(ahora)

    def ir_a(self, indice, ahora):
        self.indice = max(0, min(indice, len(self.gestos)))
        self.leccion = self._crear(ahora)


class Escenario:
    """Lo que se reconoce en «Pruébalo»: todos los gestos del perfil a la vez, con sus pausas
    y repeticiones de verdad, pero sin ejecutar nada (la interfaz solo lo dibuja)."""

    def __init__(self, gestos, deteccion):
        self.gestos = gestos
        self.detector = Detector(gestos, deteccion)

    def actualizar(self, lectura, poses, ahora):
        """Las acciones que «pasarían» en este fotograma (0 o 1)."""
        return [buscar_por_id(self.gestos, g) for g in self.detector.actualizar(lectura, poses or {}, ahora)]


def buscar_por_id(gestos, gesto_id):
    return next((g for g in gestos if g["id"] == gesto_id), None)


def perfil_actual(config):
    """El perfil que coincide con los gestos activos ahora ("ninguno" si no es ninguno)."""
    from servicios.presets import PRESETS
    activos = {g["id"] for g in config["gestos"] if g["activo"] and g.get("predefinido")}
    for clave, preset in PRESETS.items():
        if activos == set(preset["gestos"]):
            return clave
    return "ninguno"


# ---------- Primeros pasos (config["interfaz"]["primeros_pasos"]) ----------

PRIMEROS_PASOS = [
    ("probar_gesto", "Haz un gesto con el reconocimiento activado", "hand"),
    ("crear_gesto", "Crea tu propio gesto", "plus"),
    ("estadisticas", "Mira tus estadísticas", "chart-column"),
]
PRIMEROS_PASOS_VACIO = {"visible": False, "cerrada": False, "hechos": []}


def primeros_pasos(interfaz):
    datos = interfaz.get("primeros_pasos")
    if not isinstance(datos, dict):
        datos = {}
    resultado = copy.deepcopy(PRIMEROS_PASOS_VACIO)
    resultado.update({k: v for k, v in datos.items() if k in PRIMEROS_PASOS_VACIO})
    validas = {clave for clave, *_ in PRIMEROS_PASOS}
    resultado["hechos"] = [h for h in resultado["hechos"] if h in validas]
    return resultado


def mostrar_primeros_pasos(interfaz):
    """Al terminar (o saltar) el tutorial la primera vez: aparece la lista en Inicio."""
    datos = primeros_pasos(interfaz)
    if not datos["cerrada"] and not completos(datos):
        datos["visible"] = True
    interfaz["primeros_pasos"] = datos


def marcar_paso(interfaz, clave):
    """Marca un primer paso como hecho. Devuelve True si ha cambiado algo. Al completarlos
    todos, la lista se oculta para siempre."""
    datos = primeros_pasos(interfaz)
    if clave in datos["hechos"] or clave not in {c for c, *_ in PRIMEROS_PASOS}:
        return False
    datos["hechos"].append(clave)
    if completos(datos):
        datos["visible"] = False
    interfaz["primeros_pasos"] = datos
    return True


def completos(datos):
    return len(set(datos["hechos"])) >= len(PRIMEROS_PASOS)


def cerrar_primeros_pasos(interfaz):
    datos = primeros_pasos(interfaz)
    datos["visible"] = False
    datos["cerrada"] = True
    interfaz["primeros_pasos"] = datos
