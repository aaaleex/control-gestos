"""Pantalla Ajustes: atajos, cámara, detección, entrar y salir, inicio con Windows y
restablecer, en secciones de cristal (dos columnas si caben).

Los cambios se aplican al momento. Buscar cámaras se hace en otro hilo: probar cada cámara
tarda y la interfaz no debe quedarse congelada.
"""
import os

import cv2
from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QMessageBox, QVBoxLayout, QWidget

from sistema import inicio_windows
from interfaz.componentes.controles import Boton, Deslizador
from interfaz.componentes.formulario import CasillaInterruptor, SelectorOpciones, pagina_con_scroll, seccion
from interfaz.controles import CapturaAtajo
from interfaz.idioma import IDIOMAS, tr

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
    idioma_cambiado = Signal(str)      # el idioma nuevo (se aplica al reiniciar la ventana)
    pedir_reinicio = Signal()
    restaurar_copia = Signal(str)      # nombre de la copia
    pedir_tutorial = Signal()

    def __init__(self, config, camara_activa, copias=None):
        super().__init__()
        self.config = config
        self.copias = copias
        self.camara_activa = camara_activa  # función: ¿está la cámara en uso ahora?
        self.buscador = None
        pagina, capa = pagina_con_scroll(tr("Ajustes"), tr("Los cambios se aplican al momento."))
        QVBoxLayout(self).setContentsMargins(0, 0, 0, 0)
        self.layout().addWidget(pagina)
        self.capa = capa

        # --- Atajos ---
        marco, f = seccion(tr("Atajos globales"), tr("Funcionan aunque la ventana esté oculta. "
                                              "Haz clic en uno y pulsa la combinación nueva."))
        self.atajo_alternar = CapturaAtajo(config["atajos"]["activar_desactivar"])
        self.atajo_salir = CapturaAtajo(config["atajos"]["salir"])
        self.atajo_modo = CapturaAtajo(config["atajos"]["modo_pantalla"])
        self.atajo_deshacer = CapturaAtajo(config["atajos"]["deshacer"])
        self.atajo_chuleta = CapturaAtajo(config["atajos"]["chuleta"])
        self.error_atajo = QLabel(objectName="aviso")
        self.error_atajo.setWordWrap(True)
        self.error_atajo.hide()
        f.addRow(tr("Activar / desactivar"), self.atajo_alternar)
        f.addRow(tr("Salir del programa"), self.atajo_salir)
        f.addRow(tr("Modo pantalla"), self.atajo_modo)
        f.addRow(tr("Deshacer la última acción"), self.atajo_deshacer)
        f.addRow(tr("Ver mis gestos (chuleta)"), self.atajo_chuleta)
        f.addRow(self.error_atajo)
        capa.addWidget(marco)

        # --- Cámara ---
        marco, f = seccion(tr("Cámara"))
        self.camara = QComboBox()
        for i in range(CAMARAS_A_PROBAR):
            self.camara.addItem(tr("Cámara {i}", i=i), i)
        self.boton_buscar = Boton(tr("Buscar cámaras"), "search")
        self.texto_buscar = QLabel(objectName="secundario", wordWrap=True)
        self.texto_buscar.hide()  # solo se ve tras buscar
        self.fps = SelectorOpciones(nombre_accesible=tr("Fotogramas por segundo"))
        for n in FPS:
            self.fps.addItem(f"{n} fps", n)
        f.addRow(tr("Cámara"), self.camara)
        f.addRow("", self.boton_buscar)
        f.addRow(self.texto_buscar)
        f.addRow(tr("Fotogramas"), self.fps)
        f.addRow(QLabel(tr("Más fps = gestos más rápidos y más consumo de CPU. Muchas webcams "
                        "no pasan de 30."), objectName="secundario", wordWrap=True))
        capa.addWidget(marco)

        # --- Detección ---
        marco, f = seccion(tr("Detección"), tr("Afinan cuándo cuenta un gesto. Si se disparan solos, sube la "
                                        "confianza; si cuesta que se reconozcan, bájala."))
        self.confianza = Deslizador(0.3, 0.9, 0.05, "{:.0%}", nombre_accesible=tr("Confianza para detectar la mano"))
        self.sin_mano = Deslizador(0.0, 2.0, 0.05, "{:.2f} s", nombre_accesible=tr("Reiniciar si la mano desaparece"))
        self.max_cambio = Deslizador(0.3, 3.0, 0.1, "{:.1f} s", nombre_accesible=tr("Tiempo máximo entre dos poses"))
        self.extra = Deslizador(0.0, 3.0, 0.1, "{:.1f} s", nombre_accesible=tr("Tiempo extra en acciones delicadas"))
        f.addRow(tr("Confianza para detectar la mano"), self.confianza)
        f.addRow(tr("Reiniciar si la mano desaparece"), self.sin_mano)
        f.addRow(tr("Tiempo máximo entre dos poses"), self.max_cambio)
        f.addRow(tr("Tiempo extra en acciones delicadas"), self.extra)
        self.dos_manos = CasillaInterruptor(tr("Detectar dos manos"))
        self.dos_manos.setToolTip(tr("Busca hasta dos manos a la vez. Con una sola, MediaPipe trabaja menos: "
                                     "úsalo si los fps bajan mucho (los gestos de las dos manos no funcionarán)."))
        f.addRow(self.dos_manos)
        capa.addWidget(marco)

        # --- Entrar y salir ---
        marco, f = seccion(
            tr("Entrar y salir"),
            tr("Para abrirlo: el acceso directo «control-gestos» del escritorio o del menú Inicio "
            "(si ya está abierto, solo muestra la ventana). Para cerrarlo del todo: «Salir» en la "
            "barra lateral, clic derecho en el icono de la bandeja → Salir, el atajo de salir o "
            "«Cerrar control-gestos» en el menú Inicio."))
        self.al_cerrar = SelectorOpciones(nombre_accesible=tr("Al cerrar la ventana"))
        for clave, texto in (("preguntar", "Preguntar"), ("bandeja", "A la bandeja"), ("salir", "Salir")):
            self.al_cerrar.addItem(tr(texto), clave)
        boton_accesos = Boton(tr("Crear accesos directos"), "external-link")
        boton_accesos.setToolTip(tr("En el escritorio y en el menú Inicio"))
        boton_accesos.clicked.connect(self._crear_accesos)
        self.texto_accesos = QLabel(objectName="secundario", wordWrap=True)
        self.texto_accesos.hide()
        f.addRow(tr("Al cerrar con la ✕"), self.al_cerrar)
        f.addRow(boton_accesos)
        f.addRow(self.texto_accesos)
        capa.addWidget(marco)

        # --- Inicio ---
        marco, f = seccion(tr("Al encender el PC"))
        self.con_windows = CasillaInterruptor(tr("Iniciar con Windows"))
        self.minimizado = CasillaInterruptor(tr("Iniciar minimizado en la bandeja"))
        f.addRow(self.con_windows)
        f.addRow(self.minimizado)
        capa.addWidget(marco)

        # --- Idioma ---
        marco, f = seccion(tr("Idioma"), tr("El idioma de la interfaz. Automático usa el de Windows."))
        self.idioma = SelectorOpciones(nombre_accesible=tr("Idioma"))
        self.idioma.addItem(tr("Automático"), "auto")
        for codigo, nombre in IDIOMAS.items():
            self.idioma.addItem(nombre, codigo)
        f.addRow(self.idioma)
        self.fila_reinicio = QWidget()
        capa_reinicio = QHBoxLayout(self.fila_reinicio)
        capa_reinicio.setContentsMargins(0, 0, 0, 0)
        capa_reinicio.addWidget(QLabel(tr("Se aplica al volver a abrir la ventana."), objectName="secundario"), stretch=1)
        reiniciar = Boton(tr("Reiniciar ahora"), "refresh-cw", "boton_plano")
        reiniciar.clicked.connect(self.pedir_reinicio)
        capa_reinicio.addWidget(reiniciar)
        self.fila_reinicio.hide()
        f.addRow(self.fila_reinicio)
        capa.addWidget(marco)

        # --- Copias de seguridad ---
        if copias is not None:
            marco, f = seccion(tr("Copias de seguridad"),
                               tr("Se hace una copia de tu configuración y tus gestos al abrir el programa (si algo "
                                  "ha cambiado). Se guardan las 10 últimas."))
            self.lista_copias = QVBoxLayout()
            self.lista_copias.setSpacing(4)
            f.addRow(self.lista_copias)
            botones = QHBoxLayout()
            ahora = Boton(tr("Hacer una copia ahora"), "download")
            ahora.clicked.connect(self._copia_ahora)
            carpeta = Boton(tr("Abrir la carpeta"), "folder", "boton_plano")
            carpeta.clicked.connect(lambda: os.startfile(str(copias.carpeta)) if copias.carpeta.exists() else None)
            botones.addWidget(ahora)
            botones.addWidget(carpeta)
            botones.addStretch(1)
            f.addRow(botones)
            self.texto_copias = QLabel(objectName="secundario", wordWrap=True)
            f.addRow(self.texto_copias)
            capa.addWidget(marco)
            self._listar_copias()

        # --- Ayuda ---
        marco, f = seccion(tr("Ayuda"))
        tutorial = Boton(tr("Ver el tutorial"), "circle-help")
        tutorial.clicked.connect(self.pedir_tutorial)
        f.addRow(tutorial)
        f.addRow(QLabel(tr("Pulsa Ctrl+K en cualquier momento para buscar una pantalla, un gesto o un ajuste."),
                        objectName="secundario", wordWrap=True))
        capa.addWidget(marco)

        # --- Restablecer ---
        marco, f = seccion(tr("Restablecer"), tr("Vuelve a poner todos los ajustes, la apariencia y los "
                                          "gestos predefinidos como al principio. Tus gestos propios "
                                          "se conservan (desactivados)."))
        boton = Boton(tr("Restablecer valores por defecto"), "rotate-ccw", "boton_peligro")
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
        self.dos_manos.toggled.connect(self._poner_dos_manos)
        self.con_windows.toggled.connect(self._poner_inicio_windows)
        self.minimizado.toggled.connect(self._poner_minimizado)
        self.al_cerrar.currentIndexChanged.connect(self._poner_al_cerrar)
        self.idioma.currentIndexChanged.connect(self._poner_idioma)

    def anadir_seccion(self, marco):
        """Otras partes del programa añaden aquí sus secciones (copias de seguridad, idioma...)."""
        self.capa.addWidget(marco)

    def cargar(self):
        c = self.config
        controles = (self.camara, self.fps, self.con_windows, self.minimizado, self.al_cerrar, self.idioma,
                     self.dos_manos)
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
        self.dos_manos.setChecked(d.get("max_manos", 2) >= 2)
        self.con_windows.setChecked(inicio_windows.esta_activado())
        self.minimizado.setChecked(c["interfaz"]["iniciar_minimizado"])
        self.idioma.setCurrentIndex(max(0, self.idioma.findData(c["interfaz"].get("idioma", "auto"))))
        for w in controles:
            w.blockSignals(False)

    # ---------- Cambios ----------

    def _poner_atajo(self, clave, texto):
        otros = [v for k, v in self.config["atajos"].items() if k != clave]
        if texto in otros:
            self.error_atajo.setText(tr("Ese atajo ya se usa para otra cosa."))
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

    def _poner_dos_manos(self, activado):
        self.config["deteccion"]["max_manos"] = 2 if activado else 1
        self.reiniciar_camara.emit()  # el modelo se crea con este número de manos
        self.cambiado.emit()

    def _poner_deteccion(self, clave, valor):
        self.config["deteccion"][clave] = valor
        self.cambiado.emit()

    def _poner_inicio_windows(self, activado):
        try:
            inicio_windows.poner(activado)
        except Exception as error:
            QMessageBox.warning(self, tr("Iniciar con Windows"), tr("No se pudo cambiar: {error}", error=error))
            self.cargar()

    def _poner_al_cerrar(self):
        self.config["interfaz"]["al_cerrar"] = self.al_cerrar.currentData()
        self.cambiado.emit()

    def _crear_accesos(self):
        self.texto_accesos.show()
        try:
            inicio_windows.crear_accesos()
            self.texto_accesos.setText(tr("✔ Creados en el escritorio y en el menú Inicio "
                                       "(«control-gestos» y «Cerrar control-gestos»)."))
        except Exception as error:
            self.texto_accesos.setText(tr("No se han podido crear: {error}", error=error))

    def _poner_minimizado(self, activado):
        self.config["interfaz"]["iniciar_minimizado"] = activado
        self.cambiado.emit()

    def _buscar_camaras(self):
        self.texto_buscar.show()
        if self.camara_activa():
            self.texto_buscar.setText(tr("Desactiva el reconocimiento para buscar cámaras."))
            return
        if self.buscador is not None and self.buscador.isRunning():
            return
        self.texto_buscar.setText(tr("Buscando… (las luces de las cámaras pueden encenderse un momento)"))
        self.boton_buscar.setEnabled(False)
        self.encontradas = []
        self.buscador = BuscadorCamaras(self)
        self.buscador.encontrada.connect(self._al_probar_camara)
        self.buscador.finished.connect(self._fin_busqueda)
        self.buscador.start()

    def _al_probar_camara(self, i, funciona):
        self.camara.setItemText(i, tr("Cámara {i}", i=i) + ("  ✔" if funciona else "  " + tr("(no encontrada)")))
        if funciona:
            self.encontradas.append(i)

    def _fin_busqueda(self):
        self.boton_buscar.setEnabled(True)
        self.texto_buscar.setText(tr("Encontradas: {lista}", lista=", ".join(map(str, self.encontradas))) if self.encontradas
                                  else tr("No se ha encontrado ninguna cámara."))

    def _poner_idioma(self):
        self.config["interfaz"]["idioma"] = self.idioma.currentData()
        self.fila_reinicio.show()
        self.cambiado.emit()
        self.idioma_cambiado.emit(self.idioma.currentData())

    def _listar_copias(self):
        while self.lista_copias.count():
            w = self.lista_copias.takeAt(0).widget()
            if w:
                w.deleteLater()
        copias = self.copias.listar()
        if not copias:
            self.lista_copias.addWidget(QLabel(tr("Todavía no hay ninguna copia."), objectName="secundario"))
        for nombre, fecha, tamano in copias[:5]:
            fila = QWidget()
            capa = QHBoxLayout(fila)
            capa.setContentsMargins(0, 0, 0, 0)
            capa.addWidget(QLabel(fecha, objectName="nombre_fila"))
            capa.addWidget(QLabel(f"{tamano:.0f} KB", objectName="tenue"), stretch=1)
            boton = Boton(tr("Restaurar"), "rotate-ccw", "boton_plano")
            boton.clicked.connect(lambda _=False, n=nombre, f=fecha: self._restaurar(n, f))
            capa.addWidget(boton)
            self.lista_copias.addWidget(fila)

    def _copia_ahora(self):
        nombre = self.copias.crear(solo_si_cambia=False)
        self.texto_copias.setText(tr("✔ Copia hecha.") if nombre else tr("No hay nada que copiar todavía."))
        self._listar_copias()

    def _restaurar(self, nombre, fecha):
        if QMessageBox.question(self, tr("Restaurar copia"),
                                tr("¿Volver a la configuración del {fecha}? Antes se guarda una copia de la actual, "
                                   "y el programa se vuelve a abrir.", fecha=fecha)) == QMessageBox.Yes:
            self.restaurar_copia.emit(nombre)

    def _restablecer(self):
        if QMessageBox.question(self, tr("Restablecer"),
                                tr("¿Restablecer todos los ajustes y gestos predefinidos?")) == QMessageBox.Yes:
            self.restablecer.emit()
