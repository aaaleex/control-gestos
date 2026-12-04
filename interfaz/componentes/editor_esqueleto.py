"""Editor del esqueleto de la mano (Apariencia → Esqueleto de la mano).

Vista previa en directo (tres poses sobre fondo claro y oscuro), presets listos y los
tuyos (guardar, duplicar, borrar, exportar e importar en un archivo) y todas las opciones:
estilo, modo de color, colores, grosor, articulaciones, yemas, opacidad y resplandor.

Escribe en config["interfaz"]["esqueleto_estilo"] = {"preset", "opciones", "propios"}:
- "preset": el último elegido;
- "opciones": las que están en uso (vacío = las del preset tal cual);
- "propios": tus presets.
Emite `cambiado` en cada cambio (la aplicación guarda y redibuja).
"""
from pathlib import Path

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QColorDialog, QComboBox, QFileDialog, QGridLayout, QHBoxLayout, QInputDialog,
                               QLabel, QSizePolicy, QVBoxLayout, QWidget)

from interfaz import esqueleto_estilos
from interfaz.componentes.controles import Boton, Deslizador, Interruptor, MuestraColor, Segmentado
from interfaz.idioma import tr
from interfaz.tema.estado import TEMA
from motor.poses_sinteticas import en_pixeles
from nucleo import esqueleto_temas as temas

MODOS_COLOR = [("unico", "Un color"), ("degradado", "Degradado"), ("dedo", "Por dedo"),
               ("profundidad", "Profundidad"), ("velocidad", "Velocidad")]
FORMAS = [("circulo", "Círculo"), ("anillo", "Anillo"), ("rombo", "Rombo")]
POSES_VISTA = ("abierta", "pellizco", "victoria")


class VistaEsqueleto(QWidget):
    """Tres poses con las opciones actuales: la mitad izquierda sobre claro y la derecha sobre
    oscuro (así se ve si el estilo se lee en cualquier fondo)."""

    def __init__(self, opciones):
        super().__init__()
        self.opciones = opciones   # función que devuelve las opciones a dibujar
        self.setMinimumHeight(180)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setAccessibleName(tr("Vista previa del esqueleto"))
        TEMA.registrar(self)

    def sizeHint(self):
        return QSize(420, 180)

    def aplicar_tema(self):
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        forma = QPainterPath()
        forma.addRoundedRect(r, 12, 12)
        p.setClipPath(forma)
        claro = QLinearGradient(r.topLeft(), r.bottomLeft())
        claro.setColorAt(0, QColor("#f3f5f8"))
        claro.setColorAt(1, QColor("#e4e8ee"))
        p.fillRect(r, claro)
        oscuro = QRectF(r.center().x(), r.top(), r.width() / 2, r.height())
        p.fillRect(oscuro, QColor("#1a1d23"))
        op = self.opciones()
        ancho = r.width() / len(POSES_VISTA)
        tamano = min(r.height() * 0.78, ancho * 0.95)
        for i, pose in enumerate(POSES_VISTA):
            pts = en_pixeles(pose, r.left() + ancho * (i + 0.5), r.center().y(), tamano)
            esqueleto_estilos.pintar(p, pts, op)
        p.setClipping(False)
        p.setPen(QPen(QColor(TEMA.c["borde_solido"]), 1))
        p.setBrush(Qt.NoBrush)
        p.drawPath(forma)


class EditorEsqueleto(QWidget):
    cambiado = Signal()

    def __init__(self, config_interfaz):
        super().__init__()
        self.config = config_interfaz.setdefault("esqueleto_estilo", {"preset": temas.PRESET_POR_DEFECTO,
                                                                      "opciones": {}, "propios": {}})
        self.config.setdefault("propios", {})
        self._cargando = False
        capa = QVBoxLayout(self)
        capa.setContentsMargins(0, 0, 0, 0)
        capa.setSpacing(8)

        self.vista = VistaEsqueleto(self.opciones)
        capa.addWidget(self.vista)

        # Presets: listos y tuyos
        fila_preset = QHBoxLayout()
        fila_preset.setSpacing(6)
        self.preset = QComboBox()
        self.preset.setAccessibleName(tr("Preset del esqueleto"))
        self.preset.activated.connect(self._elegir_preset)
        fila_preset.addWidget(QLabel(tr("Preset"), objectName="nombre_fila"))
        fila_preset.addWidget(self.preset, 1)
        self.boton_guardar = Boton(tr("Guardar"), "plus", "boton_plano")
        self.boton_guardar.setToolTip(tr("Guardar estas opciones como un preset tuyo"))
        self.boton_guardar.clicked.connect(self._guardar)
        self.boton_duplicar = Boton(tr("Duplicar"), "copy", "boton_plano")
        self.boton_duplicar.clicked.connect(self._duplicar)
        self.boton_borrar = Boton(tr("Borrar"), "trash-2", "boton_plano")
        self.boton_borrar.clicked.connect(self._borrar)
        for b in (self.boton_guardar, self.boton_duplicar, self.boton_borrar):
            fila_preset.addWidget(b)
        capa.addLayout(fila_preset)

        rejilla = QGridLayout()
        rejilla.setHorizontalSpacing(12)
        rejilla.setVerticalSpacing(8)
        rejilla.setColumnStretch(1, 1)
        fila = 0

        def poner_fila(titulo, control):
            nonlocal fila
            rejilla.addWidget(QLabel(titulo, objectName="nombre_fila"), fila, 0, Qt.AlignLeft | Qt.AlignVCenter)
            rejilla.addWidget(control, fila, 1)
            fila += 1

        self.estilo = QComboBox()
        self.estilo.setAccessibleName(tr("Estilo del esqueleto"))
        for clave, texto in esqueleto_estilos.ESTILOS:
            self.estilo.addItem(tr(texto), clave)
        self.estilo.activated.connect(lambda _i: self._poner("estilo", self.estilo.currentData()))
        poner_fila(tr("Estilo"), self.estilo)

        self.modo_color = QComboBox()
        self.modo_color.setAccessibleName(tr("Color del esqueleto"))
        for clave, texto in MODOS_COLOR:
            self.modo_color.addItem(tr(texto), clave)
        self.modo_color.activated.connect(lambda _i: self._poner("color_modo", self.modo_color.currentData()))
        poner_fila(tr("Color"), self.modo_color)

        colores = QWidget()
        capa_colores = QHBoxLayout(colores)
        capa_colores.setContentsMargins(0, 0, 0, 0)
        self.color1 = MuestraColor("#888888", tr("Color principal del esqueleto"))
        self.color1.setCheckable(False)
        self.color1.clicked.connect(lambda: self._elegir_color("color"))
        self.color2 = MuestraColor("#ffffff", tr("Segundo color del esqueleto"))
        self.color2.setCheckable(False)
        self.color2.clicked.connect(lambda: self._elegir_color("color2"))
        self.boton_color_mano = Boton(tr("Color de la mano"), "rotate-ccw", "boton_plano")
        self.boton_color_mano.setToolTip(tr("Usar el color principal de la aplicación (o el de cada mano)"))
        self.boton_color_mano.clicked.connect(lambda: self._poner("color", ""))
        capa_colores.addWidget(self.color1)
        capa_colores.addWidget(self.color2)
        capa_colores.addWidget(self.boton_color_mano)
        capa_colores.addStretch(1)
        poner_fila(tr("Colores"), colores)

        self.grosor = Deslizador(0.4, 3.0, 0.1, "{:.0%}", nombre_accesible=tr("Grosor del esqueleto"))
        self.grosor.cambiado.connect(lambda v: self._poner("grosor", v))
        poner_fila(tr("Grosor"), self.grosor)
        self.articulacion = Deslizador(0.0, 2.5, 0.1, "{:.0%}", nombre_accesible=tr("Tamaño de las articulaciones"))
        self.articulacion.cambiado.connect(lambda v: self._poner("articulacion", v))
        poner_fila(tr("Articulaciones"), self.articulacion)
        self.forma = Segmentado([tr(t) for _, t in FORMAS], nombre_accesible=tr("Forma de las articulaciones"))
        self.forma.cambiado.connect(lambda i: self._poner("forma", FORMAS[i][0]))
        poner_fila(tr("Forma"), self.forma)
        self.opacidad = Deslizador(0.1, 1.0, 0.05, "{:.0%}", nombre_accesible=tr("Opacidad del esqueleto"))
        self.opacidad.cambiado.connect(lambda v: self._poner("opacidad", v))
        poner_fila(tr("Opacidad"), self.opacidad)
        self.brillo = Deslizador(0.0, 1.0, 0.05, "{:.0%}", nombre_accesible=tr("Resplandor del esqueleto"))
        self.brillo.cambiado.connect(lambda v: self._poner("brillo", v))
        poner_fila(tr("Resplandor"), self.brillo)
        self.yemas = Interruptor(nombre_accesible=tr("Yemas destacadas"))
        self.yemas.toggled.connect(lambda si: self._poner("yemas", si))
        poner_fila(tr("Yemas destacadas"), self.yemas)
        capa.addLayout(rejilla)

        acciones = QHBoxLayout()
        acciones.setSpacing(6)
        self.boton_exportar = Boton(tr("Exportar…"), "upload", "boton_plano")
        self.boton_exportar.clicked.connect(self._exportar)
        self.boton_importar = Boton(tr("Importar…"), "download", "boton_plano")
        self.boton_importar.clicked.connect(self._importar)
        self.boton_restablecer = Boton(tr("Restablecer"), "rotate-ccw", "boton_plano")
        self.boton_restablecer.setToolTip(tr("Volver al preset «Huesos»"))
        self.boton_restablecer.clicked.connect(self._restablecer)
        for b in (self.boton_exportar, self.boton_importar):
            acciones.addWidget(b)
        acciones.addStretch(1)
        acciones.addWidget(self.boton_restablecer)
        capa.addLayout(acciones)
        self.aviso = QLabel(objectName="secundario", wordWrap=True)
        self.aviso.hide()
        capa.addWidget(self.aviso)
        self.cargar()

    # ---------- Datos ----------

    def opciones(self):
        return temas.opciones_de_config(self.config)

    def _propios(self):
        return self.config["propios"]

    def _aplicar(self):
        esqueleto_estilos.poner_actuales(self.opciones())
        self.cargar()
        self.cambiado.emit()

    def _poner(self, clave, valor):
        if self._cargando:
            return
        op = self.opciones()
        op[clave] = valor
        self.config["opciones"] = temas.normalizar(op)
        self._aplicar()

    def _elegir_preset(self, _indice):
        nombre = self.preset.currentData()
        if not nombre:
            return
        self.config["preset"] = nombre
        self.config["opciones"] = {}
        self._aplicar()

    def _elegir_color(self, clave):
        actual = self.opciones()[clave] or TEMA.acento
        color = QColorDialog.getColor(QColor(actual), self, tr("Color del esqueleto"))
        if color.isValid():
            self._poner(clave, color.name())

    def _guardar(self):
        actual = self.config.get("preset", "")
        propuesto = actual if actual in self._propios() else tr("Mi esqueleto")
        nombre, ok = QInputDialog.getText(self, tr("Guardar el esqueleto"), tr("Nombre:"), text=propuesto)
        if ok and nombre.strip():
            self.config["preset"] = temas.guardar_propio(self.config, nombre.strip(), self.opciones())
            self.config["opciones"] = {}
            self._avisar(tr("Guardado como «{nombre}».", nombre=self.config["preset"]))
            self._aplicar()

    def _duplicar(self):
        op = self.opciones()
        nombre = temas.duplicar(self.config, self.config.get("preset", temas.PRESET_POR_DEFECTO))
        self.config["propios"][nombre] = op   # la copia con los cambios que haya sin guardar
        self.config["preset"] = nombre
        self.config["opciones"] = {}
        self._aplicar()

    def _borrar(self):
        nombre = self.config.get("preset")
        if nombre in self._propios():
            del self._propios()[nombre]
            self.config["preset"] = temas.PRESET_POR_DEFECTO
            self.config["opciones"] = {}
            self._aplicar()

    def _exportar(self):
        nombre = self.config.get("preset", "esqueleto")
        ruta, _ = QFileDialog.getSaveFileName(self, tr("Exportar el esqueleto"), f"{nombre}.esqueleto.json",
                                              tr("Esqueleto (*.json)"))
        if ruta:
            try:
                Path(ruta).write_text(temas.exportar(nombre, self.opciones()), encoding="utf-8")
                self._avisar(tr("Exportado a {ruta}", ruta=ruta))
            except OSError as error:
                self._avisar(tr("No se ha podido guardar: {error}", error=error))

    def _importar(self):
        ruta, _ = QFileDialog.getOpenFileName(self, tr("Importar un esqueleto"), "", tr("Esqueleto (*.json)"))
        if not ruta:
            return
        try:
            nombre, op = temas.importar(Path(ruta).read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            self._avisar(tr("No se ha podido importar: {error}", error=error))
            return
        self.config["preset"] = temas.guardar_propio(self.config, temas.nombre_libre(
            nombre, set(self._propios()) | set(temas.PRESETS)), op)
        self.config["opciones"] = {}
        self._avisar(tr("Importado como «{nombre}».", nombre=self.config["preset"]))
        self._aplicar()

    def _restablecer(self):
        self.config["preset"] = temas.PRESET_POR_DEFECTO
        self.config["opciones"] = {}
        self._aplicar()

    def _avisar(self, texto):
        self.aviso.setText(texto)
        self.aviso.show()

    # ---------- Controles ----------

    def cargar(self):
        """Pone los controles con las opciones actuales (sin emitir cambios)."""
        self._cargando = True
        op = self.opciones()
        self.preset.clear()
        for nombre in temas.PRESETS:
            self.preset.addItem(tr(nombre), nombre)
        if self._propios():
            self.preset.insertSeparator(self.preset.count())
            for nombre in self._propios():
                self.preset.addItem(nombre, nombre)
        actual = self.config.get("preset", temas.PRESET_POR_DEFECTO)
        indice = self.preset.findData(actual)
        self.preset.setCurrentIndex(max(0, indice))
        if self.config.get("opciones"):
            self.preset.setItemText(self.preset.currentIndex(),
                                    tr("{nombre} (modificado)", nombre=tr(actual) if actual in temas.PRESETS
                                       else actual))
        self.boton_borrar.setEnabled(actual in self._propios())
        self.estilo.setCurrentIndex(max(0, self.estilo.findData(op["estilo"])))
        self.modo_color.setCurrentIndex(max(0, self.modo_color.findData(op["color_modo"])))
        self.color1.color = op["color"] or TEMA.acento
        self.color2.color = op["color2"]
        dos_colores = op["color_modo"] in ("degradado", "profundidad", "velocidad")
        self.color2.setVisible(dos_colores)
        self.boton_color_mano.setEnabled(bool(op["color"]))
        for control in (self.color1, self.color2):
            control.update()
        for control, clave in ((self.grosor, "grosor"), (self.articulacion, "articulacion"),
                               (self.opacidad, "opacidad"), (self.brillo, "brillo")):
            control.blockSignals(True)
            control.poner(op[clave])
            control.blockSignals(False)
        self.forma.poner([f for f, _ in FORMAS].index(op["forma"]), animar=False)
        self.yemas.blockSignals(True)
        self.yemas.setChecked(op["yemas"])
        self.yemas.blockSignals(False)
        self._cargando = False
        self.vista.update()
