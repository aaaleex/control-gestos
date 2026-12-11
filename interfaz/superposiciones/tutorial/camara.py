"""Paso 2: la cámara. Se enciende sola; si llega imagen, avanza sola al poco. Si falla, dice la
causa concreta (sistema/camara_windows.py) y ofrece botones para arreglarlo. Si hay varias
cámaras, deja elegir (la vista de la izquierda es la vista previa). Sin cámara no bloquea: se
puede seguir y volver más tarde."""
from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel

from interfaz.componentes.controles import Boton
from interfaz.componentes.fila_estado import FilaEstado
from interfaz.idioma import tr
from sistema import camara_windows

from interfaz.superposiciones.tutorial.base import Paso, texto

CAUSAS = {
    "privacidad": "Windows no deja usar la cámara. Actívala en Privacidad → Cámara, también para las "
                  "aplicaciones de escritorio.",
    "en_uso": "{programas} está usando la cámara. Ciérralo y pulsa «Reintentar».",
    "sin_camara": "No se encuentra ninguna cámara. Puedes terminar el tutorial y volver cuando la conectes.",
    "negra": "La imagen sale negra: ¿está tapada la cámara o tiene la tapa cerrada?",
    "sin_imagen": "La cámara ha dejado de enviar imagen. Desconéctala y vuelve a conectarla.",
    "otra": "No se puede abrir la cámara. Cierra otras aplicaciones que la usen (Teams, Zoom…) o prueba otra.",
}


class Diagnostico(QThread):
    """Lee en local por qué falla (contar las cámaras tarda un segundo: aquí no se congela nada)."""
    listo = Signal(str, list, object)   # causa, programas que la usan, número de cámaras

    def __init__(self, padre, mensaje):
        super().__init__(padre)
        self.mensaje = mensaje

    def run(self):
        bloqueado = camara_windows.acceso_bloqueado()
        programas = camara_windows.programas_usando_camara()
        camaras = camara_windows.contar_camaras()
        self.listo.emit(camara_windows.diagnosticar(self.mensaje, bloqueado, programas, camaras), programas, camaras)


class Contador(QThread):
    listo = Signal(object)

    def run(self):
        self.listo.emit(camara_windows.contar_camaras())


class PasoCamara(Paso):
    clave = "camara"
    usa_camara = True

    def __init__(self, tutorial):
        super().__init__(tutorial)
        columna = self.con_camara()
        columna.addWidget(texto(tr("La cámara"), "titulo_seccion"))
        columna.addWidget(texto(tr("Solo se usa mientras el reconocimiento está activo: la luz de la cámara te "
                                   "lo indica.")))
        self.estado = FilaEstado(tr("Encendiendo la cámara…"), "espera")
        columna.addWidget(self.estado)
        self.causa = texto("", "secundario")
        self.causa.hide()
        columna.addWidget(self.causa)
        self.boton_privacidad = Boton(tr("Abrir ajustes de privacidad de la cámara"), "shield-check")
        self.boton_privacidad.clicked.connect(lambda: camara_windows.abrir(camara_windows.AJUSTES_PRIVACIDAD))
        self.boton_reintentar = Boton(tr("Reintentar"), "refresh-cw")
        self.boton_reintentar.clicked.connect(self._reintentar)
        self.boton_otra = Boton(tr("Probar otra cámara"), "camera")
        self.boton_otra.clicked.connect(self._otra_camara)
        # Uno debajo de otro: en catalán o con letra grande no caben en una fila
        for boton in (self.boton_privacidad, self.boton_reintentar, self.boton_otra):
            columna.addWidget(boton)
        self.fila_elegir = QHBoxLayout()
        self.etiqueta_elegir = QLabel(tr("Cámara"), objectName="nombre_fila")
        self.elegir = QComboBox()
        self.elegir.setAccessibleName(tr("Elegir la cámara"))
        self.etiqueta_elegir.setBuddy(self.elegir)
        self.elegir.activated.connect(lambda i: self._usar(self.elegir.itemData(i)))
        self.fila_elegir.addWidget(self.etiqueta_elegir)
        self.fila_elegir.addWidget(self.elegir, stretch=1)
        columna.addLayout(self.fila_elegir)
        columna.addStretch(1)
        self.diagnostico = None
        self.contador = None
        self.camaras = None
        self.funciona = False
        self._mostrar_ayuda(None)
        self._mostrar_elegir(False)

    # ---------- Entrar y salir ----------

    def al_entrar(self):
        if self.tutorial.camara_funciona:
            self._bien()
        else:
            self.estado.poner(tr("Encendiendo la cámara…"), "espera")
            self.tutorial.camara.empezar_carga()
        if self.camaras is None and self.contador is None:
            self.contador = Contador(self)
            self.contador.listo.connect(self._al_contar)
            self.contador.start()

    def texto_siguiente(self):
        if self.tutorial.sin_camara:
            return tr("Seguir sin cámara"), "chevron-right"
        return None

    def foco(self):
        return self.boton_reintentar if self.boton_reintentar.isVisible() else None

    # ---------- Lo que llega ----------

    def al_fotograma(self):
        if not self.funciona:
            self._bien()
            self.tutorial.avanzar_solo(self.clave)

    def al_error(self, mensaje):
        self.funciona = False
        self.estado.poner(tr("La cámara no funciona"), "error")
        self.causa.setText(tr("Buscando por qué…"))
        self.causa.show()
        if self.diagnostico is None or not self.diagnostico.isRunning():
            self.diagnostico = Diagnostico(self, mensaje)
            self.diagnostico.listo.connect(self._al_diagnosticar)
            self.diagnostico.start()

    def al_cambiar_camara(self, encendida):
        if not encendida:
            self.funciona = False

    # ---------- Diagnóstico ----------

    def _al_diagnosticar(self, causa, programas, camaras):
        if self.funciona:
            return
        self.mostrar_fallo(causa, programas, camaras)

    def mostrar_fallo(self, causa, programas=(), camaras=None):
        self.funciona = False
        self.estado.poner(tr("La cámara no funciona"), "error")
        if camaras is not None:
            self._al_contar(camaras)
        texto_causa = tr(CAUSAS[causa], programas=", ".join(programas) or tr("Otra aplicación"))
        self.causa.setText(texto_causa)
        self.causa.setAccessibleName(texto_causa)
        self.causa.show()
        self.tutorial.sin_camara = causa == "sin_camara"
        self._mostrar_ayuda(causa)
        self.tutorial.actualizar_pie()

    def _al_contar(self, camaras):
        self.camaras = camaras
        self.contador = None
        if camaras and camaras > 1:
            self.elegir.clear()
            for i in range(min(camaras, camara_windows.CAMARAS_A_PROBAR)):
                self.elegir.addItem(tr("Cámara {i}", i=i), i)
            self.elegir.setCurrentIndex(max(0, self.elegir.findData(self.config["camara"]["indice"])))
            self._mostrar_elegir(True)

    def _mostrar_ayuda(self, causa):
        self.boton_privacidad.setVisible(causa == "privacidad")
        self.boton_reintentar.setVisible(causa is not None)
        self.boton_otra.setVisible(causa in ("otra", "negra", "sin_imagen", "en_uso") or bool(
            causa and self.camaras and self.camaras > 1))

    def _mostrar_elegir(self, visible):
        self.etiqueta_elegir.setVisible(visible)
        self.elegir.setVisible(visible)

    def _bien(self):
        self.funciona = True
        self.tutorial.sin_camara = False
        self.estado.poner(tr("La cámara funciona"), "bien")
        self.causa.hide()
        self._mostrar_ayuda(None)
        self.tutorial.actualizar_pie()

    # ---------- Botones ----------

    def _reintentar(self):
        self.estado.poner(tr("Encendiendo la cámara…"), "espera")
        self.causa.hide()
        self._mostrar_ayuda(None)
        self.tutorial.camara.empezar_carga()
        self.tutorial.reintentar_camara()

    def _otra_camara(self):
        total = self.camaras if self.camaras and self.camaras > 1 else camara_windows.CAMARAS_A_PROBAR
        self._usar((self.config["camara"]["indice"] + 1) % total)

    def _usar(self, indice):
        if indice is None:
            return
        self.funciona = False
        self.estado.poner(tr("Cambiando a la cámara {i}…", i=indice), "espera")
        self.causa.hide()
        self._mostrar_ayuda(None)
        self.tutorial.camara.empezar_carga()
        self.tutorial.cambiar_camara.emit(indice)
