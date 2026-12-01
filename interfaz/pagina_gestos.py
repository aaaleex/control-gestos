"""Página Gestos: lista con buscador y, a la derecha, los ajustes del gesto elegido.

Todo cambio se aplica al momento (el detector lee la misma configuración) y se
avisa con la señal `cambiado` para que la aplicación lo guarde en disco.
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QFrame, QHBoxLayout, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout,
                               QWidget)

import acciones
from config import nombre_gesto
from interfaz.controles import Deslizador, Interruptor
from motor.movimiento import DIRECCIONES

TIPOS = {"pose": "Pose mantenida", "secuencia": "Secuencia", "movimiento": "Movimiento"}
FILTROS = ["Todos", "Activos", "Poses", "Secuencias", "Movimientos", "Por revisar"]
MANOS = {"cualquiera": "Cualquier mano", "izquierda": "Mano izquierda", "derecha": "Mano derecha"}


def descripcion(gesto):
    """Texto corto de qué hay que hacer: "Palma abierta → Puño", "Deslizar →"..."""
    if gesto["tipo"] == "secuencia":
        return f"{nombre_gesto(gesto['desde'])} → {nombre_gesto(gesto['hasta'])}"
    if gesto["tipo"] == "movimiento":
        return DIRECCIONES[gesto["movimiento"]]
    return nombre_gesto(gesto["pose"])


def pasa_filtro(gesto, texto, filtro):
    buscado = f"{gesto['nombre']} {descripcion(gesto)} {acciones.nombre_accion(gesto['accion'])}"
    if texto and texto.lower() not in buscado.lower():
        return False
    return {
        "Activos": gesto["activo"],
        "Poses": gesto["tipo"] == "pose",
        "Secuencias": gesto["tipo"] == "secuencia",
        "Movimientos": gesto["tipo"] == "movimiento",
        "Por revisar": gesto["revisar"],
    }.get(filtro, True)


class FilaGesto(QWidget):
    """Una fila de la lista: interruptor, nombre y resumen."""
    interruptor_cambiado = Signal(str, bool)

    def __init__(self, gesto, color):
        super().__init__()
        self.gesto_id = gesto["id"]
        capa = QHBoxLayout(self)
        capa.setContentsMargins(10, 8, 10, 8)
        self.interruptor = Interruptor(color)
        self.interruptor.toggled.connect(lambda si: self.interruptor_cambiado.emit(self.gesto_id, si))
        capa.addWidget(self.interruptor)
        textos = QVBoxLayout()
        textos.setSpacing(0)
        self.nombre = QLabel(objectName="nombre_fila")
        self.resumen = QLabel(objectName="secundario")
        textos.addWidget(self.nombre)
        textos.addWidget(self.resumen)
        capa.addLayout(textos, stretch=1)
        self.refrescar(gesto)

    def refrescar(self, gesto):
        self.interruptor.blockSignals(True)
        self.interruptor.setChecked(gesto["activo"])
        self.interruptor.blockSignals(False)
        marca = "  ★" if not gesto["predefinido"] else ""
        self.nombre.setText(gesto["nombre"] + marca)
        resumen = f"{TIPOS[gesto['tipo']]} · {acciones.nombre_accion(gesto['accion'])}"
        if gesto["revisar"]:
            resumen = "⚠ Revisar acción · " + resumen
        self.resumen.setText(resumen)


class PaginaGestos(QWidget):
    cambiado = Signal()            # algo ha cambiado: hay que guardar
    probar_accion = Signal(dict)   # ejecutar ahora la acción del gesto

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.color = config["interfaz"]["color"]
        self.gesto = None   # gesto seleccionado
        self.filas = {}     # id -> FilaGesto

        capa = QVBoxLayout(self)
        capa.setContentsMargins(28, 24, 28, 24)
        capa.setSpacing(16)

        cabecera = QHBoxLayout()
        cabecera.addWidget(QLabel("Gestos", objectName="titulo_pagina"))
        cabecera.addStretch()
        self.buscador = QLineEdit(placeholderText="🔍  Buscar gesto o acción…", clearButtonEnabled=True)
        self.buscador.setMinimumWidth(260)
        self.filtro = QComboBox()
        self.filtro.addItems(FILTROS)
        cabecera.addWidget(self.buscador)
        cabecera.addWidget(self.filtro)
        capa.addLayout(cabecera)

        cuerpo = QHBoxLayout()
        cuerpo.setSpacing(16)
        capa.addLayout(cuerpo, stretch=1)

        self.lista = QListWidget(objectName="lista_gestos")
        cuerpo.addWidget(self.lista, stretch=3)
        cuerpo.addWidget(self._crear_panel(), stretch=2)

        self.buscador.textChanged.connect(self.rellenar)
        self.filtro.currentTextChanged.connect(self.rellenar)
        self.lista.currentItemChanged.connect(self._al_elegir)
        self.rellenar()

    # ---------- Panel de detalle ----------

    def _crear_panel(self):
        panel = QFrame(objectName="tarjeta")
        capa = QVBoxLayout(panel)
        capa.setContentsMargins(20, 18, 20, 18)
        capa.setSpacing(10)

        self.titulo = QLabel(objectName="gesto_grande")
        self.titulo.setWordWrap(True)
        self.subtitulo = QLabel(objectName="secundario")
        capa.addWidget(self.titulo)
        capa.addWidget(self.subtitulo)

        formulario = QFormLayout()
        formulario.setVerticalSpacing(12)
        formulario.setLabelAlignment(Qt.AlignLeft)

        self.mano = QComboBox()
        for clave, texto in MANOS.items():
            self.mano.addItem(texto, clave)
        formulario.addRow("Mano", self.mano)

        self.accion = QComboBox()
        formulario.addRow("Acción", self.accion)
        self.valor = QLineEdit()
        self.etiqueta_valor = QLabel("Valor")
        formulario.addRow(self.etiqueta_valor, self.valor)

        self.sensibilidad = Deslizador(0.1, 0.9, 0.05, "{:.0%}")
        formulario.addRow("Sensibilidad", self.sensibilidad)
        self.tiempo = Deslizador(0.0, 3.0, 0.05, "{:.2f} s")
        self.etiqueta_tiempo = QLabel("Tiempo mantenido")
        formulario.addRow(self.etiqueta_tiempo, self.tiempo)
        self.pausa = Deslizador(0.0, 5.0, 0.1, "{:.1f} s")
        formulario.addRow("Pausa después", self.pausa)
        self.repetir = QCheckBox("Repetir la acción mientras se mantiene")
        formulario.addRow("", self.repetir)
        capa.addLayout(formulario)

        self.aviso = QLabel(objectName="aviso")
        self.aviso.setWordWrap(True)
        capa.addWidget(self.aviso)
        capa.addStretch()

        self.boton_probar = QPushButton("Probar la acción ahora")
        capa.addWidget(self.boton_probar)

        self.mano.currentIndexChanged.connect(lambda: self._poner("mano", self.mano.currentData()))
        self.accion.currentIndexChanged.connect(self._al_cambiar_accion)
        self.valor.textEdited.connect(self._al_cambiar_valor)
        self.sensibilidad.cambiado.connect(lambda v: self._poner("sensibilidad", v))
        self.tiempo.cambiado.connect(lambda v: self._poner("tiempo_mantenido", v))
        self.pausa.cambiado.connect(lambda v: self._poner("pausa", v))
        self.repetir.toggled.connect(lambda si: self._poner("repetir", si))
        self.boton_probar.clicked.connect(lambda: self.gesto and self.probar_accion.emit(self.gesto["accion"]))
        self.panel = panel
        return panel

    def _cargar_panel(self):
        """Muestra en el panel los datos del gesto seleccionado."""
        g = self.gesto
        self.panel.setEnabled(g is not None)
        if g is None:
            self.titulo.setText("Elige un gesto")
            self.subtitulo.setText("")
            return
        controles = (self.mano, self.accion, self.valor, self.repetir)
        for c in controles:
            c.blockSignals(True)

        self.titulo.setText(g["nombre"])
        self.subtitulo.setText(f"{TIPOS[g['tipo']]}: {descripcion(g)}")
        self.mano.setCurrentIndex(self.mano.findData(g["mano"]))

        # Un movimiento no se puede "mantener", así que no admite acciones delicadas
        self.accion.clear()
        for tipo, datos in acciones.ACCIONES.items():
            if g["tipo"] == "movimiento" and datos["delicada"]:
                continue
            self.accion.addItem(datos["nombre"], tipo)
        self.accion.setCurrentIndex(max(0, self.accion.findData(g["accion"]["tipo"])))
        self.valor.setText(str(g["accion"].get("valor", "")))

        self.sensibilidad.poner(g["sensibilidad"])
        self.tiempo.poner(g["tiempo_mantenido"])
        self.pausa.poner(g["pausa"])
        self.repetir.setChecked(g["repetir"])

        es_movimiento = g["tipo"] == "movimiento"
        self.tiempo.setVisible(not es_movimiento)
        self.etiqueta_tiempo.setVisible(not es_movimiento)
        self.etiqueta_tiempo.setText("Mantener cada pose" if g["tipo"] == "secuencia" else "Tiempo mantenido")
        self.repetir.setVisible(g["tipo"] == "pose")

        for c in controles:
            c.blockSignals(False)
        self._actualizar_valor_y_aviso()

    def _actualizar_valor_y_aviso(self):
        datos = acciones.ACCIONES.get(self.gesto["accion"]["tipo"], {})
        parametro = datos.get("parametro")
        self.valor.setVisible(bool(parametro))
        self.etiqueta_valor.setVisible(bool(parametro))
        self.valor.setPlaceholderText(parametro or "")

        avisos = []
        if self.gesto["revisar"]:
            avisos.append("⚠ Este gesto se importó: revisa la acción antes de activarlo.")
        if datos.get("delicada"):
            extra = self.config["deteccion"]["extra_delicadas"]
            avisos.append(f"Acción delicada: hay que mantener el gesto {extra:.1f} s más.")
        self.aviso.setText("\n".join(avisos))
        self.aviso.setVisible(bool(avisos))

    # ---------- Cambios ----------

    def _poner(self, clave, valor):
        if self.gesto is None:
            return
        self.gesto[clave] = valor
        self._refrescar_fila()
        self.cambiado.emit()

    def _al_cambiar_accion(self):
        if self.gesto is None:
            return
        self.gesto["accion"] = {"tipo": self.accion.currentData()}
        self.valor.clear()
        self._actualizar_valor_y_aviso()
        self._refrescar_fila()
        self.cambiado.emit()

    def _al_cambiar_valor(self, texto):
        if self.gesto is None:
            return
        self.gesto["accion"]["valor"] = texto.strip()
        self._refrescar_fila()
        self.cambiado.emit()

    def _al_interruptor(self, gesto_id, activo):
        for g in self.config["gestos"]:
            if g["id"] == gesto_id:
                g["activo"] = activo
                if activo:
                    g["revisar"] = False  # al activarlo, el usuario da la acción por revisada
                self.filas[gesto_id].refrescar(g)
                if g is self.gesto:
                    self._actualizar_valor_y_aviso()
        self.cambiado.emit()

    def _refrescar_fila(self):
        fila = self.filas.get(self.gesto["id"])
        if fila:
            fila.refrescar(self.gesto)

    # ---------- Lista ----------

    def rellenar(self):
        """Vuelve a construir la lista según el buscador y el filtro."""
        seleccionado = self.gesto["id"] if self.gesto else None
        self.lista.blockSignals(True)
        self.lista.clear()
        self.filas = {}
        for g in self.config["gestos"]:
            if not pasa_filtro(g, self.buscador.text(), self.filtro.currentText()):
                continue
            elemento = QListWidgetItem()
            elemento.setData(Qt.UserRole, g["id"])
            fila = FilaGesto(g, self.color)
            fila.interruptor_cambiado.connect(self._al_interruptor)
            elemento.setSizeHint(fila.sizeHint())
            self.lista.addItem(elemento)
            self.lista.setItemWidget(elemento, fila)
            self.filas[g["id"]] = fila
            if g["id"] == seleccionado:
                self.lista.setCurrentItem(elemento)
        self.lista.blockSignals(False)
        if self.lista.currentItem() is None and self.lista.count():
            self.lista.setCurrentRow(0)
        self._al_elegir(self.lista.currentItem())

    def _al_elegir(self, elemento, *_):
        gesto_id = elemento.data(Qt.UserRole) if elemento else None
        self.gesto = next((g for g in self.config["gestos"] if g["id"] == gesto_id), None)
        self._cargar_panel()
