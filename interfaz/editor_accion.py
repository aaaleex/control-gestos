"""Editor de la acción de un gesto (se usa en la página Gestos y en el asistente).

- Desplegable con todas las acciones, agrupadas por categorías.
- Según la acción, pide su valor de la forma más cómoda:
    teclas   -> se pulsan (o se escriben a mano)
    programa -> lista de juegos y programas instalados, o «Examinar…»
    carpeta  -> «Examinar…»
    web, texto, comando -> campo de texto
    numero   -> casilla numérica
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QStandardItem
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
                               QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QPushButton, QSpinBox, QVBoxLayout, QWidget)

import acciones
import programas
from interfaz import cristal

# Teclas de Qt -> nombre que entiende acciones.interpretar_teclas()
TECLAS_QT = {
    Qt.Key_Escape: "<esc>", Qt.Key_Tab: "<tab>", Qt.Key_Backtab: "<tab>", Qt.Key_Backspace: "<backspace>",
    Qt.Key_Return: "<enter>", Qt.Key_Enter: "<enter>", Qt.Key_Space: "<space>", Qt.Key_Delete: "<delete>",
    Qt.Key_Insert: "<insert>", Qt.Key_Home: "<home>", Qt.Key_End: "<end>", Qt.Key_PageUp: "<page_up>",
    Qt.Key_PageDown: "<page_down>", Qt.Key_Left: "<left>", Qt.Key_Right: "<right>", Qt.Key_Up: "<up>",
    Qt.Key_Down: "<down>", Qt.Key_Print: "<print_screen>", Qt.Key_Plus: "<mas>",
    Qt.Key_VolumeUp: "<media_volume_up>", Qt.Key_VolumeDown: "<media_volume_down>",
    Qt.Key_VolumeMute: "<media_volume_mute>", Qt.Key_MediaPlay: "<media_play_pause>",
    Qt.Key_MediaTogglePlayPause: "<media_play_pause>", Qt.Key_MediaNext: "<media_next>",
    Qt.Key_MediaPrevious: "<media_previous>", Qt.Key_MediaStop: "<media_stop>",
}
MODIFICADORES_QT = [(Qt.ControlModifier, "<ctrl>"), (Qt.AltModifier, "<alt>"),
                    (Qt.ShiftModifier, "<shift>"), (Qt.MetaModifier, "<cmd>")]


class CapturaTeclas(QPushButton):
    """Botón que graba la combinación que pulses (con o sin modificadores). Esc cancela si
    no hay nada pulsado; para usar Esc como tecla, pulsa Mayús+Esc o escríbelo a mano."""
    capturado = Signal(str)
    capturando = Signal(bool)

    def __init__(self):
        super().__init__("⌨  Pulsar teclas…")
        self.setCursor(Qt.PointingHandCursor)
        self.esperando = False
        self.clicked.connect(self._empezar)

    def _empezar(self):
        self.esperando = True
        self.setText("Pulsa la combinación ahora…")
        self.capturando.emit(True)
        self.grabKeyboard()

    def _terminar(self):
        self.esperando = False
        self.releaseKeyboard()
        self.setText("⌨  Pulsar teclas…")
        self.capturando.emit(False)

    def focusOutEvent(self, evento):
        if self.esperando:
            self._terminar()
        super().focusOutEvent(evento)

    def keyPressEvent(self, evento):
        if not self.esperando:
            return super().keyPressEvent(evento)
        tecla = evento.key()
        if tecla in (Qt.Key_Control, Qt.Key_Alt, Qt.Key_Shift, Qt.Key_Meta, Qt.Key_AltGr):
            return  # esperar a la tecla final
        partes = [texto for mod, texto in MODIFICADORES_QT if evento.modifiers() & mod]
        if tecla == Qt.Key_Escape and not partes:
            self._terminar()
            return
        if Qt.Key_A <= tecla <= Qt.Key_Z or Qt.Key_0 <= tecla <= Qt.Key_9:
            final = chr(tecla).lower()
        elif Qt.Key_F1 <= tecla <= Qt.Key_F24:
            final = f"<f{tecla - Qt.Key_F1 + 1}>"
        elif tecla in TECLAS_QT:
            final = TECLAS_QT[tecla]
        elif evento.text() and evento.text().isprintable():
            final = evento.text().lower()
        else:
            return
        self._terminar()
        self.capturado.emit("+".join(partes + [final]))


class SelectorProgramas(QDialog):
    """Lista con buscador de juegos (Steam, Epic) y programas del menú Inicio."""

    def __init__(self, padre=None):
        super().__init__(padre)
        self.setWindowTitle("Elegir un juego o programa")
        self.resize(520, 560)
        self.elegido = None
        capa = QVBoxLayout(self)
        self.buscador = QLineEdit(placeholderText="🔍  Buscar…", clearButtonEnabled=True)
        self.lista = QListWidget(objectName="lista_programas")
        capa.addWidget(self.buscador)
        capa.addWidget(self.lista, stretch=1)
        botones = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        botones.button(QDialogButtonBox.Ok).setText("Elegir")
        botones.button(QDialogButtonBox.Cancel).setText("Cancelar")
        botones.accepted.connect(self._aceptar)
        botones.rejected.connect(self.reject)
        capa.addWidget(botones)

        self.elementos = programas.todo()
        for e in self.elementos:
            icono = "🎮" if e["origen"] != "Menú Inicio" else "▫"
            item = QListWidgetItem(f"{icono}   {e['nombre']}    ·  {e['origen']}")
            item.setData(Qt.UserRole, e)
            self.lista.addItem(item)
        if not self.elementos:
            self.lista.addItem("No se ha encontrado nada. Usa «Examinar…».")
        self.buscador.textChanged.connect(self._filtrar)
        self.lista.itemDoubleClicked.connect(lambda _: self._aceptar())
        self.buscador.setFocus()

    def showEvent(self, evento):
        super().showEvent(evento)
        # Barra de título oscura si el tema no es el claro
        tema = QApplication.instance().property("tema")
        cristal.aplicar(self, False, oscuro=tema != "claro")

    def _filtrar(self, texto):
        for i in range(self.lista.count()):
            item = self.lista.item(i)
            item.setHidden(bool(texto) and texto.lower() not in item.text().lower())

    def _aceptar(self):
        item = self.lista.currentItem()
        if item and item.data(Qt.UserRole):
            self.elegido = item.data(Qt.UserRole)
            self.accept()


class EditorAccion(QWidget):
    cambiado = Signal(dict)        # la acción nueva: {"tipo": ..., "valor": ..., "nombre": ...}
    pausar_atajos = Signal(bool)   # mientras se capturan teclas

    def __init__(self, permitir_delicadas=True):
        super().__init__()
        self.permitir_delicadas = permitir_delicadas
        self.accion = {"tipo": "ninguna"}
        capa = QVBoxLayout(self)
        capa.setContentsMargins(0, 0, 0, 0)
        capa.setSpacing(8)

        self.combo = QComboBox()
        self.combo.setMaxVisibleItems(18)
        capa.addWidget(self.combo)
        self.descripcion = QLabel(objectName="secundario", wordWrap=True)
        capa.addWidget(self.descripcion)

        # Valor de la acción
        self.fila_valor = QWidget()
        fila = QHBoxLayout(self.fila_valor)
        fila.setContentsMargins(0, 0, 0, 0)
        self.valor = QLineEdit()
        self.numero = QSpinBox(minimum=1, maximum=50, value=3)
        self.captura = CapturaTeclas()
        self.boton_lista = QPushButton("🎮  Elegir de la lista…")
        self.boton_examinar = QPushButton("Examinar…")
        for w in (self.valor, self.numero, self.captura, self.boton_lista, self.boton_examinar):
            fila.addWidget(w)
        fila.setStretch(0, 1)
        capa.addWidget(self.fila_valor)
        self.vista_previa = QLabel(objectName="vista_previa_valor", wordWrap=True)
        capa.addWidget(self.vista_previa)

        self._rellenar_combo()
        self.combo.currentIndexChanged.connect(self._al_cambiar_tipo)
        self.valor.textEdited.connect(lambda t: self._poner_valor(t.strip()))
        self.numero.valueChanged.connect(lambda n: self._poner_valor(str(n)))
        self.captura.capturado.connect(self._al_capturar)
        self.captura.capturando.connect(self.pausar_atajos)
        self.boton_lista.clicked.connect(self._elegir_de_lista)
        self.boton_examinar.clicked.connect(self._examinar)

    def _rellenar_combo(self):
        """Acciones agrupadas: cada grupo con un título que no se puede elegir."""
        self.combo.blockSignals(True)
        self.combo.clear()
        modelo = self.combo.model()
        for grupo in acciones.GRUPOS:
            if grupo != "General":
                titulo = QStandardItem(f"— {grupo} —")
                titulo.setEnabled(False)
                modelo.appendRow(titulo)
            for tipo, datos in acciones.ACCIONES.items():
                if datos["grupo"] != grupo or (datos["delicada"] and not self.permitir_delicadas):
                    continue
                marca = "  ⚠" if datos["delicada"] else ""
                self.combo.addItem(f"   {datos['nombre']}{marca}", tipo)
        self.combo.blockSignals(False)

    def poner(self, accion, permitir_delicadas=True):
        """Carga una acción sin avisar de cambios."""
        if permitir_delicadas != self.permitir_delicadas:
            self.permitir_delicadas = permitir_delicadas
            self._rellenar_combo()
        self.accion = dict(accion)
        self.combo.blockSignals(True)
        self.combo.setCurrentIndex(max(0, self.combo.findData(accion["tipo"])))
        self.combo.blockSignals(False)
        self._mostrar_campos()

    # ---------- Interno ----------

    def _datos(self):
        return acciones.ACCIONES.get(self.accion["tipo"], acciones.ACCIONES["ninguna"])

    def _mostrar_campos(self):
        datos = self._datos()
        parametro = datos["parametro"]
        tipo = parametro["tipo"] if parametro else None
        extra = "  Es una acción delicada: hay que mantener el gesto más tiempo." if datos["delicada"] else ""
        self.descripcion.setText(datos["descripcion"] + extra)
        self.descripcion.setVisible(bool(datos["descripcion"] or extra))
        self.fila_valor.setVisible(tipo is not None)
        self.valor.setVisible(tipo not in (None, "numero"))
        self.numero.setVisible(tipo == "numero")
        self.captura.setVisible(tipo == "teclas")
        self.boton_lista.setVisible(tipo == "programa")
        self.boton_examinar.setVisible(tipo in ("programa", "carpeta"))
        ejemplos = {"teclas": "o escríbelas: <ctrl>+<shift>+t", "texto": "Texto que se escribirá",
                    "programa": "Ruta del .exe o acceso directo", "carpeta": "Ruta de la carpeta",
                    "web": "p. ej. youtube.com", "comando": "p. ej. notepad.exe"}
        self.valor.setPlaceholderText(ejemplos.get(tipo, ""))
        valor = str(self.accion.get("valor", ""))
        if tipo == "numero":
            self.numero.blockSignals(True)
            self.numero.setValue(int(valor) if valor.isdigit() else 3)
            self.numero.blockSignals(False)
        else:
            self.valor.setText(valor)
        self._actualizar_vista_previa()

    def _actualizar_vista_previa(self):
        parametro = self._datos()["parametro"]
        valor = self.accion.get("valor", "")
        texto = ""
        if parametro and parametro["tipo"] == "teclas" and valor:
            try:
                acciones.interpretar_teclas(valor)
                texto = f"Pulsará:  {acciones.legible_teclas(valor)}"
            except ValueError as error:
                texto = f"⚠ Combinación no válida: {error}"
        elif parametro and parametro["tipo"] == "programa" and self.accion.get("nombre"):
            texto = f"Abrirá:  {self.accion['nombre']}"
        self.vista_previa.setText(texto)
        self.vista_previa.setVisible(bool(texto))

    def _al_cambiar_tipo(self):
        self.accion = {"tipo": self.combo.currentData()}
        if self._datos()["parametro"] and self._datos()["parametro"]["tipo"] == "numero":
            self.accion["valor"] = "3"
        self._mostrar_campos()
        self.cambiado.emit(dict(self.accion))

    def _poner_valor(self, valor, nombre=None):
        self.accion["valor"] = valor
        self.accion.pop("nombre", None)
        if nombre:
            self.accion["nombre"] = nombre
        self._actualizar_vista_previa()
        self.cambiado.emit(dict(self.accion))

    def _al_capturar(self, teclas):
        self.valor.setText(teclas)
        self._poner_valor(teclas)

    def _elegir_de_lista(self):
        dialogo = SelectorProgramas(self)
        if dialogo.exec() and dialogo.elegido:
            e = dialogo.elegido
            self.valor.setText(e["destino"])
            self._poner_valor(e["destino"], e["nombre"])

    def _examinar(self):
        if self._datos()["parametro"]["tipo"] == "carpeta":
            ruta = QFileDialog.getExistingDirectory(self, "Elegir carpeta")
        else:
            ruta, _ = QFileDialog.getOpenFileName(
                self, "Elegir programa o juego", "",
                "Programas y accesos directos (*.exe *.lnk *.url *.bat);;Todos los archivos (*)")
        if ruta:
            ruta = ruta.replace("/", "\\")
            self.valor.setText(ruta)
            self._poner_valor(ruta)
