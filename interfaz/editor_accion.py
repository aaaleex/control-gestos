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
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
                               QDoubleSpinBox, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QPushButton, QSpinBox, QVBoxLayout, QWidget)

from nucleo import acciones
from sistema import programas
from interfaz import cristal
from interfaz.componentes.controles import Boton
from interfaz.idioma import nombre_accion, tr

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
        self.setText(tr("Pulsa la combinación ahora…"))
        self.capturando.emit(True)
        self.grabKeyboard()

    def _terminar(self):
        self.esperando = False
        self.releaseKeyboard()
        self.setText(tr("⌨  Pulsar teclas…"))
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
        self.setWindowTitle(tr("Elegir un juego o programa"))
        self.resize(520, 560)
        self.elegido = None
        capa = QVBoxLayout(self)
        self.buscador = QLineEdit(placeholderText=tr("🔍  Buscar…"), clearButtonEnabled=True)
        self.lista = QListWidget(objectName="lista_programas")
        capa.addWidget(self.buscador)
        capa.addWidget(self.lista, stretch=1)
        botones = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        botones.button(QDialogButtonBox.Ok).setText(tr("Elegir"))
        botones.button(QDialogButtonBox.Cancel).setText(tr("Cancelar"))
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
            self.lista.addItem(tr("No se ha encontrado nada. Usa «Examinar…»."))
        self.buscador.textChanged.connect(self._filtrar)
        self.lista.itemDoubleClicked.connect(lambda _: self._aceptar())
        self.buscador.setFocus()

    def showEvent(self, evento):
        super().showEvent(evento)
        # Barra de título oscura si el tema no es el claro
        tema = QApplication.instance().property("tema")
        cristal.aplicar(self, False, oscuro=tema not in ("claro", "cristal"))

    def _filtrar(self, texto):
        for i in range(self.lista.count()):
            item = self.lista.item(i)
            item.setHidden(bool(texto) and texto.lower() not in item.text().lower())

    def _aceptar(self):
        item = self.lista.currentItem()
        if item and item.data(Qt.UserRole):
            self.elegido = item.data(Qt.UserRole)
            self.accept()


class FilaAccion(QWidget):
    """Una fila del selector: nombre en negrita y descripción debajo."""

    def __init__(self, titulo, descripcion):
        super().__init__()
        capa = QVBoxLayout(self)
        capa.setContentsMargins(10, 6, 10, 6)
        capa.setSpacing(1)
        capa.addWidget(QLabel(titulo, objectName="nombre_fila"))
        if descripcion:
            capa.addWidget(QLabel(descripcion, objectName="secundario"))


class SelectorAccion(QDialog):
    """Elegir una acción: buscador, acciones agrupadas con su descripción y tus acciones propias.

    contexto "gesto": lo que hace un gesto (incluye tus acciones propias).
    contexto "paso":  un paso dentro de una acción propia (incluye «Esperar»).
    """

    def __init__(self, padre=None, contexto="gesto", permitir_delicadas=True):
        super().__init__(padre)
        self.setWindowTitle(tr("Elegir acción"))
        self.resize(560, 640)
        self.elegida = None
        capa = QVBoxLayout(self)
        self.buscador = QLineEdit(placeholderText=tr("🔍  Buscar: volumen, pestaña, abrir, teclas…"),
                                  clearButtonEnabled=True)
        self.lista = QListWidget(objectName="lista_acciones")
        capa.addWidget(self.buscador)
        capa.addWidget(self.lista, stretch=1)
        botones = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        botones.button(QDialogButtonBox.Ok).setText(tr("Elegir"))
        botones.button(QDialogButtonBox.Cancel).setText(tr("Cancelar"))
        botones.accepted.connect(self._aceptar)
        botones.rejected.connect(self.reject)
        capa.addWidget(botones)

        if contexto == "gesto" and acciones.acciones_propias:
            self._grupo("★ Mis acciones")
            for propia in acciones.acciones_propias:
                pasos = len(propia["pasos"])
                delicada = acciones.es_delicada({"tipo": "mi_accion", "valor": propia["id"]})
                if delicada and not permitir_delicadas:
                    continue
                self._opcion({"tipo": "mi_accion", "valor": propia["id"]},
                             f"★ {propia['nombre']}" + ("  ⚠" if delicada else ""),
                             tr("{n} pasos", n=pasos) + ": " +
                             " → ".join(nombre_accion(p) for p in propia["pasos"][:4]))
        if contexto == "paso":
            self._grupo("Pasos")
            self._opcion({"tipo": "esperar", "valor": "1"}, "Esperar", "Pausa entre dos pasos.")
        for grupo in acciones.GRUPOS:
            opciones = [(t, d) for t, d in acciones.ACCIONES.items() if d["grupo"] == grupo
                        and t not in acciones.ESPECIALES and (permitir_delicadas or not d["delicada"])]
            if not opciones:
                continue
            self._grupo(grupo)
            for tipo, datos in opciones:
                marca = "  ⚠" if datos["delicada"] else ""
                self._opcion({"tipo": tipo}, datos["nombre"] + marca, datos["descripcion"])

        self.buscador.textChanged.connect(self._filtrar)
        self.lista.itemDoubleClicked.connect(lambda _: self._aceptar())
        self.buscador.setFocus()

    def showEvent(self, evento):
        super().showEvent(evento)
        tema = QApplication.instance().property("tema")
        cristal.aplicar(self, False, oscuro=tema not in ("claro", "cristal"))

    def _grupo(self, nombre):
        item = QListWidgetItem()
        item.setFlags(Qt.NoItemFlags)  # los títulos no se pueden elegir
        etiqueta = QLabel(tr(nombre).upper(), objectName="grupo_selector")
        item.setSizeHint(etiqueta.sizeHint())
        self.lista.addItem(item)
        self.lista.setItemWidget(item, etiqueta)

    def _opcion(self, accion, titulo, descripcion):
        item = QListWidgetItem()
        item.setData(Qt.UserRole, accion)
        # Se busca en el idioma de la interfaz y también en castellano
        item.setData(Qt.UserRole + 1, f"{titulo} {descripcion} {tr(titulo)} {tr(descripcion)}".lower())
        fila = FilaAccion(tr(titulo), tr(descripcion))
        item.setSizeHint(fila.sizeHint())
        self.lista.addItem(item)
        self.lista.setItemWidget(item, fila)

    def _filtrar(self, texto):
        texto = texto.lower().strip()
        # Muestra las opciones que coinciden y los títulos de grupo que tienen alguna
        titulo, visibles = None, 0
        for i in range(self.lista.count()):
            item = self.lista.item(i)
            if item.data(Qt.UserRole) is None:
                if titulo is not None:
                    titulo.setHidden(visibles == 0)
                titulo, visibles = item, 0
                continue
            coincide = not texto or all(p in item.data(Qt.UserRole + 1) for p in texto.split())
            item.setHidden(not coincide)
            visibles += coincide
        if titulo is not None:
            titulo.setHidden(visibles == 0)
        # Con un solo resultado, queda seleccionado (Intro lo elige)
        primero = next((self.lista.item(i) for i in range(self.lista.count())
                        if not self.lista.item(i).isHidden() and self.lista.item(i).data(Qt.UserRole)), None)
        if primero:
            self.lista.setCurrentItem(primero)

    def _aceptar(self):
        item = self.lista.currentItem()
        if item and item.data(Qt.UserRole):
            self.elegida = dict(item.data(Qt.UserRole))
            self.accept()


class EditorAccion(QWidget):
    cambiado = Signal(dict)        # la acción nueva: {"tipo": ..., "valor": ..., "nombre": ...}
    pausar_atajos = Signal(bool)   # mientras se capturan teclas

    def __init__(self, permitir_delicadas=True, contexto="gesto"):
        super().__init__()
        self.permitir_delicadas = permitir_delicadas
        self.contexto = contexto
        self.accion = {"tipo": "ninguna"}
        capa = QVBoxLayout(self)
        capa.setContentsMargins(0, 0, 0, 0)
        capa.setSpacing(8)

        fila_actual = QHBoxLayout()
        self.actual = QLabel(objectName="accion_actual", wordWrap=True)
        self.grupo = QLabel(objectName="chip")
        self.boton_cambiar = Boton(tr("Cambiar…"), None)
        self.boton_cambiar.setCursor(Qt.PointingHandCursor)
        # Nombre de la acción y «Cambiar…» en una fila; debajo, su grupo (etiqueta) y qué hace.
        # (Antes el grupo iba en la misma fila y el nombre se partía en tres líneas)
        fila_actual.addWidget(self.actual, stretch=1)
        fila_actual.addWidget(self.boton_cambiar, alignment=Qt.AlignTop)
        capa.addLayout(fila_actual)
        fila_descripcion = QHBoxLayout()
        fila_descripcion.setSpacing(8)
        self.descripcion = QLabel(objectName="secundario", wordWrap=True)
        fila_descripcion.addWidget(self.grupo, alignment=Qt.AlignTop)
        fila_descripcion.addWidget(self.descripcion, stretch=1)
        capa.addLayout(fila_descripcion)

        # Valor de la acción
        self.fila_valor = QWidget()
        fila = QHBoxLayout(self.fila_valor)
        fila.setContentsMargins(0, 0, 0, 0)
        self.valor = QLineEdit()
        self.numero = QSpinBox(minimum=1, maximum=50, value=3, suffix=" líneas")
        self.segundos = QDoubleSpinBox(minimum=0.1, maximum=30.0, value=1.0, singleStep=0.5,
                                       decimals=1, suffix=" s")
        self.captura = CapturaTeclas()
        self.boton_lista = Boton(tr("Elegir de la lista…"), "gamepad-2")
        self.boton_examinar = Boton(tr("Examinar…"), "folder")
        for w in (self.valor, self.numero, self.segundos, self.captura, self.boton_lista, self.boton_examinar):
            fila.addWidget(w)
        fila.setStretch(0, 1)
        capa.addWidget(self.fila_valor)
        self.vista_previa = QLabel(objectName="vista_previa_valor", wordWrap=True)
        capa.addWidget(self.vista_previa)

        self.boton_cambiar.clicked.connect(self._elegir_accion)
        self.valor.textEdited.connect(lambda t: self._poner_valor(t.strip()))
        self.numero.valueChanged.connect(lambda n: self._poner_valor(str(n)))
        self.segundos.valueChanged.connect(lambda n: self._poner_valor(f"{n:g}"))
        self.captura.capturado.connect(self._al_capturar)
        self.captura.capturando.connect(self.pausar_atajos)
        self.boton_lista.clicked.connect(self._elegir_de_lista)
        self.boton_examinar.clicked.connect(self._examinar)
        self._mostrar_campos()

    def poner(self, accion, permitir_delicadas=True):
        """Carga una acción sin avisar de cambios."""
        self.permitir_delicadas = permitir_delicadas
        self.accion = dict(accion)
        self._mostrar_campos()

    # ---------- Interno ----------

    def _datos(self):
        return acciones.ACCIONES.get(self.accion["tipo"], acciones.ACCIONES["ninguna"])

    def _elegir_accion(self):
        dialogo = SelectorAccion(self, self.contexto, self.permitir_delicadas)
        if dialogo.exec() and dialogo.elegida:
            self.accion = dialogo.elegida
            parametro = self._datos()["parametro"]
            if parametro and parametro["tipo"] == "numero":
                self.accion["valor"] = "3"
            self._mostrar_campos()
            self.cambiado.emit(dict(self.accion))
            if parametro and parametro["tipo"] == "teclas":
                self.captura.setFocus()  # listo para pulsar las teclas
            elif parametro and parametro["tipo"] in ("texto", "web", "comando", "programa", "carpeta"):
                self.valor.setFocus()

    def _mostrar_campos(self):
        datos = self._datos()
        parametro = datos["parametro"]
        tipo = parametro["tipo"] if parametro else None
        self.actual.setText(nombre_accion({"tipo": self.accion["tipo"], "valor": self.accion.get("valor")})
                            if tipo in ("mi_accion", "segundos") else tr(datos["nombre"]))
        self.grupo.setText(tr(datos["grupo"]) if self.accion["tipo"] != "ninguna" else "")
        self.grupo.setVisible(self.accion["tipo"] != "ninguna")
        delicada = acciones.es_delicada(self.accion)
        extra = "  " + tr("⚠ Delicada: hay que mantener el gesto más tiempo.") if delicada else ""
        self.descripcion.setText(tr(datos["descripcion"]) + extra)
        self.descripcion.setVisible(bool(datos["descripcion"] or extra))

        con_valor = tipo not in (None, "mi_accion")
        self.fila_valor.setVisible(con_valor)
        self.valor.setVisible(tipo in ("teclas", "texto", "programa", "carpeta", "web", "comando"))
        self.numero.setVisible(tipo == "numero")
        self.segundos.setVisible(tipo == "segundos")
        self.captura.setVisible(tipo == "teclas")
        self.boton_lista.setVisible(tipo == "programa")
        self.boton_examinar.setVisible(tipo in ("programa", "carpeta"))
        ejemplos = {"teclas": "o escríbelas: <ctrl>+<shift>+t", "texto": "Texto que se escribirá",
                    "programa": "Ruta del .exe o acceso directo", "carpeta": "Ruta de la carpeta",
                    "web": "p. ej. youtube.com", "comando": "p. ej. notepad.exe"}
        self.valor.setPlaceholderText(tr(ejemplos.get(tipo, "")))
        valor = str(self.accion.get("valor", ""))
        for control in (self.numero, self.segundos):
            control.blockSignals(True)
        if tipo == "numero":
            self.numero.setValue(int(valor) if valor.isdigit() else 3)
        elif tipo == "segundos":
            self.segundos.setValue(acciones._segundos(valor, 1.0))
        else:
            self.valor.setText(valor)
        for control in (self.numero, self.segundos):
            control.blockSignals(False)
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
                texto = tr("⚠ Combinación no válida: {error}", error=error)
        elif parametro and parametro["tipo"] == "programa" and self.accion.get("nombre"):
            texto = f"Abrirá:  {self.accion['nombre']}"
        self.vista_previa.setText(texto)
        self.vista_previa.setVisible(bool(texto))

    def _poner_valor(self, valor, nombre=None):
        self.accion["valor"] = valor
        self.accion.pop("nombre", None)
        if nombre:
            self.accion["nombre"] = nombre
        if self._datos()["parametro"]["tipo"] == "segundos":
            self.actual.setText(acciones.nombre_accion(self.accion))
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
                self, tr("Elegir programa o juego"), "",
                "Programas y accesos directos (*.exe *.lnk *.url *.bat);;Todos los archivos (*)")
        if ruta:
            ruta = ruta.replace("/", "\\")
            self.valor.setText(ruta)
            self._poner_valor(ruta)
