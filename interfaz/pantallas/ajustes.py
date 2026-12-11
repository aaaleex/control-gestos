"""Pantalla Ajustes: atajos, cámara, detección, seguimiento de la mano (avanzado),
diagnóstico, entrar y salir, inicio con Windows y restablecer, en secciones de cristal.

Los cambios se aplican al momento. Buscar cámaras se hace en otro hilo: probar cada cámara
tarda y la interfaz no debe quedarse congelada.
"""
import copy
import os
import webbrowser

import cv2
from PySide6.QtCore import QThread, QTimer, Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QMessageBox, QVBoxLayout, QWidget

from sistema import inicio_windows
from interfaz.componentes.controles import Boton, Deslizador
from interfaz.componentes.formulario import (CasillaInterruptor, Plegable, SelectorOpciones, pagina_con_scroll,
                                             seccion)
from interfaz.tema import tokens
from interfaz.controles import CapturaAtajo
from interfaz.idioma import IDIOMAS, tr
from nucleo.config import POR_DEFECTO
from servicios.actualizaciones import URL_DESCARGAS, BuscadorActualizaciones
from version import __version__

FPS = [15, 20, 30, 60]
UMBRALES = ("confianza_deteccion", "confianza_presencia", "confianza_seguimiento")
CAMARAS_A_PROBAR = 5


def valores_optimos(datos):
    """Claves del diagnóstico cuyo valor es óptimo (se pintan en verde)."""
    optimo = tokens.DIAGNOSTICO_OPTIMO
    claves = set()
    if datos.get("latencia_ms") is not None and datos["latencia_ms"] < optimo["latencia_ms"]:
        claves.add("latencia")
    if datos.get("fps") and datos["fps"] >= optimo["fps"]:
        claves.add("fps")
    if datos.get("confianza") is not None and datos["confianza"] >= optimo["confianza"]:
        claves.add("confianza")
    return claves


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
    pedir_practicar = Signal()         # el tutorial, solo las lecciones de gestos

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
        self.atajo_mano = CapturaAtajo(config["atajos"]["mostrar_mano"])
        self.atajo_siguiente = CapturaAtajo(config["atajos"]["pantalla_siguiente"])
        self.atajo_deshacer = CapturaAtajo(config["atajos"]["deshacer"])
        self.atajo_chuleta = CapturaAtajo(config["atajos"]["chuleta"])
        self.error_atajo = QLabel(objectName="aviso")
        self.error_atajo.setWordWrap(True)
        self.error_atajo.hide()
        f.addRow(tr("Activar / desactivar"), self.atajo_alternar)
        f.addRow(tr("Salir del programa"), self.atajo_salir)
        f.addRow(tr("Modo pantalla"), self.atajo_modo)
        f.addRow(tr("Mostrar u ocultar la mano"), self.atajo_mano)
        f.addRow(tr("Pasar a la pantalla siguiente"), self.atajo_siguiente)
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
        # El selector y «Buscar cámaras», en la misma fila
        fila_camara = QWidget()
        capa_camara = QHBoxLayout(fila_camara)
        capa_camara.setContentsMargins(0, 0, 0, 0)
        capa_camara.setSpacing(tokens.ESPACIO["s"])
        capa_camara.addWidget(self.camara, stretch=1)
        capa_camara.addWidget(self.boton_buscar)
        f.addRow(tr("Cámara"), fila_camara)
        f.addRow(self.texto_buscar)
        self.resolucion = SelectorOpciones(nombre_accesible=tr("Resolución"))
        # 1280x720 da más precisión con la mano lejos; 640x480 gasta menos CPU
        self.resolucion.addItem("1280 × 720", "1280x720")
        self.resolucion.addItem("640 × 480", "640x480")
        f.addRow(tr("Fotogramas"), self.fps)
        f.addRow(tr("Resolución"), self.resolucion)
        f.addRow(QLabel(tr("Más fps = gestos más rápidos y más consumo de CPU. Muchas webcams "
                        "no pasan de 30."), objectName="secundario", wordWrap=True))
        f.addRow(QLabel(tr("1280 × 720 sigue mejor la mano lejos de la cámara; 640 × 480 gasta menos CPU."),
                        objectName="secundario", wordWrap=True))
        capa.addWidget(marco)

        # --- Detección ---
        marco, f = seccion(tr("Detección"), tr("Afinan cuándo cuenta un gesto."))
        self.sin_mano = Deslizador(0.0, 2.0, 0.05, "{:.2f} s", nombre_accesible=tr("Reiniciar si la mano desaparece"))
        self.max_cambio = Deslizador(0.3, 3.0, 0.1, "{:.1f} s", nombre_accesible=tr("Tiempo máximo entre dos poses"))
        self.extra = Deslizador(0.0, 3.0, 0.1, "{:.1f} s", nombre_accesible=tr("Tiempo extra en acciones delicadas"))
        f.addRow(tr("Reiniciar si la mano desaparece"), self.sin_mano)
        f.addRow(tr("Tiempo máximo entre dos poses"), self.max_cambio)
        f.addRow(tr("Tiempo extra en acciones delicadas"), self.extra)
        self.dos_manos = CasillaInterruptor(tr("Detectar dos manos"))
        self.dos_manos.setToolTip(tr("Busca hasta dos manos a la vez. Con una sola, MediaPipe trabaja menos: "
                                     "úsalo si los fps bajan mucho (los gestos de las dos manos no funcionarán)."))
        f.addRow(self.dos_manos)
        capa.addWidget(marco)

        # --- Seguimiento de la mano (avanzado) ---
        marco, f = seccion(tr("Seguimiento de la mano (avanzado)"),
                           tr("Si el esqueleto se pierde, baja «seguir viéndola»; si aparecen manos donde "
                              "no las hay, sube «encontrar la mano». Si tiembla, baja el corte mínimo; si "
                              "va con retraso, sube la respuesta."))
        # Los parámetros técnicos van en un bloque plegable, cerrado por defecto
        self.expertos = Plegable(tr("Ajustes expertos de seguimiento"), bool(config["interfaz"]["expertos_abiertos"]))
        self.expertos.cambiado.connect(self._recordar_expertos)
        f.addRow(self.expertos)
        f = self.expertos.formulario
        self.umbrales = {
            "confianza_deteccion": Deslizador(0.3, 0.9, 0.05, "{:.0%}", nombre_accesible=tr("Confianza para encontrar la mano")),
            "confianza_presencia": Deslizador(0.3, 0.9, 0.05, "{:.0%}", nombre_accesible=tr("Confianza para seguir viéndola")),
            "confianza_seguimiento": Deslizador(0.3, 0.9, 0.05, "{:.0%}", nombre_accesible=tr("Confianza para no volver a buscarla")),
        }
        f.addRow(tr("Confianza para encontrar la mano"), self.umbrales["confianza_deteccion"])
        f.addRow(tr("Confianza para seguir viéndola"), self.umbrales["confianza_presencia"])
        f.addRow(tr("Confianza para no volver a buscarla"), self.umbrales["confianza_seguimiento"])
        self.corte = Deslizador(0.2, 5.0, 0.1, "{:.1f} Hz", nombre_accesible=tr("Corte mínimo del filtro"))
        self.beta = Deslizador(0.0, 40.0, 1.0, "{:.0f}", nombre_accesible=tr("Respuesta al moverla deprisa"))
        self.retener = Deslizador(0.0, 1.0, 0.05, "{:.2f} s", nombre_accesible=tr("Mantener la mano al perderla"))
        f.addRow(tr("Corte mínimo del filtro"), self.corte)
        f.addRow(QLabel(tr("Filtro One Euro con la mano quieta: más bajo, menos temblor y algo más de retraso."),
                        objectName="secundario", wordWrap=True))
        f.addRow(tr("Respuesta al moverla deprisa"), self.beta)
        f.addRow(tr("Mantener la mano al perderla"), self.retener)
        self.rechazar = CasillaInterruptor(tr("Descartar fotogramas imposibles"))
        self.rechazar.setToolTip(tr("Si los huesos de los dedos cambian de longitud de forma absurda de un "
                                    "fotograma a otro, ese fotograma se ignora."))
        f.addRow(self.rechazar)
        recomendados = Boton(tr("Restablecer valores recomendados"), "rotate-ccw", "boton_plano")
        recomendados.clicked.connect(self._recomendados)
        f.addRow(recomendados)
        capa.addWidget(marco)

        # --- Diagnóstico ---
        marco, f = seccion(tr("Diagnóstico"), tr("Cómo va el seguimiento ahora mismo. Se actualiza cada segundo "
                                                 "con la cámara encendida."))
        self.diag = {clave: QLabel("—", objectName="nombre_fila") for clave in
                     ("fps", "latencia", "confianza", "perdidas", "resolucion")}
        f.addRow(tr("Fotogramas por segundo"), self.diag["fps"])
        f.addRow(tr("Latencia (cámara → gestos)"), self.diag["latencia"])
        f.addRow(tr("Confianza de la mano"), self.diag["confianza"])
        f.addRow(tr("Pérdidas de seguimiento"), self.diag["perdidas"])
        f.addRow(tr("Resolución real de la cámara"), self.diag["resolucion"])
        self.texto_diag = QLabel(tr("Activa el reconocimiento para ver las cifras."), objectName="secundario",
                                 wordWrap=True)
        f.addRow(self.texto_diag)
        capa.addWidget(marco)
        # Los umbrales obligan a crear otra vez el modelo: se espera a soltar el deslizador
        self._reinicio_pendiente = QTimer(self, singleShot=True, interval=700)
        self._reinicio_pendiente.timeout.connect(self.reiniciar_camara)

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
        # Cómo se abre la ventana (F11 cambia a pantalla completa en cualquier momento)
        self.inicio_ventana = SelectorOpciones(nombre_accesible=tr("Al abrir la ventana"))
        for clave, texto in (("maximizada", tr("Maximizada")), ("completa", tr("Pantalla completa")),
                             ("recordar", tr("Recordar tamaño"))):
            self.inicio_ventana.addItem(texto, clave)
        f.addRow(tr("Al abrir la ventana"), self.inicio_ventana)
        f.addRow(QLabel(tr("F11: pantalla completa; Escape para salir de ella. El sitio de la ventana se "
                           "recuerda por cada distribución de pantallas."), objectName="secundario", wordWrap=True))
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

        # --- Versión y actualizaciones ---
        marco, f = seccion(tr("Versión"), tr("Buscar actualizaciones solo consulta "
                                             "control-gestos.vercel.app/versiones.json: no envía ningún dato "
                                             "tuyo ni descarga o instala nada por su cuenta."))
        self.texto_version = QLabel(tr("Versión {v}", v=__version__), objectName="nombre_fila")
        f.addRow(self.texto_version)
        self.buscador_actualizaciones = None
        fila = QHBoxLayout()
        self.boton_actualizar = Boton(tr("Buscar actualizaciones"), "refresh-cw")
        self.boton_actualizar.clicked.connect(self._buscar_actualizaciones)
        self.boton_web = Boton(tr("Abrir la web de descargas"), "external-link", "boton_plano")
        self.boton_web.clicked.connect(lambda: webbrowser.open(URL_DESCARGAS))
        self.boton_web.hide()   # solo si hay una versión nueva
        fila.addWidget(self.boton_actualizar)
        fila.addWidget(self.boton_web)
        fila.addStretch(1)
        f.addRow(fila)
        self.texto_actualizar = QLabel(objectName="secundario", wordWrap=True)
        self.texto_actualizar.hide()
        f.addRow(self.texto_actualizar)
        self.avisar_actualizaciones = CasillaInterruptor(tr("Avisarme cuando haya una versión nueva"))
        self.avisar_actualizaciones.setToolTip(tr("Al abrir el programa (como mucho una vez al día) comprueba si "
                                                  "hay una versión nueva y te avisa. Apagado, el programa no se "
                                                  "conecta a internet por su cuenta."))
        f.addRow(self.avisar_actualizaciones)
        capa.addWidget(marco)

        # --- Ayuda ---
        marco, f = seccion(tr("Ayuda"))
        tutorial = Boton(tr("Ver el tutorial"), "circle-help")
        tutorial.clicked.connect(self.pedir_tutorial)
        practicar = Boton(tr("Practicar gestos"), "hand")
        practicar.clicked.connect(self.pedir_practicar)
        botones_ayuda = QHBoxLayout()
        botones_ayuda.setSpacing(tokens.ESPACIO["s"])
        botones_ayuda.addWidget(tutorial)
        botones_ayuda.addWidget(practicar)
        botones_ayuda.addStretch(1)
        f.addRow(botones_ayuda)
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
                               (self.atajo_modo, "modo_pantalla"), (self.atajo_mano, "mostrar_mano"),
                               (self.atajo_siguiente, "pantalla_siguiente"), (self.atajo_deshacer, "deshacer"),
                               (self.atajo_chuleta, "chuleta")):
            captura.capturando.connect(self.pausar_atajos)
            captura.capturado.connect(lambda texto, c=clave: self._poner_atajo(c, texto))
        self.boton_buscar.clicked.connect(self._buscar_camaras)
        self.camara.currentIndexChanged.connect(lambda: self._poner_camara("indice", self.camara.currentData()))
        self.fps.currentIndexChanged.connect(lambda: self._poner_camara("fps", self.fps.currentData()))
        self.resolucion.currentIndexChanged.connect(self._poner_resolucion)
        for clave, control in self.umbrales.items():
            control.cambiado.connect(lambda v, c=clave: self._poner_umbral(c, v))
        for control, clave in ((self.corte, "corte_minimo"), (self.beta, "beta"), (self.retener, "retener")):
            control.cambiado.connect(lambda v, c=clave: self._poner_seguimiento(c, v))
        self.rechazar.toggled.connect(lambda v: self._poner_seguimiento("rechazar_saltos", v))
        self.sin_mano.cambiado.connect(lambda v: self._poner_deteccion("tiempo_sin_mano", v))
        self.max_cambio.cambiado.connect(lambda v: self._poner_deteccion("tiempo_max_cambio", v))
        self.extra.cambiado.connect(lambda v: self._poner_deteccion("extra_delicadas", v))
        self.dos_manos.toggled.connect(self._poner_dos_manos)
        self.con_windows.toggled.connect(self._poner_inicio_windows)
        self.minimizado.toggled.connect(self._poner_minimizado)
        self.inicio_ventana.currentIndexChanged.connect(self._poner_inicio_ventana)
        self.al_cerrar.currentIndexChanged.connect(self._poner_al_cerrar)
        self.idioma.currentIndexChanged.connect(self._poner_idioma)
        self.avisar_actualizaciones.toggled.connect(self._poner_avisar_actualizaciones)

    def anadir_seccion(self, marco):
        """Otras partes del programa añaden aquí sus secciones (copias de seguridad, idioma...)."""
        self.capa.addWidget(marco)

    def insertar_seccion(self, marco, posicion=0):
        """Como anadir_seccion, pero en esa posición (0 = la primera)."""
        self.capa.insertWidget(posicion, marco)

    def cargar(self):
        c = self.config
        controles = (self.camara, self.fps, self.con_windows, self.minimizado, self.inicio_ventana, self.al_cerrar, self.idioma,
                     self.avisar_actualizaciones, self.dos_manos, self.resolucion, self.rechazar, self.corte, self.beta, self.retener,
                     *self.umbrales.values())
        for w in controles:
            w.blockSignals(True)
        self.al_cerrar.setCurrentIndex(max(0, self.al_cerrar.findData(c["interfaz"]["al_cerrar"])))
        self.atajo_alternar.poner(c["atajos"]["activar_desactivar"])
        self.atajo_salir.poner(c["atajos"]["salir"])
        self.atajo_modo.poner(c["atajos"]["modo_pantalla"])
        self.atajo_mano.poner(c["atajos"]["mostrar_mano"])
        self.atajo_siguiente.poner(c["atajos"]["pantalla_siguiente"])
        self.atajo_deshacer.poner(c["atajos"]["deshacer"])
        self.atajo_chuleta.poner(c["atajos"]["chuleta"])
        self.camara.setCurrentIndex(max(0, self.camara.findData(c["camara"]["indice"])))
        self.fps.setCurrentIndex(max(0, self.fps.findData(c["camara"]["fps"])))
        resolucion = f'{c["camara"]["ancho"]}x{c["camara"]["alto"]}'
        self.resolucion.setCurrentIndex(max(0, self.resolucion.findData(resolucion)))
        d = c["deteccion"]
        for clave, control in self.umbrales.items():
            control.poner(d[clave])
        seg = c["seguimiento"]
        self.corte.poner(seg["corte_minimo"])
        self.beta.poner(seg["beta"])
        self.retener.poner(seg["retener"])
        self.rechazar.setChecked(seg["rechazar_saltos"])
        self.sin_mano.poner(d["tiempo_sin_mano"])
        self.max_cambio.poner(d["tiempo_max_cambio"])
        self.extra.poner(d["extra_delicadas"])
        self.dos_manos.setChecked(d.get("max_manos", 2) >= 2)
        self.con_windows.setChecked(inicio_windows.esta_activado())
        self.minimizado.setChecked(c["interfaz"]["iniciar_minimizado"])
        self.inicio_ventana.setCurrentIndex(max(0, self.inicio_ventana.findData(
            c["interfaz"].get("inicio_ventana", "maximizada"))))
        self.idioma.setCurrentIndex(max(0, self.idioma.findData(c["interfaz"].get("idioma", "auto"))))
        self.avisar_actualizaciones.setChecked(c["actualizaciones"]["avisar"])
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

    def _poner_resolucion(self):
        ancho, alto = (int(n) for n in self.resolucion.currentData().split("x"))
        self.config["camara"]["ancho"], self.config["camara"]["alto"] = ancho, alto
        self.reiniciar_camara.emit()
        self.cambiado.emit()

    def _poner_umbral(self, clave, valor):
        self.config["deteccion"][clave] = valor
        self._reinicio_pendiente.start()   # el modelo se crea con estos umbrales
        self.cambiado.emit()

    def _poner_seguimiento(self, clave, valor):
        self.config["seguimiento"][clave] = valor   # se aplica al momento, sin reiniciar
        self.cambiado.emit()

    def _recomendados(self):
        """Umbrales y seguimiento como vienen de fábrica."""
        for clave in UMBRALES:
            self.config["deteccion"][clave] = POR_DEFECTO["deteccion"][clave]
        self.config["seguimiento"].clear()
        self.config["seguimiento"].update(copy.deepcopy(POR_DEFECTO["seguimiento"]))
        self.cargar()
        self.reiniciar_camara.emit()
        self.cambiado.emit()

    def mostrar_diagnostico(self, datos, resolucion=None):
        """Cifras del hilo de la cámara (una vez por segundo), o None con la cámara apagada."""
        if not datos:
            for etiqueta in self.diag.values():
                etiqueta.setText("—")
                self._poner_estilo(etiqueta, "nombre_fila")
            self.texto_diag.setText(tr("Activa el reconocimiento para ver las cifras."))
            self.texto_diag.show()
            return
        self.texto_diag.hide()
        self.diag["fps"].setText(f'{datos["fps"]:.0f}')
        self.diag["latencia"].setText(f'{datos["latencia_ms"]:.0f} ms')
        optimos = valores_optimos(datos)
        for clave in ("fps", "latencia", "confianza"):
            self._poner_estilo(self.diag[clave], "valor_optimo" if clave in optimos else "nombre_fila")
        confianza = datos["confianza"]
        self.diag["confianza"].setText(f"{confianza:.0%}" if confianza is not None else tr("Sin mano"))
        self.diag["perdidas"].setText(tr("{n} (y {r} fotogramas imposibles descartados)",
                                         n=datos["perdidas"], r=datos["rechazados"]))
        if resolucion:
            self.diag["resolucion"].setText(f"{resolucion[0]} × {resolucion[1]}")

    @staticmethod
    def _poner_estilo(etiqueta, nombre):
        if etiqueta.objectName() != nombre:
            etiqueta.setObjectName(nombre)
            etiqueta.style().unpolish(etiqueta)
            etiqueta.style().polish(etiqueta)

    def _recordar_expertos(self, abierto):
        self.config["interfaz"]["expertos_abiertos"] = abierto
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

    def _poner_inicio_ventana(self, _indice):
        self.config["interfaz"]["inicio_ventana"] = self.inicio_ventana.currentData()
        self.cambiado.emit()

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

    def _poner_avisar_actualizaciones(self, activado):
        self.config["actualizaciones"]["avisar"] = activado
        self.cambiado.emit()

    def _buscar_actualizaciones(self):
        """Solo al pulsar el botón. En otro hilo: la interfaz no se queda esperando."""
        if self.buscador_actualizaciones is not None and self.buscador_actualizaciones.isRunning():
            return
        self.boton_actualizar.setEnabled(False)
        self.boton_web.hide()
        self.texto_actualizar.setText(tr("Buscando…"))
        self.texto_actualizar.show()
        self.buscador_actualizaciones = BuscadorActualizaciones(__version__, self)
        self.buscador_actualizaciones.encontrada.connect(self._actualizacion_encontrada)
        self.buscador_actualizaciones.fallo.connect(
            lambda error: self.texto_actualizar.setText(tr("No se ha podido comprobar: {error}", error=error)))
        self.buscador_actualizaciones.finished.connect(lambda: self.boton_actualizar.setEnabled(True))
        self.buscador_actualizaciones.start()

    def _actualizacion_encontrada(self, version):
        if version is None:
            self.texto_actualizar.setText(tr("Tienes la última versión."))
            return
        self.texto_actualizar.setText(tr("Hay una versión nueva: {v} ({fecha}). Descárgala desde la web e "
                                         "instálala encima: tus gestos y ajustes se conservan.",
                                         v=version["version"], fecha=version.get("fecha") or "—"))
        self.boton_web.show()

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
