"""Página Gestos: lista con buscador y, a la derecha, los ajustes del gesto elegido.

Todo cambio se aplica al momento (el detector lee la misma configuración) y se
avisa con la señal `cambiado` para que la aplicación lo guarde en disco.
"""
import copy
import json
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFormLayout, QFrame, QHBoxLayout,
                               QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
                               QPushButton, QVBoxLayout, QWidget)

import acciones
import intercambio
from config import nombre_gesto, nuevo_id, registrar_nombres
from interfaz.controles import Deslizador, Interruptor
from motor.movimiento import DIRECCIONES

TIPOS = {"pose": "Pose mantenida", "secuencia": "Secuencia", "movimiento": "Movimiento"}
FILTROS = ["Todos", "Activos", "Poses", "Secuencias", "Movimientos", "Por revisar"]
MANOS = {"cualquiera": "Cualquier mano", "izquierda": "Mano izquierda", "derecha": "Mano derecha"}
TAMANO_MAXIMO_IMPORTAR = 5 * 1024 * 1024  # 5 MB: un archivo de gestos normal ocupa KB


def descripcion(gesto):
    """Texto corto de qué hay que hacer: "Palma abierta → Puño", "Deslizar →"..."""
    if gesto["tipo"] == "secuencia":
        return f"{nombre_gesto(gesto['desde'])} → {nombre_gesto(gesto['hasta'])}"
    if gesto.get("personalizado"):
        que = "Pose grabada" if gesto["tipo"] == "pose" else "Movimiento grabado"
        return f"{que} ({len(gesto.get('muestras', []))} muestras)"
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
        marca = "  ★" if not gesto["predefinido"] else ""  # creado por el usuario
        self.nombre.setText(gesto["nombre"] + marca)
        resumen = f"{TIPOS[gesto['tipo']]} · {acciones.nombre_accion(gesto['accion'])}"
        if gesto["revisar"]:
            resumen = "⚠ Revisar acción · " + resumen
        self.resumen.setText(resumen)


class PaginaGestos(QWidget):
    cambiado = Signal()            # algo ha cambiado: hay que guardar
    probar_accion = Signal(dict)   # ejecutar ahora la acción del gesto
    pedir_regrabar = Signal(dict)  # abrir el asistente para regrabar este gesto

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
        boton_importar = QPushButton("Importar…")
        boton_exportar = QPushButton("Exportar…")
        boton_importar.clicked.connect(self._importar)
        boton_exportar.clicked.connect(self._exportar)
        cabecera.addWidget(boton_importar)
        cabecera.addWidget(boton_exportar)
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

        self.nombre = QLineEdit()
        self.nombre.setMaxLength(40)
        self.etiqueta_nombre = QLabel("Nombre")
        formulario.addRow(self.etiqueta_nombre, self.nombre)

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
        botones = QHBoxLayout()
        self.boton_regrabar = QPushButton("Regrabar")
        self.boton_duplicar = QPushButton("Duplicar")
        self.boton_borrar = QPushButton("Borrar", objectName="boton_peligro")
        for b in (self.boton_regrabar, self.boton_duplicar, self.boton_borrar):
            botones.addWidget(b)
        capa.addLayout(botones)

        self.nombre.textEdited.connect(self._al_renombrar)
        self.boton_regrabar.clicked.connect(lambda: self.gesto and self.pedir_regrabar.emit(self.gesto))
        self.boton_duplicar.clicked.connect(self._duplicar)
        self.boton_borrar.clicked.connect(self._borrar)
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
        controles = (self.mano, self.accion, self.valor, self.repetir, self.nombre)
        for c in controles:
            c.blockSignals(True)

        self.titulo.setText(g["nombre"])
        origen = "Personalizado" if g["personalizado"] else ("Predefinido" if g["predefinido"] else "Creado por ti")
        self.subtitulo.setText(f"{TIPOS[g['tipo']]}: {descripcion(g)}  ·  {origen}")
        self.nombre.setText(g["nombre"])
        self.nombre.setVisible(not g["predefinido"])
        self.etiqueta_nombre.setVisible(not g["predefinido"])
        self.boton_regrabar.setVisible(g["personalizado"])
        self.boton_borrar.setVisible(not g["predefinido"])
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

    def _al_renombrar(self, texto):
        texto = texto.strip()
        if not texto or self.gesto is None:
            return
        self.gesto["nombre"] = texto
        self.titulo.setText(texto)
        registrar_nombres(self.config)  # las secuencias que usan esta pose muestran el nombre nuevo
        self._refrescar_fila()
        self.cambiado.emit()

    def _duplicar(self):
        if self.gesto is None:
            return
        copia = copy.deepcopy(self.gesto)
        copia["nombre"] = f"{self.gesto['nombre']} (copia)"
        copia["id"] = nuevo_id(self.config, copia["nombre"])
        copia.update(predefinido=False, activo=False)
        if copia["personalizado"] and copia["tipo"] == "pose":
            copia["pose"] = f"custom:{copia['id']}"  # la copia tiene sus propias muestras
        self.config["gestos"].append(copia)
        registrar_nombres(self.config)
        self.cambiado.emit()
        self.seleccionar(copia["id"])

    def _borrar(self):
        g = self.gesto
        if g is None or g["predefinido"]:
            return
        clave = f"custom:{g['id']}"
        usan = [s["nombre"] for s in self.config["gestos"] if clave in (s.get("desde"), s.get("hasta"))]
        texto = f"¿Borrar el gesto «{g['nombre']}»? No se puede deshacer."
        if usan:
            texto += "\n\nTambién se borrarán las secuencias que lo usan: " + ", ".join(usan)
        if QMessageBox.question(self, "Borrar gesto", texto) != QMessageBox.Yes:
            return
        self.config["gestos"][:] = [s for s in self.config["gestos"]
                                    if s is not g and clave not in (s.get("desde"), s.get("hasta"))]
        registrar_nombres(self.config)
        self.gesto = None
        self.cambiado.emit()
        self.rellenar()

    # ---------- Exportar / importar ----------

    def _exportar(self):
        propios = [g for g in self.config["gestos"] if not g["predefinido"]]
        if not propios:
            QMessageBox.information(self, "Exportar", "Todavía no has creado ni duplicado ningún gesto.")
            return
        ruta, _ = QFileDialog.getSaveFileName(self, "Exportar mis gestos",
                                              str(Path.home() / "mis_gestos.json"), "Gestos (*.json)")
        if not ruta:
            return
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(intercambio.exportar(propios), f, ensure_ascii=False)
        QMessageBox.information(self, "Exportar", f"Exportados {len(propios)} gestos.")

    def _importar(self):
        ruta, _ = QFileDialog.getOpenFileName(self, "Importar gestos", str(Path.home()), "Gestos (*.json)")
        if not ruta:
            return
        try:
            if Path(ruta).stat().st_size > TAMANO_MAXIMO_IMPORTAR:
                raise intercambio.ErrorImportar("El archivo es demasiado grande.")
            with open(ruta, encoding="utf-8") as f:
                datos = json.load(f)
            importados, descartados = intercambio.importar(datos, self.config)
        except (OSError, ValueError, intercambio.ErrorImportar) as error:
            QMessageBox.warning(self, "Importar", f"No se ha podido importar: {error}")
            return
        registrar_nombres(self.config)
        texto = f"Importados {len(importados)} gestos. Llegan desactivados."
        if any(g["revisar"] for g in importados):
            texto += ("\n\nAlgunos abren programas, carpetas o webs, o pulsan atajos: están marcados "
                      "con ⚠. Revisa su acción antes de activarlos (filtro «Por revisar»).")
        if descartados:
            texto += f"\n\n{descartados} gestos no eran válidos y se han descartado."
        QMessageBox.information(self, "Importar", texto)
        self.cambiado.emit()
        if importados:
            self.seleccionar(importados[0]["id"])

    def recolorear(self):
        """El color principal ha cambiado: se repintan los interruptores."""
        self.color = self.config["interfaz"]["color"]
        self.rellenar()

    def seleccionar(self, gesto_id):
        """Muestra el gesto indicado (quitando filtros que lo oculten)."""
        self.buscador.clear()
        self.filtro.setCurrentIndex(0)
        self.gesto = next((g for g in self.config["gestos"] if g["id"] == gesto_id), None)
        self.rellenar()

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
