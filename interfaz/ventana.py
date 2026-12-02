"""Ventana principal: ventana de cristal con la barra lateral y las pantallas.

Al cerrarla con la ✕, según el ajuste, pregunta, se queda en la bandeja o cierra el programa.
Mantiene los atributos, señales y funciones de la ventana anterior (main.py los usa).
"""
from PySide6.QtCore import Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QMessageBox

from interfaz.asistente_gesto import AsistenteGesto
from interfaz.componentes.navegacion import BarraLateral
from interfaz.componentes.pila_animada import PilaAnimada
from interfaz.modo_pantalla import PaginaModoPantalla
from interfaz.pagina_acciones import PaginaAcciones
from interfaz.pantallas.ajustes import PantallaAjustes
from interfaz.pantallas.apariencia import PantallaApariencia
from interfaz.pantallas.gestos import PantallaGestos
from interfaz.pantallas.inicio import PantallaInicio
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import pixmap
from interfaz.tema.ventana_cristal import VentanaCristal

VERSION = "3.0"
# Secciones de la barra lateral: (clave, icono, texto, al pie)
SECCIONES = [
    ("inicio", "house", "Inicio", False),
    ("gestos", "list", "Gestos", False),
    ("crear", "plus", "Crear gesto", False),
    ("acciones", "zap", "Acciones", False),
    ("pantalla", "maximize-2", "Modo pantalla", False),
    ("apariencia", "palette", "Apariencia", False),
    ("ajustes", "settings", "Ajustes", False),
    ("salir", "power", "Salir", True),
]
# Números de página de la versión anterior (ir_a(1) = Gestos...)
ORDEN_ANTIGUO = ["inicio", "gestos", "crear", "acciones", "pantalla", "apariencia", "ajustes"]


class VentanaPrincipal(VentanaCristal):
    cerrada_a_bandeja = Signal()
    pedir_salir = Signal()
    ajuste_cambiado = Signal()  # p. ej. "no volver a preguntar" al cerrar
    pagina_cambiada = Signal(str)  # clave de la pantalla nueva

    def __init__(self, config, camara_activa):
        super().__init__()
        self.config = config
        self.saliendo = False  # True al salir del programa (la ✕ ya no pregunta)
        self.setWindowTitle("control-gestos")
        # Tamaño de diseño, pero nunca más grande que la pantalla (portátiles pequeños)
        zona = QGuiApplication.primaryScreen().availableGeometry()
        ancho = min(tokens.TAMANO_VENTANA[0], int(zona.width() * 0.94))
        alto = min(tokens.TAMANO_VENTANA[1], int(zona.height() * 0.94))
        self.setMinimumSize(min(tokens.TAMANO_MINIMO[0], ancho), min(tokens.TAMANO_MINIMO[1], alto))
        self.resize(ancho, alto)

        # Barra de título: logo y nombre a la izquierda
        self.logo = QLabel()
        self.titleBar.izquierda.addWidget(self.logo)
        self.titleBar.izquierda.addWidget(QLabel("control-gestos", objectName="logo"))
        self.titleBar.izquierda.addStretch(1)

        fila = QHBoxLayout()
        fila.setContentsMargins(10, 0, 4, 10)
        fila.setSpacing(4)
        self.barra = BarraLateral(SECCIONES, acciones={"salir"}, pie=f"Versión {VERSION}")
        fila.addWidget(self.barra)

        self.pila = PilaAnimada()
        self.inicio = PantallaInicio(config)
        self.gestos = PantallaGestos(config)
        self.asistente = AsistenteGesto(config)
        self.acciones = PaginaAcciones(config)
        self.modo_pantalla = PaginaModoPantalla(config)
        self.apariencia = PantallaApariencia(config, info_fondo=lambda: self.modo_fondo)
        self.ajustes = PantallaAjustes(config, camara_activa)
        self.paginas = {"inicio": self.inicio, "gestos": self.gestos, "crear": self.asistente,
                        "acciones": self.acciones, "pantalla": self.modo_pantalla,
                        "apariencia": self.apariencia, "ajustes": self.ajustes}
        for pagina in self.paginas.values():
            self.pila.addWidget(pagina)
        fila.addWidget(self.pila, stretch=1)
        self.cuerpo.addLayout(fila)

        self.barra.menu.elegido.connect(self._cambiar_pagina)
        self.barra.menu.accion.connect(lambda _: self.pedir_salir.emit())
        self.gestos.pedir_nuevo.connect(lambda: self.ir_a("crear"))
        self.actual = "inicio"
        TEMA.registrar(self)

    def aplicar_tema(self):
        super().aplicar_tema()
        self.logo.setPixmap(pixmap("hand", TEMA.acento, 20))

    # ---------- Navegación ----------

    def _cambiar_pagina(self, clave):
        if self.actual == "crear" and clave != "crear":
            self.asistente.al_salir()
        self.actual = clave
        self.pila.mostrar(self.paginas[clave])
        if clave == "crear":
            self.asistente.al_entrar()
        self.pagina_cambiada.emit(clave)

    def ir_a(self, pagina):
        """Cambia de pantalla. Acepta la clave ("gestos") o el número antiguo (1)."""
        clave = ORDEN_ANTIGUO[pagina] if isinstance(pagina, int) else pagina
        if clave == self.actual:
            return
        self.barra.menu.poner(clave)
        self._cambiar_pagina(clave)

    def creando_gesto(self):
        """True si el asistente está a la vista (entonces no se ejecutan acciones)."""
        return self.isVisible() and self.actual == "crear"

    def mostrar(self):
        """Muestra la ventana y la trae al frente (desde la bandeja o una segunda instancia)."""
        self.showNormal()
        self.raise_()
        self.activateWindow()

    # ---------- Cerrar ----------

    def closeEvent(self, evento):
        """La ✕: según el ajuste, pregunta, deja el programa en la bandeja o lo cierra."""
        if self.saliendo:
            evento.accept()  # el programa se está cerrando de verdad: no preguntar nada
            return
        evento.ignore()
        modo = self.config["interfaz"]["al_cerrar"]
        if modo == "preguntar":
            modo = self._preguntar_al_cerrar()
            if modo is None:
                return  # cancelado
        if modo == "salir":
            self.pedir_salir.emit()
            return
        if self.actual == "crear":
            self.asistente.al_salir()
        self.hide()
        self.cerrada_a_bandeja.emit()

    def _preguntar_al_cerrar(self):
        caja = QMessageBox(self)
        caja.setWindowTitle("Cerrar control-gestos")
        caja.setText("¿Quieres salir del programa o dejarlo funcionando en la bandeja?")
        caja.setInformativeText("En la bandeja (junto al reloj) sigue funcionando: los atajos y los "
                                "gestos van igual. Para volver a la ventana, haz clic en su icono.")
        en_bandeja = caja.addButton("Dejar en la bandeja", QMessageBox.AcceptRole)
        salir = caja.addButton("Salir del programa", QMessageBox.DestructiveRole)
        caja.addButton("Cancelar", QMessageBox.RejectRole)
        recordar = QCheckBox("No volver a preguntar (se puede cambiar en Ajustes)")
        caja.setCheckBox(recordar)
        caja.exec()
        pulsado = caja.clickedButton()
        if pulsado is en_bandeja:
            modo = "bandeja"
        elif pulsado is salir:
            modo = "salir"
        else:
            return None
        if recordar.isChecked():
            self.config["interfaz"]["al_cerrar"] = modo
            self.ajuste_cambiado.emit()
        return modo
