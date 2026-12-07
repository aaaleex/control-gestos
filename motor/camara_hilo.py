"""Hilo de cámara y reconocimiento, separado de la interfaz para que no se bloquee.

Envía a la interfaz (con señales de Qt) cada fotograma, lo que detecta y los
gestos que se disparan. Las acciones NO se ejecutan aquí: se ejecutan en el hilo
de la interfaz, que es quien decide si toca hacerlo.

Desactivado, el hilo duerme esperando un aviso: cámara liberada y CPU casi a cero.

Cada fotograma: cámara -> MediaPipe -> estabilizador (motor/seguimiento.py: descarta saltos
imposibles, suaviza y mantiene la mano un instante si se pierde) -> gestos. El esqueleto NO
se pinta sobre la imagen: la interfaz lo dibuja en su propia capa con la señal `esqueletos`.
"""
import threading
import time

from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from nucleo import acciones
from motor.caracteristicas import etiqueta_principal, num_dedos
from motor.manos import Procesador
from motor.seguimiento import Diagnostico, Estabilizador


def crear_procesador(config):
    # Guarda referencias a la lista de gestos: los cambios de la interfaz
    # (activar un gesto, cambiar su sensibilidad...) se aplican al momento
    return Procesador(config["gestos"], config["deteccion"], acciones.es_delicada)


class HiloCamara(QThread):
    fotograma = Signal(QImage)
    deteccion = Signal(dict)          # etiqueta, confianza, mano, dedos, fps
    # {"lectura", "poses", "manos": [{"lectura", "poses"}, ...]} o None. "lectura" y "poses" son
    # los de la mano principal (para lo que solo usa una); "manos", todas las que se ven
    mano = Signal(object)
    # [{"mano", "puntos": [(x, y, z)] suavizados, "opacidad", "confianza", "retenida"}] en cada
    # fotograma: para dibujar el esqueleto (incluye la mano que se acaba de perder, desvaneciéndose)
    esqueletos = Signal(list)
    # Una vez por segundo: {"fps", "latencia_ms", "confianza", "con_mano", "perdidas", "rechazados"}
    diagnostico = Signal(dict)
    # Estilo «mano real recortada» del modo pantalla: {"mano", "imagen" (QImage con
    # transparencia), "rect" (x0, y0, x1, y1 normalizado), "ancla" (nudillo del índice),
    # "aspecto"}, o None si no hay mano. Solo mientras `recortar` está activado
    recorte = Signal(object)
    gesto_disparado = Signal(str)     # id del gesto que se ha completado
    camara_encendida = Signal(bool)   # estado real de la cámara
    error = Signal(str)
    calidad_imagen = Signal(dict)     # luz, contraluz, nitidez y avisos (una vez por segundo)
    camara_ajustada = Signal(dict)    # {propiedad: True/False} tras pedir un ajuste

    def __init__(self, config):
        super().__init__()
        self.config = config
        self._activo = False
        self._salir = False
        self._reiniciar = False
        self._despertar = threading.Event()
        self.resolucion_real = None  # (ancho, alto) que da de verdad la cámara abierta
        self.recortar = False        # el modo pantalla pide la mano real recortada

    # ---- Llamadas desde la interfaz ----

    def ajustar_camara(self, cambios):
        """Pide a la cámara abierta ajustar exposición/brillo/zoom (desde la interfaz)."""
        reconocedor = getattr(self, "_reconocedor_activo", None)
        if reconocedor is not None and reconocedor.camara is not None:
            reconocedor.ajustar_camara(cambios)
            return True
        return False

    def reiniciar_reconocedor(self):
        """Cámara, FPS o confianza cambiados: se vuelve a crear el reconocedor.
        Si estaba activo, sigue activo (con la cámara nueva)."""
        self._reiniciar = True
        self._despertar.set()

    def activar(self, activo):
        self._activo = activo
        self._despertar.set()

    def esta_activo(self):
        return self._activo

    def detener(self):
        self._salir = True
        self._despertar.set()
        self.wait(5000)

    # ---- Dentro del hilo ----

    def run(self):
        reconocedor = None
        try:
            while not self._salir:
                if self._reiniciar:
                    self._reiniciar = False
                    if reconocedor is not None:
                        reconocedor.cerrar()
                        reconocedor = None
                if not self._activo:
                    self._despertar.wait()  # dormido: sin cámara y sin gastar CPU
                    self._despertar.clear()
                    continue
                if reconocedor is None:
                    # MediaPipe se carga aquí, al encender la cámara: así el programa abre antes
                    from motor.reconocedor import Reconocedor
                    # El modelo se carga la primera vez que se activa (tarda medio segundo)
                    camara, d = self.config["camara"], self.config["deteccion"]
                    umbrales = (d["confianza_deteccion"], d["confianza_presencia"], d["confianza_seguimiento"])
                    reconocedor = Reconocedor(camara["indice"], camara["fps"], d.get("max_manos", 2),
                                              umbrales, (camara["ancho"], camara["alto"]))
                self._sesion(reconocedor)
        finally:
            if reconocedor is not None:
                reconocedor.cerrar()

    def _sesion(self, reconocedor):
        try:
            reconocedor.abrir_camara()
        except RuntimeError as e:
            self._activo = False
            self.error.emit(str(e))
            self.camara_encendida.emit(False)
            return

        self.resolucion_real = reconocedor.resolucion_real
        self.camara_encendida.emit(True)
        procesador = crear_procesador(self.config)
        estabilizador = Estabilizador(self.config["seguimiento"])
        diagnostico = Diagnostico()
        interfaz = self.config["interfaz"]
        fotogramas, inicio_fps, fps = 0, time.monotonic(), 0.0
        negro_desde, aviso_negro = None, False
        habia_esqueleto = False
        recortador, habia_recorte = None, False
        ultimo_analisis = 0.0
        self._reconocedor_activo = reconocedor

        try:
            while self._activo and not self._salir and not self._reiniciar:
                fotograma, lecturas, capturado = reconocedor.leer()
                if fotograma is None:
                    self.error.emit("La cámara ha dejado de enviar imagen")
                    break

                ahora = time.monotonic()
                # Fotogramas imposibles fuera; puntos suavizados para dibujar
                lecturas, esqueletos, eventos = estabilizador.procesar(lecturas, ahora)
                if esqueletos or habia_esqueleto:   # (sin mano, no se repite la lista vacía)
                    self.esqueletos.emit(esqueletos)
                habia_esqueleto = bool(esqueletos)
                resultado = procesador.procesar(lecturas, ahora)
                for gesto_id in resultado["disparados"]:
                    self.gesto_disparado.emit(gesto_id)
                principal = resultado["principal"]
                lectura = lecturas.get(principal) if principal else None
                poses = resultado["poses"].get(principal, {}) if principal else {}
                manos = [{"lectura": lecturas[m], "poses": resultado["poses"][m]}
                         for m in ("derecha", "izquierda") if m in lecturas]
                self.mano.emit({"lectura": lectura, "poses": poses, "manos": manos, "capturado": capturado}
                               if lectura else None)

                # Fotogramas por segundo, recalculados cada segundo
                fotogramas += 1
                if ahora - inicio_fps >= 1:
                    fps = fotogramas / (ahora - inicio_fps)
                    fotogramas, inicio_fps = 0, ahora

                # Calidad de la imagen (luz, contraluz, nitidez): una vez por segundo, en pequeño
                if ahora - ultimo_analisis >= 1.0:
                    ultimo_analisis = ahora
                    from motor.calidad_imagen import analizar, gris_pequeno
                    self.calidad_imagen.emit(analizar(gris_pequeno(fotograma)))
                if reconocedor.ajuste_hecho is not None:
                    self.camara_ajustada.emit(reconocedor.ajuste_hecho)
                    reconocedor.ajuste_hecho = None

                # Imagen totalmente negra durante 3 s: cámara tapada o desactivada
                if fotograma[::16, ::16].mean() < 3:
                    negro_desde = negro_desde or ahora
                    if ahora - negro_desde > 3 and not aviso_negro:
                        self.error.emit("La cámara envía imagen negra: ¿está tapada o "
                                        "desactivada con la tecla de cámara del portátil?")
                        aviso_negro = True
                else:
                    negro_desde, aviso_negro = None, False

                etiqueta = etiqueta_principal(poses) if lectura else None
                self.deteccion.emit({
                    "etiqueta": etiqueta,
                    "confianza": poses.get(etiqueta, 0.0) if lectura else 0.0,
                    "mano": lectura["mano"] if lectura else None,
                    "dedos": num_dedos(poses) if lectura else None,
                    "fps": fps,
                    "progreso": procesador.progreso(ahora),   # (id, 0-1): el anillo de Inicio
                })

                if interfaz["mostrar_camara"]:
                    # El fotograma ya viene en RGB (el mismo que ha analizado MediaPipe).
                    # .copy(): la imagen debe tener sus propios datos al cruzar de hilo
                    alto, ancho = fotograma.shape[:2]
                    imagen = QImage(fotograma.data, ancho, alto, 3 * ancho, QImage.Format_RGB888).copy()
                    self.fotograma.emit(imagen)

                # Mano real recortada (modo pantalla). Se crea al pedirla por primera vez
                if self.recortar and recortador is None:
                    recortador = self._crear_recortador()
                if self.recortar and recortador is not None:
                    datos = self._recortar(recortador, fotograma, principal, lectura, capturado)
                    if datos or habia_recorte:
                        self.recorte.emit(datos)
                    habia_recorte = datos is not None

                # Diagnóstico: latencia = desde que la cámara capturó hasta aquí
                diagnostico.fotograma(ahora, time.monotonic() - capturado, lecturas, eventos)
                resumen = diagnostico.resumen(ahora)
                if resumen:
                    self.diagnostico.emit(resumen)
        finally:
            if recortador is not None:
                recortador.cerrar()
            reconocedor.cerrar_camara()
            if not self._reiniciar or self._salir:
                # (si solo se está reiniciando, sigue activo y se vuelve a abrir enseguida)
                self._activo = False
                self.camara_encendida.emit(False)

    def _crear_recortador(self):
        try:
            from motor.segmentacion import Recortador
            return Recortador()
        except Exception as error:   # falta el modelo, o MediaPipe no puede cargarlo
            self.recortar = False
            self.error.emit(f"No se puede recortar la mano: {error}")
            return None

    def _recortar(self, recortador, fotograma, mano, lectura, capturado):
        if lectura is None:
            return None
        resultado = recortador.recortar(fotograma, lectura["puntos"], int(capturado * 1000))
        if resultado is None:
            return None
        rgba, rect = resultado
        alto, ancho = rgba.shape[:2]
        imagen = QImage(rgba.data, ancho, alto, 4 * ancho, QImage.Format_RGBA8888).copy()
        return {"mano": mano, "imagen": imagen, "rect": rect, "ancla": tuple(lectura["puntos"][5][:2]),
                "aspecto": lectura.get("aspecto", 16 / 9)}
