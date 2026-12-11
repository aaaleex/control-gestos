"""Ventana principal: ventana de cristal con la barra lateral y las pantallas.

Al cerrarla con la ✕, según el ajuste, pregunta, se queda en la bandeja o cierra el programa.
Mantiene los atributos, señales y funciones de la ventana anterior (main.py los usa).
"""
from PySide6.QtCore import QRect, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QMessageBox

from interfaz.asistente_gesto import AsistenteGesto
from sistema import distribucion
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
from interfaz.tema.logo import pixmap_logo
from interfaz.tema.ventana_cristal import VentanaCristal, olvidar_maximizada
from interfaz.idioma import tr
from version import __version__ as VERSION   # versión única (version.py)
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
        # Dónde y cómo se abre: lo decide colocar() al mostrarla (ver _colocar_al_abrir)
        self._colocada = False
        self._guardar_sitio = QTimer(self, singleShot=True, interval=600, timeout=self._recordar_sitio)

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
        self.fila = fila
        self._margenes_cuerpo()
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
        # Al final: el cristal es un estilo más (no condiciona el aspecto por defecto)
        self.ajustes.anadir_seccion(self.editor_cristal)
        self.practica = PantallaPractica(config)
        self.estadisticas = PantallaEstadisticas(estadisticas) if estadisticas is not None else None
        self.paginas = {"inicio": self.inicio, "gestos": self.gestos, "crear": self.asistente,
                        "acciones": self.acciones, "practica": self.practica, "pantalla": self.modo_pantalla,
                        "apariencia": self.apariencia, "ajustes": self.ajustes}
        if self.estadisticas is not None:
            self.paginas["estadisticas"] = self.estadisticas
            self.estadisticas.pedir_practica.connect(lambda: self.ir_a("practica"))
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
        QShortcut(QKeySequence("F11"), self, activated=self.alternar_pantalla_completa, context=Qt.WindowShortcut)
        self._estado_visible = "maximizada"
        self._antes_de_completa = "maximizada"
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
        self.logo.setPixmap(pixmap_logo(20, self.devicePixelRatioF()))
        if hasattr(self, "fila"):
            self._margenes_cuerpo()

    def _margenes_cuerpo(self):
        """Cristal: barra lateral flotante con aire alrededor. Sobria: columna pegada al
        borde y contenido justo al lado (las líneas las pinta el fondo)."""
        if TEMA.solida and TEMA.columna:
            self.fila.setContentsMargins(0, 0, 0, 0)
            self.fila.setSpacing(0)
        else:
            self.fila.setContentsMargins(10, 0, 4, 10)
            self.fila.setSpacing(4)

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
        """Muestra la ventana y la trae al frente (desde la bandeja o una segunda instancia).
        La primera vez se coloca bien antes de verse: sin saltos ni cambios de tamaño."""
        if not self._colocada:
            self._colocar_al_abrir()
        elif self.isMinimized() or not self.isVisible():
            self.showMaximized() if self._estado_visible == "maximizada" else (
                self.showFullScreen() if self._estado_visible == "completa" else self.showNormal())
        self.raise_()
        self.activateWindow()

    # ---------- Sitio de la ventana ----------

    def _pantallas(self):
        return distribucion.desde_qt(QGuiApplication.screens(), QGuiApplication.primaryScreen())

    def _colocar_al_abrir(self):
        """Abre la ventana en una pantalla que existe, ya con su tamaño y estado definitivos."""
        pantallas = self._pantallas()
        interfaz = self.config["interfaz"]
        firma = distribucion.firma(pantallas)
        plan = distribucion.colocar(pantallas, interfaz.get("inicio_ventana", "maximizada"),
                                    interfaz.get("ventanas", {}).get(firma), tokens.TAMANO_VENTANA)
        pantalla = distribucion.por_nombre(pantallas, plan["pantalla"])
        self.setMinimumSize(*distribucion.tamano_minimo(pantalla, tokens.TAMANO_MINIMO))
        qscreen = next(s for s in QGuiApplication.screens() if s.name() == plan["pantalla"])
        # La geometría "normal" (la de restaurar) va primero y en su pantalla: así Qt crea la
        # ventana con la escala de esa pantalla y no hay que reescalarla después
        # Primero sin estado: si ya estaba maximizada (al reconfigurar las pantallas o al
        # volver de la bandeja), Qt aplicaría el tamaño normal y showMaximized() no haría
        # nada porque cree que ya lo está: quedaba "maximizada" pero de 1180 × 780
        if not self.isVisible() and self.testAttribute(Qt.WA_WState_Created):
            olvidar_maximizada(self.winId())   # oculta en la bandeja tras estar maximizada
        self.setWindowState(Qt.WindowNoState)
        self.setScreen(qscreen)
        self.setGeometry(QRect(*plan["geometria"]))
        self._colocada = True
        self._estado_visible = plan["estado"]
        if plan["estado"] == "completa":
            self.showFullScreen()
        elif plan["estado"] == "maximizada":
            self.showMaximized()
        else:
            self.show()

    def _recordar_sitio(self):
        """Guarda la pantalla, el tamaño y el estado para la distribución de pantallas de ahora."""
        if not self.isVisible() or self.isMinimized():
            return
        pantallas = self._pantallas()
        normal = self.normalGeometry() if (self.isMaximized() or self.isFullScreen()) else self.geometry()
        sitio = {"pantalla": self.screen().name(), "maximizada": self.isMaximized(),
                 "geometria": [normal.x(), normal.y(), normal.width(), normal.height()]}
        ventanas = self.config["interfaz"].setdefault("ventanas", {})
        firma = distribucion.firma(pantallas)
        if ventanas.get(firma) != sitio:
            ventanas[firma] = sitio
            while len(ventanas) > 8:   # solo las últimas distribuciones
                ventanas.pop(next(iter(ventanas)))
            self.ajuste_cambiado.emit()

    def moveEvent(self, evento):
        super().moveEvent(evento)
        if getattr(self, "_colocada", False):   # (también llega mientras se construye)
            self._guardar_sitio.start()

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        if getattr(self, "_colocada", False):   # (también llega mientras se construye)
            self._guardar_sitio.start()

    def alternar_pantalla_completa(self):
        """F11: pantalla completa de verdad (sin barra de tareas) o volver a como estaba."""
        if self.isFullScreen():
            self.showMaximized() if self._antes_de_completa == "maximizada" else self.showNormal()
            self._estado_visible = self._antes_de_completa
        else:
            self._antes_de_completa = "maximizada" if self.isMaximized() else "normal"
            self._estado_visible = "completa"
            self.showFullScreen()

    def keyPressEvent(self, evento):
        # Escape sale de la pantalla completa (si nada de dentro lo ha usado antes)
        if evento.key() == Qt.Key_Escape and self.isFullScreen():
            self.alternar_pantalla_completa()
            return
        super().keyPressEvent(evento)

    def pantallas_cambiadas(self):
        """Se ha conectado o desconectado un monitor: si la ventana se ha quedado fuera de las
        pantallas que quedan, vuelve maximizada a una que existe."""
        if not self.isVisible():
            self._colocada = False   # se colocará al volver a mostrarla
            return
        pantallas = self._pantallas()
        g = self.frameGeometry()
        if distribucion.pantalla_de((g.x(), g.y(), g.width(), g.height()), pantallas) is None                 or not distribucion.geometria_valida((g.x(), g.y(), g.width(), g.height()), pantallas):
            self._colocada = False
            self.showNormal()
            self._colocar_al_abrir()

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
