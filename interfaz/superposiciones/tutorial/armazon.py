"""Tutorial de primera vez, en 5 pasos (mientras está abierto no se ejecuta ninguna acción):

  1. Bienvenida (qué hace y privacidad).
  2. Cámara: encenderla y comprobar que llega imagen.
  3. Luz y distancia: en directo, ¿hay luz suficiente?, ¿la mano está a buena distancia?
  4. Primer gesto: hacer un pulgar arriba hasta que se reconozca.
  5. Elegir un perfil para empezar (o dejarlo como está).

Se puede saltar en cualquier momento y volver a ver desde la paleta de comandos o Ayuda.
"""
import time

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from interfaz.componentes.controles import Boton
from interfaz.componentes.pasos import IndicadorPasos
from interfaz.componentes.pila_animada import PilaAnimada
from interfaz.componentes.superposicion import Superposicion
from interfaz.componentes.vista_camara import VistaCamara
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import pixmap
from servicios.presets import PRESETS
from interfaz.idioma import tr

PASOS = ["Hola", "Cámara", "Luz y distancia", "Primer gesto", "Perfil"]
GESTO_PRUEBA = "Thumb_Up"
SEGUNDOS_PRUEBA = 0.6


def texto(contenido, nombre="secundario"):
    etiqueta = QLabel(contenido, objectName=nombre)
    etiqueta.setWordWrap(True)
    return etiqueta


def comprobacion(nombre):
    """Fila "✔/… texto" que se va actualizando."""
    etiqueta = QLabel(f"…  {nombre}", objectName="nombre_fila")
    etiqueta.setWordWrap(True)
    return etiqueta


class Tutorial(Superposicion):
    pedir_camara = Signal(bool)
    preset_elegido = Signal(str)
    terminado = Signal()

    def __init__(self, ventana):
        super().__init__(ventana, ancho=900, alto=640, cerrable=False)
        self.encendio_camara = False
        self.ultimo_brillo = 0.0
        self.prueba_desde = None
        self.prueba_hecha = False
        cabecera = QHBoxLayout()
        cabecera.addWidget(QLabel(tr("Bienvenido a control-gestos"), objectName="titulo_seccion"), stretch=1)
        saltar = Boton(tr("Saltar el tutorial"), None, "boton_plano")
        saltar.clicked.connect(self._terminar)
        cabecera.addWidget(saltar)
        self.capa.addLayout(cabecera)
        self.indicador = IndicadorPasos([tr(p) for p in PASOS])
        self.capa.addWidget(self.indicador)
        self.pila = PilaAnimada()
        self.capa.addWidget(self.pila, stretch=1)
        self.camara = VistaCamara(tr("La cámara se enciende en el paso 2"), minimo=(320, 240), radio=20)
        self.pila.addWidget(self._paso_hola())
        self.pila.addWidget(self._paso_camara())
        self.pila.addWidget(self._paso_luz())
        self.pila.addWidget(self._paso_gesto())
        self.pila.addWidget(self._paso_perfil())
        pie = QHBoxLayout()
        self.atras = Boton(tr("Atrás"), "arrow-left")
        self.atras.clicked.connect(lambda: self._ir(self.paso - 1))
        self.siguiente = Boton(tr("Empezar"), "chevron-right", "boton_principal")
        self.siguiente.poner_icono_a_la_derecha()
        self.siguiente.clicked.connect(self._al_siguiente)
        pie.addWidget(self.atras)
        pie.addStretch(1)
        pie.addWidget(self.siguiente)
        self.capa.addLayout(pie)
        self.paso = 0

    # ---------- Pasos ----------

    def _columna(self):
        w = QWidget()
        capa = QVBoxLayout(w)
        capa.setContentsMargins(4, 8, 4, 8)
        capa.setSpacing(10)
        return w, capa

    def _con_camara(self, textos):
        """Paso con la cámara a la izquierda y los textos a la derecha."""
        w = QWidget()
        capa = QHBoxLayout(w)
        capa.setContentsMargins(0, 8, 0, 8)
        capa.setSpacing(18)
        w.ranura = QVBoxLayout()   # la misma vista de cámara se mueve aquí al entrar en el paso
        capa.addLayout(w.ranura, stretch=3)
        derecha = QVBoxLayout()
        derecha.setSpacing(10)
        for t in textos:
            derecha.addWidget(t)
        derecha.addStretch(1)
        capa.addLayout(derecha, stretch=1)
        return w

    def _paso_hola(self):
        w, capa = self._columna()
        icono = QLabel(alignment=Qt.AlignCenter)
        icono.setPixmap(pixmap("hand", TEMA.acento, 72, grosor=1.6))
        capa.addStretch(1)
        capa.addWidget(icono)
        capa.addWidget(texto(tr("Controla tu PC con gestos de la mano"), "titulo_seccion"), alignment=Qt.AlignHCenter)
        capa.addWidget(texto(tr("En un minuto lo dejamos listo: comprobamos la cámara, la luz y la distancia, "
                             "pruebas tu primer gesto y eliges con qué empezar.")), alignment=Qt.AlignHCenter)
        capa.addWidget(texto(tr("🔒  Todo se procesa en tu PC. Nunca se guarda ni se envía ninguna imagen de la cámara."),
                             "tenue"), alignment=Qt.AlignHCenter)
        capa.addStretch(2)
        return w

    def _paso_camara(self):
        self.estado_camara = comprobacion(tr("Encendiendo la cámara…"))
        return self._con_camara([
            texto(tr("La cámara"), "titulo_seccion"),
            texto(tr("control-gestos solo usa la cámara mientras el reconocimiento está activo (la luz de la "
                  "cámara te lo indica). Si Windows pregunta, permite el acceso a la cámara.")),
            self.estado_camara,
            texto(tr("¿No funciona? Cierra otras aplicaciones que la estén usando (Teams, Zoom…) o elige "
                  "otra cámara en Ajustes."), "tenue")])

    def _paso_luz(self):
        self.estado_mano = comprobacion(tr("Pon la mano delante de la cámara"))
        self.estado_luz = comprobacion(tr("Luz"))
        self.estado_distancia = comprobacion(tr("Distancia"))
        return self._con_camara([
            texto(tr("Luz y distancia"), "titulo_seccion"),
            texto(tr("Pon la mano abierta delante de la cámara, a la altura del pecho.")),
            self.estado_mano, self.estado_luz, self.estado_distancia,
            texto(tr("Consejo: con la luz detrás (una ventana a tu espalda) se reconoce peor."), "tenue")])

    def _paso_gesto(self):
        self.estado_gesto = comprobacion(tr("Haz un pulgar arriba 👍 y mantenlo un momento"))
        return self._con_camara([
            texto(tr("Tu primer gesto"), "titulo_seccion"),
            texto(tr("Levanta el pulgar con el puño cerrado, mirando a la cámara. Ahora no se ejecuta ninguna "
                  "acción: es solo para probar.")),
            self.estado_gesto])

    def _paso_perfil(self):
        w, capa = self._columna()
        capa.addWidget(texto(tr("¿Con qué empiezas?"), "titulo_seccion"))
        capa.addWidget(texto(tr("Activa un grupo de gestos listo para usar. Luego puedes cambiarlos todos en «Gestos».")))
        rejilla = QGridLayout()
        rejilla.setSpacing(10)
        self.botones_perfil = {}
        for i, (clave, preset) in enumerate(list(PRESETS.items()) + [("ninguno", {
                "nombre": "Dejarlo como está", "icono": "check", "descripcion": "No cambia tus gestos."})]):
            boton = Boton(tr(preset["nombre"]), preset["icono"])
            boton.setCheckable(True)
            boton.setAutoExclusive(True)
            boton.setMinimumHeight(48)
            boton.clicked.connect(lambda _=False, c=clave: self._elegir_perfil(c))
            rejilla.addWidget(boton, i, 0)
            rejilla.addWidget(texto(tr(preset["descripcion"])), i, 1)
            self.botones_perfil[clave] = boton
        rejilla.setColumnStretch(1, 1)
        capa.addLayout(rejilla)
        capa.addStretch(1)
        self.perfil = "ninguno"
        self.botones_perfil["ninguno"].setChecked(True)
        return w

    def _elegir_perfil(self, clave):
        self.perfil = clave

    # ---------- Navegación ----------

    def al_abrir(self):
        self._ir(0)

    def _ir(self, paso):
        paso = max(0, min(paso, len(PASOS) - 1))
        self.paso = paso
        pagina = self.pila.widget(paso)
        if paso in (1, 2, 3):
            # La misma vista de cámara pasa de un paso a otro
            pagina.ranura.addWidget(self.camara)
            self.camara.show()
            if not self.encendio_camara:
                self.encendio_camara = True
                self.pedir_camara.emit(True)
        self.pila.mostrar(pagina)
        self.indicador.poner(paso)
        self.atras.setVisible(paso > 0)
        self.siguiente.setText(tr({0: "Empezar", len(PASOS) - 1: "Terminar"}.get(paso, "Siguiente")))
        self.siguiente.poner_icono("check" if paso == len(PASOS) - 1 else "chevron-right")
        if paso == 3:
            self.prueba_desde, self.prueba_hecha = None, False

    def _al_siguiente(self):
        if self.paso == len(PASOS) - 1:
            if self.perfil != "ninguno":
                self.preset_elegido.emit(self.perfil)
            self._terminar()
        else:
            self._ir(self.paso + 1)

    def _terminar(self):
        if self.encendio_camara:
            self.pedir_camara.emit(False)
            self.encendio_camara = False
        self.cerrar()
        self.terminado.emit()

    # ---------- Lo que llega de la cámara ----------

    def al_fotograma(self, imagen):
        if not self.isVisible():
            return
        self.camara.mostrar(imagen)
        ahora = time.monotonic()
        if ahora - self.ultimo_brillo > 0.5:   # medir la luz dos veces por segundo (barato: imagen pequeña)
            self.ultimo_brillo = ahora
            pequena = imagen.scaled(32, 24).convertToFormat(imagen.Format.Format_Grayscale8)
            datos = bytes(pequena.constBits())[:32 * 24]
            brillo = sum(datos) / max(1, len(datos))
            if brillo < 60:
                self._marcar(self.estado_luz, False, tr("Hay poca luz: enciende una lámpara o acércate a la ventana"))
            elif brillo > 215:
                self._marcar(self.estado_luz, False, tr("Hay demasiada luz de frente o detrás"))
            else:
                self._marcar(self.estado_luz, True, tr("Luz suficiente"))
        if self.paso == 1:
            self._marcar(self.estado_camara, True, tr("La cámara funciona"))

    def al_cambiar_camara(self, encendida):
        if not encendida and self.isVisible():
            self.camara.apagar()

    def al_error(self, mensaje):
        if self.isVisible() and self.paso == 1:
            self._marcar(self.estado_camara, False, mensaje)

    def poner_esqueletos(self, esqueletos):
        if self.isVisible():
            self.camara.poner_esqueletos(esqueletos)

    def al_mano(self, datos):
        if not self.isVisible():
            return
        if self.paso != 2:
            return
        if not datos:
            self._marcar(self.estado_mano, False, tr("No se ve la mano: ponla delante de la cámara"))
            self.estado_distancia.setText(tr("…  Distancia"))
            return
        self._marcar(self.estado_mano, True, tr("Mano {mano} detectada", mano=tr(datos["lectura"]["mano"])))
        ys = [y for _, y, *_ in datos["lectura"]["puntos"]]
        alto = max(ys) - min(ys)
        if alto < 0.22:
            self._marcar(self.estado_distancia, False, tr("Acércate un poco más a la cámara"))
        elif alto > 0.75:
            self._marcar(self.estado_distancia, False, tr("Aléjate un poco: la mano casi no cabe"))
        else:
            self._marcar(self.estado_distancia, True, tr("Buena distancia"))

    def al_deteccion(self, datos):
        if not self.isVisible() or self.paso != 3 or self.prueba_hecha:
            return
        ahora = time.monotonic()
        if datos["etiqueta"] == GESTO_PRUEBA and datos["confianza"] >= 0.5:
            self.prueba_desde = self.prueba_desde or ahora
            progreso = min(1.0, (ahora - self.prueba_desde) / SEGUNDOS_PRUEBA)
            self.camara.poner_gesto(tr("Pulgar arriba"), "thumbs-up", progreso)
            if progreso >= 1:
                self.prueba_hecha = True
                self._marcar(self.estado_gesto, True, tr("¡Reconocido! Así de fácil. Pulsa «Siguiente»."))
                self.camara.poner_gesto(tr("¡Reconocido!"), "circle-check", 1.0)
        else:
            self.prueba_desde = None
            self.camara.poner_gesto(None)

    def _marcar(self, etiqueta, bien, texto_nuevo):
        color = TEMA.c["exito"] if bien else TEMA.c["aviso"]
        nuevo = f"{'✔' if bien else '•'}  {texto_nuevo}"
        if etiqueta.text() != nuevo:
            etiqueta.setText(nuevo)
            etiqueta.setStyleSheet(f"color: {color};")

