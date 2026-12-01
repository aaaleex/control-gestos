"""Página Ajustes: atajos, cámara, detección, inicio con Windows y restablecer."""
import cv2
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QComboBox, QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget

import inicio_windows
from interfaz.controles import CapturaAtajo, Deslizador
from interfaz.pagina_apariencia import pagina_con_scroll, seccion

FPS = [15, 20, 30, 60]
CAMARAS_A_PROBAR = 5


class PaginaAjustes(QWidget):
    cambiado = Signal()            # guardar
    atajos_cambiados = Signal()    # volver a registrar los atajos globales
    pausar_atajos = Signal(bool)   # mientras se captura un atajo nuevo
    reiniciar_camara = Signal()    # cámara, FPS o confianza cambiados
    restablecer = Signal()

    def __init__(self, config, camara_activa):
        super().__init__()
        self.config = config
        self.camara_activa = camara_activa  # función: ¿está la cámara en uso ahora?
        pagina, capa = pagina_con_scroll("Ajustes")
        QVBoxLayout(self).setContentsMargins(0, 0, 0, 0)
        self.layout().addWidget(pagina)

        # --- Atajos ---
        marco, f = seccion("Atajos globales", "Funcionan aunque la ventana esté oculta. "
                                              "Haz clic en uno y pulsa la combinación nueva.")
        self.atajo_alternar = CapturaAtajo(config["atajos"]["activar_desactivar"])
        self.atajo_salir = CapturaAtajo(config["atajos"]["salir"])
        self.atajo_modo = CapturaAtajo(config["atajos"]["modo_pantalla"])
        self.error_atajo = QLabel(objectName="aviso")
        self.error_atajo.hide()
        f.addRow("Activar / desactivar", self.atajo_alternar)
        f.addRow("Salir del programa", self.atajo_salir)
        f.addRow("Modo pantalla", self.atajo_modo)
        f.addRow(self.error_atajo)
        capa.addWidget(marco)

        # --- Cámara ---
        marco, f = seccion("Cámara")
        self.camara = QComboBox()
        for i in range(CAMARAS_A_PROBAR):
            self.camara.addItem(f"Cámara {i}", i)
        self.boton_buscar = QPushButton("Buscar cámaras")
        self.texto_buscar = QLabel(objectName="secundario", wordWrap=True)
        self.texto_buscar.hide()  # solo se ve tras buscar
        self.fps = QComboBox()
        for n in FPS:
            self.fps.addItem(f"{n} fps", n)
        f.addRow("Cámara", self.camara)
        f.addRow("", self.boton_buscar)
        f.addRow(self.texto_buscar)
        f.addRow("Fotogramas por segundo", self.fps)
        f.addRow(QLabel("Más fps = gestos más rápidos y más consumo de CPU. Muchas webcams "
                        "no pasan de 30.", objectName="secundario", wordWrap=True))
        capa.addWidget(marco)

        # --- Detección ---
        marco, f = seccion("Detección")
        self.confianza = Deslizador(0.3, 0.9, 0.05, "{:.0%}")
        self.sin_mano = Deslizador(0.0, 2.0, 0.05, "{:.2f} s")
        self.max_cambio = Deslizador(0.3, 3.0, 0.1, "{:.1f} s")
        self.extra = Deslizador(0.0, 3.0, 0.1, "{:.1f} s")
        f.addRow("Confianza para detectar la mano", self.confianza)
        f.addRow("Reiniciar si la mano desaparece", self.sin_mano)
        f.addRow("Tiempo máximo entre dos poses", self.max_cambio)
        f.addRow("Tiempo extra en acciones delicadas", self.extra)
        capa.addWidget(marco)

        # --- Entrar y salir ---
        marco, f = seccion(
            "Entrar y salir",
            "Para abrirlo: el acceso directo «control-gestos» del escritorio o del menú Inicio "
            "(si ya está abierto, solo muestra la ventana). Para cerrarlo del todo: el botón "
            "«Salir del programa» de la izquierda, clic derecho en el icono de la bandeja → Salir, "
            "el atajo de salir o «Cerrar control-gestos» en el menú Inicio.")
        self.al_cerrar = QComboBox()
        for clave, texto in (("preguntar", "Preguntar qué hacer"),
                             ("bandeja", "Dejarlo en la bandeja"), ("salir", "Salir del programa")):
            self.al_cerrar.addItem(texto, clave)
        boton_accesos = QPushButton("Crear accesos directos (escritorio y menú Inicio)")
        boton_accesos.clicked.connect(self._crear_accesos)
        self.texto_accesos = QLabel(objectName="secundario", wordWrap=True)
        self.texto_accesos.hide()
        f.addRow("Al cerrar la ventana con la ✕", self.al_cerrar)
        f.addRow(boton_accesos)
        f.addRow(self.texto_accesos)
        capa.addWidget(marco)

        # --- Inicio ---
        marco, f = seccion("Al encender el PC")
        self.con_windows = QCheckBox("Iniciar con Windows")
        self.minimizado = QCheckBox("Iniciar minimizado en la bandeja del sistema")
        f.addRow(self.con_windows)
        f.addRow(self.minimizado)
        capa.addWidget(marco)

        # --- Restablecer ---
        marco, f = seccion("Restablecer", "Vuelve a poner todos los ajustes, la apariencia y los "
                                          "gestos predefinidos como al principio. Tus gestos propios "
                                          "se conservan (desactivados).")
        boton = QPushButton("Restablecer valores por defecto", objectName="boton_peligro")
        boton.clicked.connect(self._restablecer)
        f.addRow(boton)
        capa.addWidget(marco)
        capa.addStretch()

        self.cargar()
        for captura, clave in ((self.atajo_alternar, "activar_desactivar"), (self.atajo_salir, "salir"),
                               (self.atajo_modo, "modo_pantalla")):
            captura.capturando.connect(self.pausar_atajos)
            captura.capturado.connect(lambda texto, c=clave: self._poner_atajo(c, texto))
        self.boton_buscar.clicked.connect(self._buscar_camaras)
        self.camara.currentIndexChanged.connect(
            lambda: self._poner_camara("indice", self.camara.currentData()))
        self.fps.currentIndexChanged.connect(lambda: self._poner_camara("fps", self.fps.currentData()))
        self.confianza.cambiado.connect(self._poner_confianza)
        self.sin_mano.cambiado.connect(lambda v: self._poner_deteccion("tiempo_sin_mano", v))
        self.max_cambio.cambiado.connect(lambda v: self._poner_deteccion("tiempo_max_cambio", v))
        self.extra.cambiado.connect(lambda v: self._poner_deteccion("extra_delicadas", v))
        self.con_windows.toggled.connect(self._poner_inicio_windows)
        self.minimizado.toggled.connect(self._poner_minimizado)
        self.al_cerrar.currentIndexChanged.connect(self._poner_al_cerrar)

    def cargar(self):
        c = self.config
        controles = (self.camara, self.fps, self.con_windows, self.minimizado, self.al_cerrar)
        self.al_cerrar.blockSignals(True)
        self.al_cerrar.setCurrentIndex(max(0, self.al_cerrar.findData(c["interfaz"]["al_cerrar"])))
        for w in controles:
            w.blockSignals(True)
        self.atajo_alternar.poner(c["atajos"]["activar_desactivar"])
        self.atajo_salir.poner(c["atajos"]["salir"])
        self.atajo_modo.poner(c["atajos"]["modo_pantalla"])
        self.camara.setCurrentIndex(max(0, self.camara.findData(c["camara"]["indice"])))
        self.fps.setCurrentIndex(max(0, self.fps.findData(c["camara"]["fps"])))
        d = c["deteccion"]
        self.confianza.poner(d["confianza_minima"])
        self.sin_mano.poner(d["tiempo_sin_mano"])
        self.max_cambio.poner(d["tiempo_max_cambio"])
        self.extra.poner(d["extra_delicadas"])
        self.con_windows.setChecked(inicio_windows.esta_activado())
        self.minimizado.setChecked(c["interfaz"]["iniciar_minimizado"])
        for w in controles:
            w.blockSignals(False)

    # ---------- Cambios ----------

    def _poner_atajo(self, clave, texto):
        otros = [v for k, v in self.config["atajos"].items() if k != clave]
        if texto in otros:
            self.error_atajo.setText("Ese atajo ya se usa para otra cosa.")
            self.error_atajo.show()
            self.cargar()
            return
        self.error_atajo.hide()
        self.config["atajos"][clave] = texto
        self.atajos_cambiados.emit()
        self.cambiado.emit()

    def _poner_camara(self, clave, valor):
        self.config["camara"][clave] = valor
        self.reiniciar_camara.emit()
        self.cambiado.emit()

    def _poner_confianza(self, valor):
        self.config["deteccion"]["confianza_minima"] = valor
        self.reiniciar_camara.emit()  # el modelo se crea con esta confianza
        self.cambiado.emit()

    def _poner_deteccion(self, clave, valor):
        self.config["deteccion"][clave] = valor
        self.cambiado.emit()

    def _poner_inicio_windows(self, activado):
        try:
            inicio_windows.poner(activado)
        except Exception as error:
            QMessageBox.warning(self, "Iniciar con Windows", f"No se pudo cambiar: {error}")
            self.cargar()

    def _poner_al_cerrar(self):
        self.config["interfaz"]["al_cerrar"] = self.al_cerrar.currentData()
        self.cambiado.emit()

    def _crear_accesos(self):
        self.texto_accesos.show()
        try:
            inicio_windows.crear_accesos()
            self.texto_accesos.setText("✔ Creados en el escritorio y en el menú Inicio "
                                       "(«control-gestos» y «Cerrar control-gestos»).")
        except Exception as error:
            self.texto_accesos.setText(f"No se han podido crear: {error}")

    def _poner_minimizado(self, activado):
        self.config["interfaz"]["iniciar_minimizado"] = activado
        self.cambiado.emit()

    def _buscar_camaras(self):
        self.texto_buscar.show()
        if self.camara_activa():
            self.texto_buscar.setText("Desactiva el reconocimiento para buscar cámaras.")
            return
        self.texto_buscar.setText("Buscando… (las luces de las cámaras pueden encenderse un momento)")
        self.texto_buscar.repaint()
        encontradas = []
        for i in range(CAMARAS_A_PROBAR):
            captura = cv2.VideoCapture(i, cv2.CAP_DSHOW)
            funciona = captura.isOpened() and captura.read()[0]
            captura.release()
            self.camara.setItemText(i, f"Cámara {i}" + ("  ✔" if funciona else "  (no encontrada)"))
            if funciona:
                encontradas.append(i)
        self.texto_buscar.setText(f"Encontradas: {', '.join(map(str, encontradas))}" if encontradas
                                  else "No se ha encontrado ninguna cámara.")

    def _restablecer(self):
        if QMessageBox.question(self, "Restablecer",
                                "¿Restablecer todos los ajustes y gestos predefinidos?") == QMessageBox.Yes:
            self.restablecer.emit()
