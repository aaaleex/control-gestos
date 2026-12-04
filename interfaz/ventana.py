"""Ventana principal: ventana de cristal con la barra lateral y las pantallas.

Al cerrarla con la ✕, según el ajuste, pregunta, se queda en la bandeja o cierra el programa.
Mantiene los atributos, señales y funciones de la ventana anterior (main.py los usa).
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QMessageBox

from interfaz.asistente_gesto import AsistenteGesto
from interfaz.componentes.controles import Boton
from interfaz.componentes.navegacion import BarraLateral
from interfaz.componentes.notificacion import Notificacion
from interfaz.componentes.pila_animada import PilaAnimada
from interfaz.modo_pantalla import PaginaModoPantalla
from interfaz.pagina_acciones import PaginaAcciones
from interfaz.pantallas.acerca import PantallaAcerca
from interfaz.pantallas.ajustes import PantallaAjustes
from interfaz.pantallas.apariencia import PantallaApariencia
from interfaz.pantallas.estadisticas import PantallaEstadisticas
from interfaz.pantallas.gestos import PantallaGestos
from interfaz.pantallas.inicio import PantallaInicio
from interfaz.pantallas.practica import PantallaPractica
from interfaz.superposiciones.chuleta import Chuleta
from interfaz.superposiciones.paleta_comandos import PaletaComandos
from interfaz.superposiciones.tutorial import Tutorial
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import pixmap
from interfaz.tema.ventana_cristal import VentanaCristal
from interfaz.idioma import tr

VERSION = "3.0"
# Secciones de la barra lateral: (clave, icono, texto, al pie)
SECCIONES = [
    ("inicio", "house", "Inicio", False),
    ("gestos", "list", "Gestos", False),
    ("crear", "plus", "Crear gesto", False),
    ("acciones", "zap", "Acciones", False),
    ("practica", "target", "Práctica", False),
    ("estadisticas", "chart-column", "Estadísticas", False),
    ("pantalla", "maximize-2", "Modo pantalla", False),
    ("apariencia", "palette", "Apariencia", False),
    ("ajustes", "settings", "Ajustes", False),
    ("acerca", "info", "Acerca de", True),
    ("salir", "power", "Salir", True),
]
# Números de página de la versión anterior (ir_a(1) = Gestos...)
ORDEN_ANTIGUO = ["inicio", "gestos", "crear", "acciones", "pantalla", "apariencia", "ajustes"]


# Ctrl+1…9 (en el orden de la barra lateral)
ATAJOS_PAGINAS = ["inicio", "gestos", "crear", "acciones", "practica", "estadisticas", "pantalla", "apariencia",
                  "ajustes"]


class VentanaPrincipal(VentanaCristal):
    cerrada_a_bandeja = Signal()
    pedir_salir = Signal()
    ajuste_cambiado = Signal()  # p. ej. "no volver a preguntar" al cerrar
    pagina_cambiada = Signal(str)  # clave de la pantalla nueva
    pedir_deshacer = Signal()      # Ctrl+Z dentro de la ventana

    def __init__(self, config, camara_activa, estadisticas=None, copias=None, carpeta_datos=None, ruta_log=None):
        super().__init__()
        self.config = config
        self.saliendo = False  # True al salir del programa (la ✕ ya no pregunta)
        self.setWindowTitle(tr("control-gestos"))
        # Tamaño de diseño, pero nunca más grande que la pantalla (portátiles pequeños)
        zona = QGuiApplication.primaryScreen().availableGeometry()
        ancho = min(tokens.TAMANO_VENTANA[0], int(zona.width() * 0.94))
        alto = min(tokens.TAMANO_VENTANA[1], int(zona.height() * 0.94))
        self.setMinimumSize(min(tokens.TAMANO_MINIMO[0], ancho), min(tokens.TAMANO_MINIMO[1], alto))
        self.resize(ancho, alto)

        # Barra de título: logo y nombre a la izquierda
        self.logo = QLabel()
        self.titleBar.izquierda.addWidget(self.logo)
        self.titleBar.izquierda.addWidget(QLabel(tr("control-gestos"), objectName="logo"))
        self.titleBar.izquierda.addStretch(1)
        # Buscar (paleta de comandos) en la barra de título, como en las apps de macOS
        self.boton_buscar = Boton(tr("Buscar   Ctrl+K"), "search")
        self.boton_buscar.setFixedWidth(220)
        self.boton_buscar.setToolTip(tr("Buscar pantallas, gestos, ajustes u órdenes (Ctrl+K)"))
        self.titleBar.izquierda.addWidget(self.boton_buscar)
        self.titleBar.izquierda.addStretch(1)
        # Estado (cámara y fps, modo pantalla, captura): a la derecha, junto a los botones de ventana
        from interfaz.componentes.barra_estado import BarraEstado
        self.estado = BarraEstado()
        self.estado.ir_a.connect(self.ir_a)
        barra_titulo = self.titleBar.hBoxLayout
        barra_titulo.insertWidget(barra_titulo.indexOf(self.titleBar.minBtn), self.estado)

        fila = QHBoxLayout()
        fila.setContentsMargins(10, 0, 4, 10)
        fila.setSpacing(4)
        self.barra = BarraLateral(SECCIONES, acciones={"salir"}, pie=tr("Versión {v}", v=VERSION))
        fila.addWidget(self.barra)

        self.pila = PilaAnimada()
        self.inicio = PantallaInicio(config)
        self.gestos = PantallaGestos(config)
        self.asistente = AsistenteGesto(config)
        self.acciones = PaginaAcciones(config)
        self.modo_pantalla = PaginaModoPantalla(config)
        self.apariencia = PantallaApariencia(config, info_fondo=lambda: self.modo_fondo)
        self.ajustes = PantallaAjustes(config, camara_activa, copias)
        # Editor «Liquid Glass» (tema de la mano, el puntero y la interfaz), arriba en Ajustes
        from interfaz.pantallas.editor_cristal import EditorCristal
        self.editor_cristal = EditorCristal(config)
        self.ajustes.insertar_seccion(self.editor_cristal, 0)
        self.practica = PantallaPractica(config)
        self.estadisticas = PantallaEstadisticas(estadisticas) if estadisticas is not None else None
        self.paginas = {"inicio": self.inicio, "gestos": self.gestos, "crear": self.asistente,
                        "acciones": self.acciones, "practica": self.practica, "pantalla": self.modo_pantalla,
                        "apariencia": self.apariencia, "ajustes": self.ajustes}
        if self.estadisticas is not None:
            self.paginas["estadisticas"] = self.estadisticas
        if carpeta_datos is not None:
            self.acerca = PantallaAcerca(VERSION, carpeta_datos, ruta_log, info_fondo=lambda: self.modo_fondo)
            self.paginas["acerca"] = self.acerca
        else:
            self.acerca = None
        for pagina in self.paginas.values():
            self.pila.addWidget(pagina)
        fila.addWidget(self.pila, stretch=1)
        self.cuerpo.addLayout(fila)

        self.barra.menu.elegido.connect(self._cambiar_pagina)
        self.barra.menu.accion.connect(lambda _: self.pedir_salir.emit())
        self.gestos.pedir_nuevo.connect(lambda: self.ir_a("crear"))
        self.actual = "inicio"

        # Superposiciones (encima de todo, dentro de la ventana)
        self.chuleta = Chuleta(self, config)
        self.paleta = PaletaComandos(self, config, set(self.paginas))
        self.tutorial = Tutorial(self)
        self.notificacion = Notificacion(self)
        self.chuleta.editar.connect(self.editar_gesto)
        self.ajustes.pedir_tutorial.connect(self.tutorial.abrir)
        if self.acerca is not None:
            self.acerca.pedir_tutorial.connect(self.tutorial.abrir)
        self.boton_buscar.clicked.connect(self.paleta.abrir)
        QShortcut(QKeySequence("Ctrl+K"), self, activated=self.paleta.abrir, context=Qt.WindowShortcut)
        QShortcut(QKeySequence("Ctrl+Z"), self, activated=self._ctrl_z, context=Qt.WindowShortcut)
        # Ctrl+1…9: ir a cada página, en el orden de la barra lateral
        for numero, clave in enumerate(ATAJOS_PAGINAS, start=1):
            if clave in self.paginas:
                QShortcut(QKeySequence(f"Ctrl+{numero}"), self, activated=lambda c=clave: self.ir_a(c),
                          context=Qt.WindowShortcut)
                self.barra.menu.atajos[clave] = f"Ctrl+{numero}"
        TEMA.registrar(self)

    def _ctrl_z(self):
        # En un campo de texto, Ctrl+Z deshace lo escrito (lo normal); fuera, la última acción
        from PySide6.QtWidgets import QApplication, QLineEdit
        if isinstance(QApplication.focusWidget(), QLineEdit):
            QApplication.focusWidget().undo()
        else:
            self.pedir_deshacer.emit()

    def editar_gesto(self, gesto_id):
        self.ir_a("gestos")
        self.gestos.seleccionar(gesto_id)

    def superposicion_abierta(self):
        return any(s.isVisible() for s in (self.chuleta, self.paleta, self.tutorial))

    def aplicar_tema(self):
        super().aplicar_tema()
        self.logo.setPixmap(pixmap("hand", TEMA.acento, 20))

    # ---------- Navegación ----------

    def _cambiar_pagina(self, clave):
        if self.actual == "crear" and clave != "crear":
            self.asistente.al_salir()
        if self.actual == "practica" and clave != "practica":
            self.practica.al_salir()
        self.actual = clave
        self.pila.mostrar(self.paginas[clave])
        if clave == "crear":
            self.asistente.al_entrar()
        self.pagina_cambiada.emit(clave)

    def ir_a(self, pagina):
        """Cambia de pantalla. Acepta la clave ("gestos") o el número antiguo (1)."""
        clave = ORDEN_ANTIGUO[pagina] if isinstance(pagina, int) else pagina
        if clave == self.actual or clave not in self.paginas:
            return
        self.barra.menu.poner(clave)
        self._cambiar_pagina(clave)

    def creando_gesto(self):
        """True si el asistente está a la vista (entonces no se ejecutan acciones)."""
        return self.isVisible() and self.actual == "crear"

    def practicando(self):
        """True si la práctica está a la vista: los gestos van al juego, no a sus acciones."""
        return self.isVisible() and self.actual == "practica"

    def sin_acciones(self):
        """¿Hay que reconocer gestos sin ejecutar sus acciones? (crear, practicar, tutorial)"""
        return self.creando_gesto() or self.practicando() or (self.isVisible() and self.tutorial.isVisible())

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
        if self.actual == "practica":
            self.practica.al_salir()
        self.hide()
        self.cerrada_a_bandeja.emit()

    def _preguntar_al_cerrar(self):
        caja = QMessageBox(self)
        caja.setWindowTitle(tr("Cerrar control-gestos"))
        caja.setText(tr("¿Quieres salir del programa o dejarlo funcionando en la bandeja?"))
        caja.setInformativeText(tr("En la bandeja (junto al reloj) sigue funcionando: los atajos y los "
                                "gestos van igual. Para volver a la ventana, haz clic en su icono."))
        en_bandeja = caja.addButton(tr("Dejar en la bandeja"), QMessageBox.AcceptRole)
        salir = caja.addButton(tr("Salir del programa"), QMessageBox.DestructiveRole)
        caja.addButton(tr("Cancelar"), QMessageBox.RejectRole)
        recordar = QCheckBox(tr("No volver a preguntar (se puede cambiar en Ajustes)"))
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
