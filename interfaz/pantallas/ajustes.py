"""Pantalla Ajustes: atajos, cámara, detección, entrar y salir, inicio con Windows y
restablecer, en secciones de cristal (dos columnas si caben).

Los cambios se aplican al momento. Buscar cámaras se hace en otro hilo: probar cada cámara
tarda y la interfaz no debe quedarse congelada.
"""
import cv2
from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QComboBox, QLabel, QMessageBox, QVBoxLayout, QWidget

import inicio_windows
from interfaz.componentes.controles import Boton, Deslizador
from interfaz.componentes.formulario import CasillaInterruptor, SelectorOpciones, pagina_con_scroll, seccion
from interfaz.controles import CapturaAtajo

FPS = [15, 20, 30, 60]
CAMARAS_A_PROBAR = 5


class BuscadorCamaras(QThread):
    """Prueba qué cámaras funcionan (en otro hilo: cada una puede tardar un segundo)."""
    encontrada = Signal(int, bool)

    def run(self):
        for i in range(CAMARAS_A_PROBAR):
            captura = cv2.VideoCapture(i, cv2.CAP_DSHOW)
            funciona = bool(captura.isOpened() and captura.read()[0])
            captura.release()
            self.encontrada.emit(i, funciona)


class PantallaAjustes(QWidget):
    cambiado = Signal()            # guardar
    atajos_cambiados = Signal()    # volver a registrar los atajos globales
    pausar_atajos = Signal(bool)   # mientras se captura un atajo nuevo
    reiniciar_camara = Signal()    # cámara, FPS o confianza cambiados
    restablecer = Signal()

    def __init__(self, config, camara_activa):
        super().__init__()
        self.config = config
        self.camara_activa = camara_activa  # función: ¿está la cámara en uso ahora?
        self.buscador = None
        pagina, capa = pagina_con_scroll("Ajustes", "Los cambios se aplican al momento.")
        QVBoxLayout(self).setContentsMargins(0, 0, 0, 0)
        self.layout().addWidget(pagina)
        self.capa = capa

        # --- Atajos ---
        marco, f = seccion("Atajos globales", "Funcionan aunque la ventana esté oculta. "
                                              "Haz clic en uno y pulsa la combinación nueva.")
        self.atajo_alternar = CapturaAtajo(config["atajos"]["activar_desactivar"])
        self.atajo_salir = CapturaAtajo(config["atajos"]["salir"])
        self.atajo_modo = CapturaAtajo(config["atajos"]["modo_pantalla"])
        self.atajo_deshacer = CapturaAtajo(config["atajos"]["deshacer"])
        self.atajo_chuleta = CapturaAtajo(config["atajos"]["chuleta"])
        self.error_atajo = QLabel(objectName="aviso")
        self.error_atajo.setWordWrap(True)
        self.error_atajo.hide()
        f.addRow("Activar / desactivar", self.atajo_alternar)
        f.addRow("Salir del programa", self.atajo_salir)
        f.addRow("Modo pantalla", self.atajo_modo)
        f.addRow("Deshacer la última acción", self.atajo_deshacer)
        f.addRow("Ver mis gestos (chuleta)", self.atajo_chuleta)
        f.addRow(self.error_atajo)
        capa.addWidget(marco)

        # --- Cámara ---
        marco, f = seccion("Cámara")
        self.camara = QComboBox()
        for i in range(CAMARAS_A_PROBAR):
            self.camara.addItem(f"Cámara {i}", i)
        self.boton_buscar = Boton("Buscar cámaras", "search")
        self.texto_buscar = QLabel(objectName="secundario", wordWrap=True)
        self.texto_buscar.hide()  # solo se ve tras buscar
        self.fps = SelectorOpciones(nombre_accesible="Fotogramas por segundo")
        for n in FPS:
            self.fps.addItem(f"{n} fps", n)
        f.addRow("Cámara", self.camara)
        f.addRow("", self.boton_buscar)
        f.addRow(self.texto_buscar)
        f.addRow("Fotogramas", self.fps)
        f.addRow(QLabel("Más fps = gestos más rápidos y más consumo de CPU. Muchas webcams "
                        "no pasan de 30.", objectName="secundario", wordWrap=True))
        capa.addWidget(marco)

        # --- Detección ---
        marco, f = seccion("Detección", "Afinan cuándo cuenta un gesto. Si se disparan solos, sube la "
                                        "confianza; si cuesta que se reconozcan, bájala.")
        self.confianza = Deslizador(0.3, 0.9, 0.05, "{:.0%}", nombre_accesible="Confianza para detectar la mano")
        self.sin_mano = Deslizador(0.0, 2.0, 0.05, "{:.2f} s", nombre_accesible="Reiniciar si la mano desaparece")
        self.max_cambio = Deslizador(0.3, 3.0, 0.1, "{:.1f} s", nombre_accesible="Tiempo máximo entre dos poses")
        self.extra = Deslizador(0.0, 3.0, 0.1, "{:.1f} s", nombre_accesible="Tiempo extra en acciones delicadas")
        f.addRow("Confianza para detectar la mano", self.confianza)
        f.addRow("Reiniciar si la mano desaparece", self.sin_mano)
        f.addRow("Tiempo máximo entre dos poses", self.max_cambio)
        f.addRow("Tiempo extra en acciones delicadas", self.extra)
        capa.addWidget(marco)

        # --- Entrar y salir ---
        marco, f = seccion(
            "Entrar y salir",
            "Para abrirlo: el acceso directo «control-gestos» del escritorio o del menú Inicio "
            "(si ya está abierto, solo muestra la ventana). Para cerrarlo del todo: «Salir» en la "
            "barra lateral, clic derecho en el icono de la bandeja → Salir, el atajo de salir o "
            "«Cerrar control-gestos» en el menú Inicio.")
        self.al_cerrar = SelectorOpciones(nombre_accesible="Al cerrar la ventana")
        for clave, texto in (("preguntar", "Preguntar"), ("bandeja", "A la bandeja"), ("salir", "Salir")):
            self.al_cerrar.addItem(texto, clave)
        boton_accesos = Boton("Crear accesos directos", "external-link")
        boton_accesos.setToolTip("En el escritorio y en el menú Inicio")
        boton_accesos.clicked.connect(self._crear_accesos)
        self.texto_accesos = QLabel(objectName="secundario", wordWrap=True)
        self.texto_accesos.hide()
        f.addRow("Al cerrar con la ✕", self.al_cerrar)
        f.addRow(boton_accesos)
        f.addRow(self.texto_accesos)
        capa.addWidget(marco)

        # --- Inicio ---
        marco, f = seccion("Al encender el PC")
        self.con_windows = CasillaInterruptor("Iniciar con Windows")
        self.minimizado = CasillaInterruptor("Iniciar minimizado en la bandeja")
        f.addRow(self.con_windows)
        f.addRow(self.minimizado)
        capa.addWidget(marco)

        # --- Restablecer ---
        marco, f = seccion("Restablecer", "Vuelve a poner todos los ajustes, la apariencia y los "
                                          "gestos predefinidos como al principio. Tus gestos propios "
                                          "se conservan (desactivados).")
        boton = Boton("Restablecer valores por defecto", "rotate-ccw", "boton_peligro")
        boton.clicked.connect(self._restablecer)
        f.addRow(boton)
        capa.addWidget(marco)

        self.cargar()
        for captura, clave in ((self.atajo_alternar, "activar_desactivar"), (self.atajo_salir, "salir"),
                               (self.atajo_modo, "modo_pantalla"), (self.atajo_deshacer, "deshacer"),
                               (self.atajo_chuleta, "chuleta")):
            captura.capturando.connect(self.pausar_atajos)
            captura.capturado.connect(lambda texto, c=clave: self._poner_atajo(c, texto))
        self.boton_buscar.clicked.connect(self._buscar_camaras)
        self.camara.currentIndexChanged.connect(lambda: self._poner_camara("indice", self.camara.currentData()))
        self.fps.currentIndexChanged.connect(lambda: self._poner_camara("fps", self.fps.currentData()))
        self.confianza.cambiado.connect(self._poner_confianza)
        self.sin_mano.cambiado.connect(lambda v: self._poner_deteccion("tiempo_sin_mano", v))
        self.max_cambio.cambiado.connect(lambda v: self._poner_deteccion("tiempo_max_cambio", v))
        self.extra.cambiado.connect(lambda v: self._poner_deteccion("extra_delicadas", v))
        self.con_windows.toggled.connect(self._poner_inicio_windows)
        self.minimizado.toggled.connect(self._poner_minimizado)
        self.al_cerrar.currentIndexChanged.connect(self._poner_al_cerrar)

    def anadir_seccion(self, marco):
        """Otras partes del programa añaden aquí sus secciones (copias de seguridad, idioma...)."""
        self.capa.addWidget(marco)

    def cargar(self):
        c = self.config
        controles = (self.camara, self.fps, self.con_windows, self.minimizado, self.al_cerrar)
        for w in controles:
            w.blockSignals(True)
        self.al_cerrar.setCurrentIndex(max(0, self.al_cerrar.findData(c["interfaz"]["al_cerrar"])))
        self.atajo_alternar.poner(c["atajos"]["activar_desactivar"])
        self.atajo_salir.poner(c["atajos"]["salir"])
        self.atajo_modo.poner(c["atajos"]["modo_pantalla"])
        self.atajo_deshacer.poner(c["atajos"]["deshacer"])
        self.atajo_chuleta.poner(c["atajos"]["chuleta"])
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
        if self.buscador is not None and self.buscador.isRunning():
            return
        self.texto_buscar.setText("Buscando… (las luces de las cámaras pueden encenderse un momento)")
        self.boton_buscar.setEnabled(False)
        self.encontradas = []
        self.buscador = BuscadorCamaras(self)
        self.buscador.encontrada.connect(self._al_probar_camara)
        self.buscador.finished.connect(self._fin_busqueda)
        self.buscador.start()

    def _al_probar_camara(self, i, funciona):
        self.camara.setItemText(i, f"Cámara {i}" + ("  ✔" if funciona else "  (no encontrada)"))
        if funciona:
            self.encontradas.append(i)

    def _fin_busqueda(self):
        self.boton_buscar.setEnabled(True)
        self.texto_buscar.setText(f"Encontradas: {', '.join(map(str, self.encontradas))}" if self.encontradas
                                  else "No se ha encontrado ninguna cámara.")

    def _restablecer(self):
        if QMessageBox.question(self, "Restablecer",
                                "¿Restablecer todos los ajustes y gestos predefinidos?") == QMessageBox.Yes:
            self.restablecer.emit()
