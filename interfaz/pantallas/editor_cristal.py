"""Editor «Liquid Glass» (Ajustes): el tema de la mano de cristal, el puntero y el color de la
interfaz, con vista previa en directo.

Todo lo que se toca aquí va a config["cristal"] (nucleo/tema_cristal.py) y se aplica al
momento: `tema_cristal.sincronizar` lleva los colores a la mano, el puntero y la interfaz.

La vista previa usa el mismo shader que el modo pantalla, sobre un fondo de muestra (no
captura nada). Solo se anima mientras se ve y si las animaciones están activadas; sin GPU
(o en las pruebas) se muestra un aviso en su lugar.
"""
import math
import time
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QFont, QImage, QLinearGradient, QPainter, QPainterPath, QRadialGradient
from PySide6.QtWidgets import (QColorDialog, QComboBox, QFileDialog, QGridLayout, QHBoxLayout, QInputDialog,
                               QLabel, QVBoxLayout, QWidget)

from interfaz import cristal_gpu
from interfaz.componentes.controles import Boton, Deslizador, Interruptor, MuestraColor, Segmentado
from interfaz.componentes.formulario import seccion
from interfaz.idioma import tr
from interfaz.tema.estado import TEMA
from nucleo import tema_cristal as tc

CALIDADES = [("auto", "Automática"), ("bajo", "Baja"), ("medio", "Media"), ("alto", "Alta")]
ORIGENES = [("paleta", "Paleta"), ("libre", "Libre"), ("adaptativo", "Adaptativo")]
# (clave, texto, formato)
DESLIZADORES = [
    ("intensidad", "Intensidad del tinte", "{:.0%}"),
    ("saturacion", "Saturación", "{:.0%}"),
    ("brillo", "Brillo", "{:.0%}"),
    ("contraste", "Contraste", "{:.0%}"),
    ("desenfoque", "Desenfoque", "{:.0%}"),
    ("refraccion", "Refracción", "{:.0%}"),
    ("dispersion", "Dispersión cromática", "{:.0%}"),
    ("borde", "Grosor del borde", "{:.0%}"),
    ("especular", "Brillo especular", "{:.0%}"),
    ("escarcha", "Escarcha", "{:.0%}"),
    ("sombra", "Sombra", "{:.0%}"),
    ("luz_interior", "Luz interior", "{:.0%}"),
    ("retardo", "Retardo al moverse", "{:.2f} s"),
    ("estiramiento", "Estiramiento", "{:.0%}"),
]
POSE = None   # pose de la vista previa (la de vista_mano, cargada al usarla)


def fondo_muestra(ancho, alto):
    """Fondo de la vista previa: un escritorio de muestra tranquilo (degradado, dos manchas de
    color, una ventana con texto y una rejilla de puntos) con las esquinas redondeadas. Tiene
    bordes y detalles finos para que se note la refracción sin distraer."""
    from interfaz.tema import tokens
    imagen = QImage(ancho, alto, QImage.Format_ARGB32_Premultiplied)
    imagen.fill(Qt.transparent)
    p = QPainter(imagen)
    p.setRenderHint(QPainter.Antialiasing)
    radio = tokens.RADIO["control"]
    forma = QPainterPath()
    forma.addRoundedRect(QRectF(0, 0, ancho, alto), radio, radio)
    p.setClipPath(forma)
    claro = TEMA.claro
    degradado = QLinearGradient(0, 0, ancho, alto)
    degradado.setColorAt(0, QColor("#dbe7fb") if claro else QColor("#18202d"))
    degradado.setColorAt(1, QColor("#efe4f6") if claro else QColor("#241c30"))
    p.fillRect(imagen.rect(), degradado)
    # Dos manchas de color suaves (como un fondo de pantalla)
    for cx, cy, r, color in ((0.18, 0.85, 0.55, "#7fb4ff"), (0.85, 0.2, 0.5, "#f0a3d6")):
        mancha = QRadialGradient(QPointF(ancho * cx, alto * cy), alto * r * 1.4)
        c = QColor(color)
        c.setAlpha(150 if claro else 90)
        mancha.setColorAt(0, c)
        c.setAlpha(0)
        mancha.setColorAt(1, c)
        p.fillRect(imagen.rect(), mancha)
    # Rejilla de puntos: la refracción la dobla en los bordes del cristal
    punto = QColor(0, 0, 0, 34) if claro else QColor(255, 255, 255, 30)
    p.setPen(Qt.NoPen)
    p.setBrush(punto)
    for y in range(12, alto, 18):
        for x in range(12, ancho, 18):
            p.drawEllipse(QPointF(x, y), 1.3, 1.3)
    # Una ventana de muestra a la izquierda, con título y líneas de texto
    ventana = QRectF(ancho * 0.06, alto * 0.16, ancho * 0.34, alto * 0.68)
    p.setBrush(QColor(255, 255, 255, 215) if claro else QColor(40, 46, 60, 225))
    p.setPen(QColor(0, 0, 0, 22) if claro else QColor(255, 255, 255, 26))
    p.drawRoundedRect(ventana, 10, 10)
    p.setPen(QColor("#1c1c1e") if claro else QColor("#f2f2f7"))
    p.setFont(QFont("Segoe UI Variable Display", 13, QFont.DemiBold))
    p.drawText(ventana.adjusted(14, 10, -10, 0), Qt.AlignLeft | Qt.AlignTop, "Aa  Liquid Glass")
    p.setPen(Qt.NoPen)
    for i, (largo, color) in enumerate(((0.8, "#0a84ff"), (0.62, None), (0.72, None), (0.5, None))):
        c = QColor(color) if color else (QColor(0, 0, 0, 60) if claro else QColor(255, 255, 255, 70))
        p.setBrush(c)
        p.drawRoundedRect(QRectF(ventana.left() + 14, ventana.top() + 44 + i * 18,
                                 (ventana.width() - 28) * largo, 7), 3.5, 3.5)
    p.end()
    return imagen


class VistaPrevia(QWidget):
    """Mano de cristal en directo sobre un fondo de muestra (QQuickWidget con el shader)."""

    def __init__(self, cristal, padre=None):
        super().__init__(padre)
        self.cristal = cristal
        self.setMinimumHeight(220)
        self.setAccessibleName(tr("Vista previa de la mano de cristal"))
        capa = QVBoxLayout(self)
        capa.setContentsMargins(0, 0, 0, 0)
        self.quick = None
        self.efecto = None
        self.proveedor = None
        self._inicio = time.monotonic()
        self._reloj = QTimer(self)
        self._reloj.setInterval(33)
        self._reloj.timeout.connect(self.actualizar)
        if cristal_gpu.disponible():
            self._crear(capa)
        if self.efecto is None:
            aviso = QLabel(tr("La vista previa necesita la tarjeta gráfica. Los cambios se ven igualmente en el "
                              "modo pantalla."), objectName="secundario", wordWrap=True, alignment=Qt.AlignCenter)
            capa.addWidget(aviso)

    def _crear(self, capa):
        try:
            from PySide6.QtQuick import QQuickImageProvider
            from PySide6.QtQuickWidgets import QQuickWidget
        except Exception:
            return

        class Proveedor(QQuickImageProvider):
            def __init__(self):
                super().__init__(QQuickImageProvider.Image)
                self.imagen = QImage()

            def requestImage(self, ident, tamano, pedido):
                return self.imagen

        self.proveedor = Proveedor()
        self.quick = QQuickWidget()
        self.quick.setResizeMode(QQuickWidget.SizeRootObjectToView)
        self.quick.setClearColor(Qt.transparent)
        self.quick.engine().addImageProvider("muestra", self.proveedor)
        self._poner_fondo(QSize(560, 240))
        self.quick.setSource(QUrl.fromLocalFile(str(Path(cristal_gpu.QML).with_name("vista_cristal.qml"))))
        if self.quick.status() != QQuickWidget.Ready:
            self.quick.deleteLater()
            self.quick = None
            return
        self.efecto = self.quick.rootObject().findChild(object, "mano")
        capa.addWidget(self.quick)

    def _poner_fondo(self, tamano):
        self.proveedor.imagen = fondo_muestra(max(64, tamano.width()), max(64, tamano.height()))

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        if self.efecto is not None:
            self._poner_fondo(evento.size())
            self._recargar_fondo()
            self.actualizar()

    def _recargar_fondo(self):
        """Vuelve a pedir el fondo (al cambiar el tamaño o el modo claro/oscuro)."""
        marca = f"image://muestra/fondo?{time.monotonic()}"
        self.efecto.setProperty("fuente", marca)
        for hijo in self.quick.rootObject().childItems():
            if hijo is not self.efecto:
                hijo.setProperty("source", marca)

    def aplicar_tema(self):
        if self.efecto is not None:
            self._poner_fondo(self.size())
            self._recargar_fondo()
            self.actualizar()

    def showEvent(self, evento):
        super().showEvent(evento)
        if self.efecto is not None and TEMA.animaciones:
            self._reloj.start()
        self.actualizar()

    def hideEvent(self, evento):
        super().hideEvent(evento)
        self._reloj.stop()   # oculta: no gasta

    def actualizar(self):
        """Coloca la mano (balanceándose un poco) y le da los valores del tema."""
        global POSE
        if self.efecto is None:
            return
        if POSE is None:
            from interfaz.componentes.vista_mano import POSE as pose
            POSE = pose
        ancho, alto = max(1, self.width()), max(1, self.height())
        t = time.monotonic() - self._inicio if TEMA.animaciones else 0.0
        escala = alto * 3.7
        cx = ancho * 0.5 + 0.05 * ancho * math.sin(t * 0.7)
        cy = alto * 1.02 + 4 * math.sin(t * 1.1)
        puntos = [(cx + x * escala, cy + y * escala) for x, y in POSE]
        material = self.cristal["material"]
        calidad = "alto" if material["calidad"] in ("auto", "alto") else "medio"
        if TEMA.reducida or material["calidad"] == "bajo":
            calidad = "medio"
        from interfaz.tema.fondo_pantalla import color_fondo
        fondo = color_fondo() if material["origen"] == "adaptativo" else None
        tinte = tc.colores(material, TEMA.modo, t, fondo)["mano"]
        luz = 0.85 if TEMA.claro else 0.2
        material_vista = dict(material, captura=True)
        cristal_gpu.poner_valores(self.efecto, material_vista, calidad, tinte, luz, 1.0, puntos, t)


class EditorCristal(QWidget):
    """Sección «Liquid Glass» de Ajustes."""
    cambiado = Signal()        # guardar
    aplicar = Signal()         # el color de la interfaz o la transparencia han cambiado
    mano_cambiada = Signal()   # el modo pantalla debe releer las opciones

    def __init__(self, config, padre=None):
        super().__init__(padre)
        self.config = config
        self.cristal = config["cristal"]
        TEMA.registrar(self)
        marco, f = seccion(tr("Liquid Glass"),
                           tr("El material de la mano de cristal, el puntero y el color de la interfaz. Los "
                              "cambios se ven al momento."))
        exterior = QVBoxLayout(self)
        exterior.setContentsMargins(0, 0, 0, 0)
        exterior.addWidget(marco)

        self.vista = VistaPrevia(self.cristal)
        f.addRow(self.vista)

        # --- Temas ---
        fila_temas = QHBoxLayout()
        self.presets = QComboBox()
        self.presets.setAccessibleName(tr("Tema"))
        self.presets.activated.connect(self._elegir_preset)
        fila_temas.addWidget(self.presets, 1)
        for texto, icono, accion in ((tr("Guardar como…"), "download", self._guardar_como),
                                     (tr("Duplicar"), "copy", self._duplicar),
                                     (tr("Exportar…"), "external-link", self._exportar),
                                     (tr("Importar…"), "file-text", self._importar)):
            boton = Boton("", icono, "boton_plano")   # solo icono: el nombre va en el tooltip
            boton.setToolTip(texto)
            boton.setAccessibleName(texto.rstrip("…"))
            boton.clicked.connect(accion)
            fila_temas.addWidget(boton)
        f.addRow(QLabel(tr("Tema"), objectName="nombre_fila"))
        f.addRow(fila_temas)

        # --- Calidad y privacidad ---
        self.calidad = Segmentado([tr(t) for _, t in CALIDADES], nombre_accesible=tr("Calidad"))
        self.calidad.cambiado.connect(lambda i: self._poner("calidad", CALIDADES[i][0]))
        f.addRow(QLabel(tr("Calidad"), objectName="nombre_fila"))
        f.addRow(self.calidad)
        f.addRow(QLabel(tr("Baja: translúcido, sin refracción. Media y alta: refracción por la tarjeta gráfica. "
                           "Automática baja la calidad si el movimiento deja de ser fluido."),
                        objectName="secundario", wordWrap=True))
        self.captura = Interruptor(nombre_accesible=tr("Refracción con el escritorio"))
        self.captura.toggled.connect(lambda si: self._poner("captura", si))
        fila_captura = QHBoxLayout()
        fila_captura.addWidget(QLabel(tr("Refracción con el escritorio"), objectName="nombre_fila", wordWrap=True), 1)
        fila_captura.addWidget(self.captura)
        f.addRow(fila_captura)
        f.addRow(QLabel(tr("Para doblar lo que hay detrás, se captura solo el recuadro de detrás de la mano. "
                           "La imagen se queda en memoria: nunca se guarda ni se envía. Mientras está activa, "
                           "la píldora del modo pantalla lo indica. Desactivada, el cristal no mira el "
                           "escritorio."), objectName="secundario", wordWrap=True))

        # --- Color ---
        self.origen = Segmentado([tr(t) for _, t in ORIGENES], nombre_accesible=tr("De dónde sale el color"))
        self.origen.cambiado.connect(self._poner_origen)
        f.addRow(QLabel(tr("Color del cristal"), objectName="nombre_fila"))
        f.addRow(self.origen)
        fila_paleta = QHBoxLayout()
        fila_paleta.setSpacing(6)
        self.muestras = []
        for color in tc.PALETA:
            muestra = MuestraColor(color, color)
            muestra.clicked.connect(lambda _=False, c=color: self._poner_tinte(c))
            self.muestras.append(muestra)
            fila_paleta.addWidget(muestra)
        self.libre = Boton("", "palette", "boton_plano")
        self.libre.setToolTip(tr("Elegir cualquier color…"))
        self.libre.setAccessibleName(tr("Elegir cualquier color"))
        self.libre.clicked.connect(self._elegir_tinte)
        fila_paleta.addWidget(self.libre)
        fila_paleta.addStretch(1)
        f.addRow(fila_paleta)
        f.addRow(QLabel(tr("Adaptativo toma el color de tu fondo de pantalla."), objectName="secundario",
                        wordWrap=True))

        rejilla = QGridLayout()
        rejilla.setHorizontalSpacing(12)
        self.colores = {}
        for fila, (clave, texto, por_defecto) in enumerate((
                ("color_mano", tr("Mano"), tr("Como el tinte")),
                ("color_puntero", tr("Puntero"), tr("Como la mano")),
                ("color_interfaz", tr("Interfaz"), tr("Como la paleta")))):
            muestra = MuestraColor("#888888", texto)
            muestra.setCheckable(False)
            muestra.clicked.connect(lambda _=False, c=clave, t=texto: self._elegir_color(c, t))
            quitar = Boton(por_defecto, "rotate-ccw", "boton_plano")
            quitar.clicked.connect(lambda _=False, c=clave: self._poner_color(c, ""))
            rejilla.addWidget(QLabel(texto), fila, 0)
            rejilla.addWidget(muestra, fila, 1)
            rejilla.addWidget(quitar, fila, 2, Qt.AlignLeft)
            self.colores[clave] = (muestra, quitar)
        rejilla.setColumnStretch(3, 1)
        f.addRow(QLabel(tr("Colores de cada parte"), objectName="nombre_fila"))
        f.addRow(rejilla)

        self.animar = Interruptor(nombre_accesible=tr("Degradado lento del color"))
        self.animar.toggled.connect(lambda si: self._poner("animar_color", si))
        self.auto_modo = Interruptor(nombre_accesible=tr("Adaptar al modo claro u oscuro"))
        self.auto_modo.toggled.connect(lambda si: self._poner("auto_modo", si))
        self.reducida = Interruptor(nombre_accesible=tr("Transparencia reducida"))
        self.reducida.toggled.connect(self._poner_reducida)
        for texto, interruptor in ((tr("Degradado lento del color"), self.animar),
                                   (tr("Adaptar al modo claro u oscuro"), self.auto_modo),
                                   (tr("Transparencia reducida (superficies opacas)"), self.reducida)):
            fila_i = QHBoxLayout()
            fila_i.addWidget(QLabel(texto, objectName="nombre_fila", wordWrap=True), 1)
            fila_i.addWidget(interruptor)
            f.addRow(fila_i)

        # --- Material ---
        self.deslizadores = {}
        for clave, texto, formato in DESLIZADORES:
            _defecto, minimo, maximo = tc.NUMEROS[clave]
            paso = 0.01 if maximo <= 1.0 else 0.05
            control = Deslizador(minimo, maximo, paso, formato, nombre_accesible=tr(texto))
            control.cambiado.connect(lambda v, c=clave: self._poner(c, v))
            self.deslizadores[clave] = control
            f.addRow(tr(texto), control)

        restablecer = Boton(tr("Restablecer el tema"), "rotate-ccw", "boton_plano")
        restablecer.clicked.connect(self._restablecer)
        f.addRow(restablecer)
        self.cargar()

    @property
    def material(self):
        return self.cristal["material"]

    # ---------- Leer ----------

    def cargar(self):
        """Pone los controles como dice la configuración (también si se cambia desde Apariencia)."""
        m = self.material
        self.presets.blockSignals(True)
        self.presets.clear()
        for nombre in list(tc.PRESETS) + sorted(self.cristal["propios"]):
            self.presets.addItem(nombre)
        actual = self.cristal.get("preset") or ""
        i = self.presets.findText(actual)
        if i < 0:
            self.presets.insertItem(0, tr("Personalizado"))
            i = 0
        self.presets.setCurrentIndex(i)
        self.presets.blockSignals(False)
        self.calidad.poner([c for c, _ in CALIDADES].index(m["calidad"]), animar=False)
        self.origen.poner([o for o, _ in ORIGENES].index(m["origen"]), animar=False)
        for clave, control in self.deslizadores.items():
            control.poner(m[clave])
        for interruptor, valor in ((self.captura, m["captura"]), (self.animar, m["animar_color"]),
                                   (self.auto_modo, m["auto_modo"]),
                                   (self.reducida, bool(self.config["interfaz"].get("transparencia_reducida")))):
            interruptor.blockSignals(True)
            interruptor.setChecked(bool(valor))
            interruptor.blockSignals(False)
        for muestra in self.muestras:
            muestra.setChecked(muestra.color == m["tinte"])
        colores = tc.colores(m, TEMA.modo)
        for clave, (muestra, quitar) in self.colores.items():
            parte = clave.split("_")[1]
            muestra.color = colores[parte] or TEMA.acento
            muestra.update()
            quitar.setEnabled(bool(m[clave]))
        self.vista.actualizar()

    def aplicar_tema(self):
        self.vista.aplicar_tema()
        self.cargar()

    # ---------- Cambiar ----------

    def _aplicado(self, interfaz_cambiada=False):
        """Lleva los colores a la mano, el puntero y la interfaz, y avisa para guardar."""
        if tc.sincronizar(self.config) or interfaz_cambiada:
            self.aplicar.emit()
        self.mano_cambiada.emit()
        self.cambiado.emit()
        self.cargar()

    def _poner(self, clave, valor):
        self.material[clave] = valor
        self.cristal["material"] = tc.normalizar(self.material)
        self.cristal["preset"] = ""   # ya no es exactamente el preset
        self._aplicado()

    def _poner_origen(self, indice):
        origen = ORIGENES[indice][0]
        if origen == "adaptativo":
            from interfaz.tema.fondo_pantalla import olvidar
            olvidar()   # que vuelva a mirar el fondo de pantalla actual
        self._poner("origen", origen)

    def _poner_tinte(self, color):
        self.material["origen"] = "paleta" if color in tc.PALETA else "libre"
        self._poner("tinte", color)

    def _elegir_tinte(self):
        color = QColorDialog.getColor(QColor(self.material["tinte"]), self, tr("Color del cristal"))
        if color.isValid():
            self.material["origen"] = "libre"
            self._poner("tinte", color.name())

    def _elegir_color(self, clave, texto):
        actual = self.material[clave] or self.colores[clave][0].color
        color = QColorDialog.getColor(QColor(actual), self, texto)
        if color.isValid():
            self._poner_color(clave, color.name())

    def _poner_color(self, clave, color):
        self.material[clave] = color
        self._aplicado(clave == "color_interfaz")

    def _poner_reducida(self, activada):
        self.config["interfaz"]["transparencia_reducida"] = activada
        self._aplicado(True)

    def _elegir_preset(self, indice):
        nombre = self.presets.itemText(indice)
        if nombre not in tc.PRESETS and nombre not in self.cristal["propios"]:
            return
        # Un preset cambia el material; los colores de cada parte y la calidad elegidos se quedan
        conservar = {k: self.material[k] for k in ("color_mano", "color_puntero", "color_interfaz", "calidad",
                                                     "captura")}
        self.cristal["material"] = dict(tc.con_preset(nombre, self.cristal["propios"]), **conservar)
        self.cristal["preset"] = nombre
        self._aplicado()

    def _restablecer(self):
        self.cristal["material"] = tc.con_preset(tc.PRESET_POR_DEFECTO)
        self.cristal["preset"] = tc.PRESET_POR_DEFECTO
        self._aplicado(True)

    # ---------- Mis temas ----------

    def _guardar_como(self):
        nombre, ok = QInputDialog.getText(self, tr("Guardar tema"), tr("Nombre del tema:"),
                                          text=self.cristal.get("preset") or tr("Mi tema"))
        if ok:
            nombre = nombre.strip() or tr("Mi tema")
            if nombre in tc.PRESETS:
                nombre = tc.nombre_libre(nombre, set(tc.PRESETS) | set(self.cristal["propios"]))
            tc.guardar_propio(self.cristal, nombre, self.material)
            self.cambiado.emit()
            self.cargar()

    def _duplicar(self):
        nombre = self.cristal.get("preset") or tc.PRESET_POR_DEFECTO
        if nombre not in tc.PRESETS and nombre not in self.cristal["propios"]:
            nombre = tc.guardar_propio(self.cristal, tr("Mi tema"), self.material)
        nuevo = tc.duplicar(self.cristal, nombre)
        self.cristal["preset"] = nuevo
        self.cambiado.emit()
        self.cargar()

    def _exportar(self):
        nombre = self.cristal.get("preset") or tr("Mi tema")
        ruta, _ = QFileDialog.getSaveFileName(self, tr("Exportar tema"), f"{nombre}.json", tr("Tema (*.json)"))
        if ruta:
            Path(ruta).write_text(tc.exportar(nombre, self.material), encoding="utf-8")

    def _importar(self):
        ruta, _ = QFileDialog.getOpenFileName(self, tr("Importar tema"), "", tr("Tema (*.json)"))
        if not ruta:
            return
        try:
            nombre, material = tc.importar(Path(ruta).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            texto = tr("Ese archivo no es un tema de control-gestos.")
            ventana = self.window()
            if hasattr(ventana, "notificacion"):
                ventana.notificacion.mostrar(texto, [], "tema_importado")
            else:
                from PySide6.QtWidgets import QMessageBox
                QMessageBox.warning(self, tr("Importar tema"), texto)
            return
        nombre = tc.nombre_libre(nombre, set(tc.PRESETS) | set(self.cristal["propios"]))
        tc.guardar_propio(self.cristal, nombre, material)
        self.cristal["material"] = tc.normalizar(material)
        self._aplicado(True)
