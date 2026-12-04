"""Pellizco robusto (pulgar + otro dedo) a partir de los 21 puntos de MediaPipe.

Cómo se mide
- En 3D (los «world landmarks» de MediaPipe, en metros y centrados en la mano), no en la
  imagen: así no cambia al girar la mano ni al acercarla o alejarla de la cámara. Si no hay
  puntos 3D se usa la imagen (2D) como respaldo.
- Entre las YEMAS, no entre las puntas: la yema está un poco antes de la punta (el contacto
  real del pellizco). Normalizado por el tamaño de la mano (muñeca a base del corazón).
- Fuerza continua de 0 a 1 entre tu valor «abierto» y tu valor «cerrado» (calibrados).

Máquina de estados (con histéresis y retardos para que no rebote)
    abierto -> acercando -> pellizco (confirmado tras `confirmar` s) -> mantenido -> soltar
Eventos: ("pellizco_inicio", t), ("pellizco_mantenido", t, duracion), ("pellizco_fin", t, duracion).

Falsos positivos que se descartan para EMPEZAR un pellizco: puño, poca confianza, puntos que
tiemblan y mano de canto (la medida no es fiable). Si estando pellizcado se pierde la mano un
instante (el pulgar tapa al índice), se mantiene el estado unos fotogramas antes de soltar.

Preparado para pellizcos con otros dedos (corazón, anular, meñique): Pellizco(dedo="corazon").
Ahora solo se usa el del índice.
"""
import math
from collections import deque

from motor.caracteristicas import estado_dedos

# Punta y articulación anterior de cada dedo (la yema está entre las dos, cerca de la punta)
DEDOS = {"indice": (8, 7), "corazon": (12, 11), "anular": (16, 15), "menique": (20, 19)}
PULGAR = (4, 3)
YEMA = 0.3            # la yema: un 30 % del camino desde la punta hacia la articulación

# Valores por defecto (distancia entre yemas / tamaño de la mano). Se calibran por cámara.
ABIERTO = 0.95        # dedos bien separados
CERRADO = 0.18        # yemas tocándose (las yemas no llegan a 0: tienen grosor)
ENTRAR = 0.72         # fuerza para empezar el pellizco
SALIR = 0.45          # fuerza por debajo de la que se suelta (menor: histéresis)
ACERCANDO = 0.3       # fuerza desde la que se considera que te estás acercando
CONFIRMAR = 0.05      # segundos que tiene que durar el pellizco para contar (sin rebotes)
SOLTAR = 0.06         # segundos por debajo de SALIR para soltar
GRACIA = 0.25         # segundos sin mano que se mantiene un pellizco (oclusión)
CONFIANZA_MINIMA = 0.6
CANTO = 0.28          # |normal de la palma hacia la cámara| por debajo de esto: mano de canto
TEMBLOR = 0.06        # vaivén de la distancia por fotograma (últimos 6) que se tolera
SUAVIZADO = 0.5       # mezcla con el valor anterior (quita el temblor de la fuerza)


def _mezcla(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def _xyz(p):
    return (p[0], p[1], p[2] if len(p) > 2 else 0.0)


def yema(puntos, punta, anterior):
    """Posición de la yema: un poco antes de la punta, hacia la articulación anterior."""
    return _mezcla(_xyz(puntos[punta]), _xyz(puntos[anterior]), YEMA)


def distancia_yemas(lectura, dedo="indice"):
    """(distancia normalizada, "3d" o "2d") entre la yema del pulgar y la del dedo."""
    punta, anterior = DEDOS[dedo]
    mundo = lectura.get("mundo")
    if mundo:
        tamano = math.dist(_xyz(mundo[0]), _xyz(mundo[9])) or 1e-6
        return math.dist(yema(mundo, *PULGAR), yema(mundo, punta, anterior)) / tamano, "3d"
    # Respaldo 2D: en la imagen, corrigiendo la proporción (los puntos van de 0 a 1 en x y en y)
    aspecto = lectura.get("aspecto", 16 / 9)
    pts = [(p[0] * aspecto, p[1], 0.0) for p in lectura["puntos"]]
    tamano = math.dist(pts[0], pts[9]) or 1e-6
    return math.dist(yema(pts, *PULGAR), yema(pts, punta, anterior)) / tamano, "2d"


def punto_contacto(puntos, dedo="indice"):
    """(x, y) en la imagen del punto medio entre las dos yemas: donde va el puntero."""
    punta, anterior = DEDOS[dedo]
    a, b = yema(puntos, *PULGAR), yema(puntos, punta, anterior)
    return (a[0] + b[0]) / 2, (a[1] + b[1]) / 2


def de_canto(mundo):
    """Cuánto mira la palma a la cámara (0 = de canto, 1 = de frente). Con los puntos 3D: el
    eje z de la normal del plano muñeca - base del índice - base del meñique."""
    if not mundo:
        return 1.0
    w, i, m = _xyz(mundo[0]), _xyz(mundo[5]), _xyz(mundo[17])
    a = (i[0] - w[0], i[1] - w[1], i[2] - w[2])
    b = (m[0] - w[0], m[1] - w[1], m[2] - w[2])
    n = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    largo = math.sqrt(sum(c * c for c in n)) or 1e-9
    return abs(n[2]) / largo


def es_puno(mundo):
    """Puño: los cuatro dedos largos cerrados (el índice incluido). En un pellizco el índice
    está estirado o medio doblado, nunca cerrado del todo con los demás."""
    if not mundo:
        return False
    dedos = estado_dedos(mundo)
    return all(dedos[d] == "cerrado" for d in ("indice", "corazon", "anular", "menique"))


def fuerza(distancia, abierto=ABIERTO, cerrado=CERRADO):
    """0 con los dedos abiertos, 1 con las yemas tocándose (lineal entre tus dos valores)."""
    recorrido = max(0.05, abierto - cerrado)
    return min(1.0, max(0.0, (abierto - distancia) / recorrido))


def opciones_desde(config_modo):
    """Valores del pellizco de config["modo_pantalla"] (con los por defecto si faltan)."""
    entrar = config_modo.get("pellizco_entrar", ENTRAR)
    return {
        "abierto": config_modo.get("pellizco_abierto", ABIERTO),
        "cerrado": config_modo.get("pellizco_cerrado", CERRADO),
        "entrar": entrar,
        "salir": min(config_modo.get("pellizco_salir", SALIR), entrar - 0.1),
        "confirmar": config_modo.get("pellizco_confirmar", CONFIRMAR),
    }


class Pellizco:
    """Estado del pellizco del pulgar con un dedo, fotograma a fotograma."""

    def __init__(self, dedo="indice", opciones=None):
        self.dedo = dedo
        self.opciones = opciones if opciones is not None else {}
        self.reiniciar()

    def reiniciar(self):
        self.estado = "abierto"     # "abierto", "acercando", "pellizco", "mantenido"
        self.fuerza = 0.0
        self.distancia = None
        self.fiable = True
        self.motivo = None          # por qué no es fiable: "puno", "confianza", "canto", "temblor"
        self.metodo = None          # "3d" o "2d"
        self.desde = None           # desde cuándo se cumple la condición de entrar o salir
        self.inicio = None          # cuándo empezó el pellizco confirmado
        self.ultima = None          # última lectura con mano
        self._historia = deque(maxlen=6)

    @property
    def pellizcando(self):
        return self.estado in ("pellizco", "mantenido")

    def _op(self):
        return opciones_desde(self.opciones)

    def actualizar(self, lectura, ahora, permitido=True):
        """Una lectura (o None sin mano). Devuelve la lista de eventos. Con permitido=False
        no puede EMPEZAR un pellizco (p. ej. porque el pulgar está más cerca de otro dedo)."""
        op = self._op()
        eventos = []
        if lectura is None:
            # Oclusión: un pellizco se mantiene un momento (el pulgar suele tapar al índice)
            if self.pellizcando and self.ultima is not None and ahora - self.ultima <= GRACIA:
                eventos.append(("pellizco_mantenido", ahora, ahora - self.inicio))
                self.estado = "mantenido"
                return eventos
            if self.pellizcando:
                eventos.append(("pellizco_fin", ahora, ahora - self.inicio))
            self.reiniciar()
            return eventos
        self.ultima = ahora
        distancia, self.metodo = distancia_yemas(lectura, self.dedo)
        self._historia.append(distancia)
        bruta = fuerza(distancia, op["abierto"], op["cerrado"])
        # Fuerza: sube sin retraso (el clic no se hace esperar; los picos sueltos ya los filtra
        # el tiempo de confirmación) y baja suavizada (el aro no tiembla al abrir)
        self.fuerza = bruta if bruta >= self.fuerza else self.fuerza * SUAVIZADO + bruta * (1 - SUAVIZADO)
        self.distancia = distancia

        # ¿Se puede confiar en la medida para EMPEZAR un pellizco?
        mundo = lectura.get("mundo")
        self.motivo = None
        if lectura.get("confianza", 1.0) < CONFIANZA_MINIMA:
            self.motivo = "confianza"
        elif es_puno(mundo):
            self.motivo = "puno"
        elif de_canto(mundo) < CANTO:
            self.motivo = "canto"
        elif len(self._historia) >= 4 and _vaiven(self._historia) > TEMBLOR and self.fuerza < 0.95:
            self.motivo = "temblor"   # (con las yemas ya tocándose no importa cómo se llegó)
        elif not permitido:
            self.motivo = "otro_dedo"
        self.fiable = self.motivo is None

        if not self.pellizcando:
            if self.fuerza >= op["entrar"] and self.fiable:
                self.desde = self.desde if self.desde is not None else ahora
                if ahora - self.desde >= op["confirmar"]:
                    self.estado, self.inicio, self.desde = "pellizco", ahora, None
                    eventos.append(("pellizco_inicio", ahora))
                    return eventos
            else:
                self.desde = None
            self.estado = "acercando" if self.fuerza >= ACERCANDO and self.fiable else "abierto"
        else:
            # Para soltar se usa la fuerza sin suavizar (que no se quede pegado) y un retardo
            if bruta < op["salir"]:
                self.desde = self.desde if self.desde is not None else ahora
                if ahora - self.desde >= SOLTAR:
                    eventos.append(("pellizco_fin", ahora, ahora - self.inicio))
                    self.estado, self.inicio, self.desde = "abierto", None, None
                    self.estado = "acercando" if self.fuerza >= ACERCANDO else "abierto"
                    return eventos
            else:
                self.desde = None
            self.estado = "mantenido"
            eventos.append(("pellizco_mantenido", ahora, ahora - self.inicio))
        return eventos


def _vaiven(valores):
    """Cuánto va y viene la medida, por fotograma: el recorrido total menos el cambio neto.
    Cerrar los dedos de golpe (un cambio grande pero en una dirección) da 0; unos puntos que
    tiemblan o saltan arriba y abajo dan mucho."""
    valores = list(valores)
    recorrido = sum(abs(b - a) for a, b in zip(valores, valores[1:]))
    return (recorrido - abs(valores[-1] - valores[0])) / (len(valores) - 1)


class Estabilizador:
    """El punto del puntero mientras se pellizca: al subir la fuerza el puntero va más
    despacio, y al confirmar el pellizco se queda congelado hasta que la mano se mueve más
    de `umbral` píxeles. Así cerrar los dedos no desplaza el sitio donde querías hacer clic."""

    FRENO = 0.85     # con fuerza 1, el puntero solo avanza un 15 % de lo que se mueve la mano
    RECUPERAR = 0.35   # con los dedos abiertos, lo que se acerca cada fotograma al sitio de la mano

    def __init__(self, umbral=14):
        self.umbral = umbral
        self.posicion = None
        self.destino_anterior = None
        self.congelado = None    # punto donde se confirmó el pellizco
        self.mano_congelada = None
        self.soltado = False     # ya se ha superado el umbral: arrastrando

    def actualizar(self, destino, fuerza, pellizcando):
        if self.posicion is None:
            self.posicion = self.destino_anterior = destino
            return destino
        if pellizcando:
            self.destino_anterior = destino
            if self.congelado is None:
                # Se congela donde está el puntero; el arrastre se mide desde donde estaba la
                # MANO en ese momento (el freno pudo dejar el puntero algo atrás: sin saltos)
                self.congelado, self.mano_congelada, self.soltado = self.posicion, destino, False
            dx, dy = destino[0] - self.mano_congelada[0], destino[1] - self.mano_congelada[1]
            if not self.soltado:
                if math.hypot(dx, dy) <= self.umbral:
                    return self.congelado
                self.soltado = True   # se mueve de verdad: arrastre
            self.posicion = (self.congelado[0] + dx, self.congelado[1] + dy)
            return self.posicion
        self.congelado, self.soltado = None, False
        anterior = self.destino_anterior or destino
        self.destino_anterior = destino
        # (raíz: frena pronto, en cuanto empiezas a juntar los dedos)
        freno = self.FRENO * math.sqrt(min(1.0, max(0.0, (fuerza - ACERCANDO) / (1 - ACERCANDO))))
        # Lo que se ha movido la mano, multiplicado por (1 - freno): con los dedos casi
        # juntos el puntero avanza poco (precisión). Al volver a abrirlos, recupera en unos
        # fotogramas el sitio de la mano (sin saltos)
        recuperar = self.RECUPERAR if freno == 0 else 0.0
        x = self.posicion[0] + (destino[0] - anterior[0]) * (1 - freno)
        y = self.posicion[1] + (destino[1] - anterior[1]) * (1 - freno)
        x += (destino[0] - x) * recuperar
        y += (destino[1] - y) * recuperar
        self.posicion = (x, y)
        return self.posicion

    @property
    def arrastrando(self):
        return self.congelado is not None and self.soltado


class CalibradorPellizco:
    """Calibración guiada: mano abierta un segundo y luego varios pellizcos (3). Mide tus
    valores reales de «abierto» y «cerrado» y propone los umbrales.

    Se le pasa la distancia entre yemas (o None sin mano) en cada fotograma; devuelve
    {"paso": "abrir"/"pellizcar", "progreso", "estado", "hechos", "resultado"}."""

    QUIETO = 1.0         # segundos con la mano abierta y quieta
    TOLERANCIA = 0.08
    PELLIZCOS = 3
    DIFERENCIA = 0.25    # mínima entre abierto y cerrado para que valga
    LIMITE = 40          # segundos para terminar (si no, se cancela)

    def __init__(self, ahora):
        self.inicio = ahora
        self.paso = "abrir"
        self.muestras = []
        self.abierto = None
        self.minimos = []       # distancia mínima de cada pellizco
        self._bajando = None    # mínimo del pellizco en curso
        self.estado = "midiendo"
        self.resultado = None
        self.umbrales = None    # (pulsar, soltar) en distancia, por compatibilidad

    def actualizar(self, distancia, ahora):
        if self.estado == "midiendo":
            if ahora - self.inicio > self.LIMITE:
                self.estado = "cancelado"
            elif distancia is not None and self.paso == "abrir":
                media = sum(d for _, d in self.muestras) / len(self.muestras) if self.muestras else distancia
                if distancia < 0.45 or abs(distancia - media) > self.TOLERANCIA:
                    self.muestras = []
                if distancia >= 0.45:
                    self.muestras.append((ahora, distancia))
                if self.muestras and ahora - self.muestras[0][0] >= self.QUIETO:
                    self.abierto = sum(d for _, d in self.muestras) / len(self.muestras)
                    self.paso, self.muestras = "pellizcar", []
            elif distancia is not None:
                # Un pellizco: baja por debajo de la mitad del recorrido y vuelve a subir
                mitad = self.abierto * 0.5
                if distancia < mitad:
                    self._bajando = distancia if self._bajando is None else min(self._bajando, distancia)
                elif self._bajando is not None and distancia > self.abierto * 0.65:
                    self.minimos.append(self._bajando)
                    self._bajando = None
                    if len(self.minimos) >= self.PELLIZCOS:
                        self._terminar()
        progreso = 0.0
        if self.paso == "abrir" and self.muestras:
            progreso = min(1.0, (ahora - self.muestras[0][0]) / self.QUIETO)
        elif self.paso == "pellizcar":
            progreso = len(self.minimos) / self.PELLIZCOS
        return {"paso": self.paso, "progreso": progreso, "estado": self.estado,
                "hechos": len(self.minimos), "total": self.PELLIZCOS, "resultado": self.resultado}

    def _terminar(self):
        minimos = sorted(self.minimos)
        cerrado = minimos[len(minimos) // 2]   # la mediana: un pellizco raro no estropea nada
        if self.abierto - cerrado < self.DIFERENCIA:
            self.estado = "fallido"
            return
        self.resultado = {"pellizco_abierto": round(self.abierto, 3), "pellizco_cerrado": round(cerrado, 3),
                          "pellizco_entrar": ENTRAR, "pellizco_salir": SALIR}
        recorrido = self.abierto - cerrado
        self.umbrales = (round(self.abierto - ENTRAR * recorrido, 3), round(self.abierto - SALIR * recorrido, 3))
        self.estado = "terminado"


class PruebaPellizco:
    """Test medible: 20 pellizcos a propósito y luego 30 segundos moviendo la mano sin pellizcar.

    Un «intento» es cada vez que la fuerza pasa de 0,5 y vuelve a bajar; si en ese intento hubo
    pellizco_inicio cuenta como detectado, si no, como perdido. En la segunda parte, cada
    pellizco_inicio es un falso disparo."""

    INTENTOS = 20
    SIN_PELLIZCAR = 30.0
    MARCA = 0.5

    def __init__(self, ahora):
        self.fase = "pellizcos"     # "pellizcos", "libre" o "terminado"
        self.inicio_fase = ahora
        self.detectados = 0
        self.perdidos = 0
        self.falsos = 0
        self.latencias = []         # segundos desde la captura hasta el evento
        self._en_intento = False
        self._detectado = False

    def actualizar(self, fuerza, eventos, ahora, latencia=None):
        inicio = any(e[0] == "pellizco_inicio" for e in eventos)
        if inicio and latencia is not None:
            self.latencias.append(latencia)
        if self.fase == "pellizcos":
            if fuerza >= self.MARCA:
                self._en_intento = True
            self._detectado = self._detectado or inicio
            if self._en_intento and fuerza < self.MARCA * 0.6:
                if self._detectado:
                    self.detectados += 1
                else:
                    self.perdidos += 1
                self._en_intento = self._detectado = False
                if self.detectados + self.perdidos >= self.INTENTOS:
                    self.fase, self.inicio_fase = "libre", ahora
        elif self.fase == "libre":
            if inicio:
                self.falsos += 1
            if ahora - self.inicio_fase >= self.SIN_PELLIZCAR:
                self.fase = "terminado"
        return self.resumen(ahora)

    def resumen(self, ahora):
        restante = max(0.0, self.SIN_PELLIZCAR - (ahora - self.inicio_fase)) if self.fase == "libre" else None
        latencia = sorted(self.latencias)[len(self.latencias) // 2] if self.latencias else None
        return {"fase": self.fase, "detectados": self.detectados, "perdidos": self.perdidos,
                "falsos": self.falsos, "intentos": self.detectados + self.perdidos, "total": self.INTENTOS,
                "restante": restante, "latencia": latencia}
