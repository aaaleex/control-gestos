"""Página Acciones: crea tus propias acciones con varios pasos seguidos.

Ejemplo: «Modo música» = abrir Spotify → esperar 3 s → reproducir/pausar.
Luego se asignan a cualquier gesto (aparecen arriba del todo en «Cambiar…» como ★).
"""
import copy

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMessageBox, QPushButton, QSizePolicy, QVBoxLayout, QWidget)

from nucleo import acciones
from nucleo.config import nuevo_id_accion
from interfaz.componentes.controles import Boton
from interfaz.componentes.panel import Panel
from interfaz.editor_accion import EditorAccion
from interfaz.idioma import nombre_accion, tr
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import pixmap

# Ideas para empezar (se crean con un clic y luego se cambian a tu gusto)
PLANTILLAS = {
    "Modo música": [{"tipo": "abrir_web", "valor": "open.spotify.com"}, {"tipo": "esperar", "valor": "4"},
                    {"tipo": "reproducir_pausar"}],
    "Copiar y pegar en otra ventana": [{"tipo": "copiar"}, {"tipo": "cambiar_ventana"},
                                       {"tipo": "esperar", "valor": "0.5"}, {"tipo": "pegar"}],
    "Ordenar dos ventanas": [{"tipo": "ajustar_izquierda"}, {"tipo": "esperar", "valor": "0.6"},
                             {"tipo": "cambiar_ventana"}, {"tipo": "esperar", "valor": "0.4"},
                             {"tipo": "ajustar_derecha"}],
}


class FilaPropia(QWidget):
    def __init__(self, titulo, resumen):
        super().__init__()
        capa = QVBoxLayout(self)
        capa.setContentsMargins(12, 8, 12, 8)
        capa.setSpacing(1)
        self.titulo = QLabel(titulo, objectName="nombre_fila")
        self.resumen = QLabel(resumen, objectName="secundario")
        capa.addWidget(self.titulo)
        capa.addWidget(self.resumen)


class PaginaAcciones(QWidget):
    cambiado = Signal()            # guardar (y refrescar lo que muestre acciones)
    probar = Signal(dict)          # ejecutar ahora una acción
    pausar_atajos = Signal(bool)

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.propia = None  # acción propia seleccionada
        capa = QVBoxLayout(self)
        capa.setContentsMargins(28, 8, 28, 24)   # título a la misma altura que en las demás páginas
        capa.setSpacing(16)

        # Cabecera como en las demás páginas: título y, justo debajo, la explicación
        cabecera = QHBoxLayout()
        textos = QVBoxLayout()
        textos.setSpacing(2)
        textos.addWidget(QLabel(tr("Acciones"), objectName="titulo_pagina"))
        textos.addWidget(QLabel(tr("Crea acciones de varios pasos y asígnalas a un gesto en «Gestos» → "
                                   "Acción → Cambiar… (salen arriba, con ★)."), objectName="secundario",
                                wordWrap=True))
        cabecera.addLayout(textos, stretch=1)
        boton_nueva = Boton(tr("Nueva acción"), "plus", "boton_principal")
        boton_nueva.setMinimumWidth(190)
        boton_nueva.clicked.connect(lambda: self._crear("Nueva acción", [{"tipo": "ninguna"}]))
        cabecera.addWidget(boton_nueva, alignment=Qt.AlignTop)
        capa.addLayout(cabecera)

        cuerpo = QHBoxLayout()
        cuerpo.setSpacing(16)
        capa.addLayout(cuerpo, stretch=1)

        izquierda = QVBoxLayout()
        self.lista = QListWidget(objectName="lista_acciones")
        izquierda.addWidget(self.lista, stretch=1)
        izquierda.addWidget(QLabel(tr("Ideas para empezar"), objectName="titulo_tarjeta"))
        for nombre, pasos in PLANTILLAS.items():
            boton = Boton(nombre, "plus")
            boton.clicked.connect(lambda _=False, n=nombre, p=pasos: self._crear(n, p))
            izquierda.addWidget(boton)
        # Sin acciones, la lista se oculta y las ideas suben arriba (no queda un hueco vacío)
        self.relleno = QWidget()
        self.relleno.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        izquierda.addWidget(self.relleno, stretch=1)
        cuerpo.addLayout(izquierda, stretch=2)
        cuerpo.addWidget(self._crear_panel(), stretch=3)

        self.lista.currentItemChanged.connect(self._al_elegir)
        self.rellenar()

    # ---------- Panel ----------

    def _crear_panel(self):
        panel = Panel()
        capa = QVBoxLayout(panel)
        capa.setContentsMargins(20, 18, 20, 18)
        capa.setSpacing(10)
        # Estado vacío: icono, qué es esto y qué hacer
        self.vacio = QWidget()
        capa_vacio = QVBoxLayout(self.vacio)
        capa_vacio.addStretch(1)
        icono = QLabel(alignment=Qt.AlignCenter)
        icono.setPixmap(pixmap("zap", TEMA.c["tenue"], 40))
        capa_vacio.addWidget(icono)
        capa_vacio.addWidget(QLabel(tr("Todavía no tienes acciones propias"), objectName="nombre_fila",
                                    alignment=Qt.AlignCenter))
        capa_vacio.addWidget(QLabel(tr("Crea una acción con «Nueva acción» o con una de las ideas."),
                                    objectName="secundario", wordWrap=True, alignment=Qt.AlignCenter))
        capa_vacio.addStretch(1)
        capa.addWidget(self.vacio, stretch=1)

        self.contenido = QWidget()
        c = QVBoxLayout(self.contenido)
        c.setContentsMargins(0, 0, 0, 0)
        c.setSpacing(10)
        self.nombre = QLineEdit(placeholderText=tr("Nombre de la acción"), objectName="nombre_accion")
        self.nombre.setMaxLength(40)
        c.addWidget(QLabel(tr("Nombre"), objectName="titulo_tarjeta"))
        c.addWidget(self.nombre)
        self.usada = QLabel(objectName="secundario", wordWrap=True)
        c.addWidget(self.usada)

        c.addWidget(QLabel(tr("Pasos (se hacen en este orden)"), objectName="titulo_tarjeta"))
        self.pasos = QListWidget(objectName="lista_pasos")
        self.pasos.setMinimumHeight(150)
        c.addWidget(self.pasos, stretch=1)
        fila = QHBoxLayout()
        self.boton_paso = Boton(tr("Paso"), "plus")
        self.boton_espera = Boton(tr("Esperar"), "hourglass")
        self.boton_subir = Boton("", "move-up", "boton_icono", ayuda=tr("Subir el paso"))
        self.boton_bajar = Boton("", "move-down", "boton_icono", ayuda=tr("Bajar el paso"))
        self.boton_quitar = Boton(tr("Quitar"), "x", "boton_peligro")
        for b in (self.boton_paso, self.boton_espera, self.boton_subir, self.boton_bajar, self.boton_quitar):
            fila.addWidget(b)
        c.addLayout(fila)

        c.addWidget(QLabel(tr("Paso elegido"), objectName="titulo_tarjeta"))
        self.editor = EditorAccion(contexto="paso")
        c.addWidget(self.editor)

        abajo = QHBoxLayout()
        self.boton_probar = Boton(tr("Probar ahora"), "play")
        self.boton_duplicar = Boton(tr("Duplicar"), "copy")
        self.boton_borrar = Boton(tr("Borrar acción"), "trash-2", "boton_peligro")
        for b in (self.boton_probar, self.boton_duplicar, self.boton_borrar):
            abajo.addWidget(b)
        c.addLayout(abajo)
        capa.addWidget(self.contenido, stretch=1)

        self.nombre.textEdited.connect(self._renombrar)
        self.pasos.currentRowChanged.connect(self._elegir_paso)
        self.boton_paso.clicked.connect(lambda: self._anadir_paso({"tipo": "ninguna"}, elegir=True))
        self.boton_espera.clicked.connect(lambda: self._anadir_paso({"tipo": "esperar", "valor": "1"}))
        self.boton_subir.clicked.connect(lambda: self._mover(-1))
        self.boton_bajar.clicked.connect(lambda: self._mover(1))
        self.boton_quitar.clicked.connect(self._quitar_paso)
        self.editor.cambiado.connect(self._al_cambiar_paso)
        self.editor.pausar_atajos.connect(self.pausar_atajos)
        self.boton_probar.clicked.connect(
            lambda: self.propia and self.probar.emit({"tipo": "mi_accion", "valor": self.propia["id"]}))
        self.boton_duplicar.clicked.connect(self._duplicar)
        self.boton_borrar.clicked.connect(self._borrar)
        return panel

    # ---------- Lista de acciones ----------

    def _gestos_que_la_usan(self, propia):
        return [g["nombre"] for g in self.config["gestos"]
                if g["accion"]["tipo"] == "mi_accion" and g["accion"].get("valor") == propia["id"]]

    def _resumen(self, propia):
        n = len(propia["pasos"])
        usos = len(self._gestos_que_la_usan(propia))
        texto = tr("{n} pasos", n=n)
        return texto + (" · " + tr("en {n} gestos", n=usos) if usos else " · " + tr("sin asignar"))

    def rellenar(self):
        seleccionada = self.propia["id"] if self.propia else None
        self.lista.blockSignals(True)
        self.lista.clear()
        for propia in self.config["acciones_propias"]:
            item = QListWidgetItem()
            item.setData(Qt.UserRole, propia["id"])
            fila = FilaPropia(f"★  {propia['nombre']}", self._resumen(propia))
            item.setSizeHint(fila.sizeHint())
            self.lista.addItem(item)
            self.lista.setItemWidget(item, fila)
            if propia["id"] == seleccionada:
                self.lista.setCurrentItem(item)
        self.lista.blockSignals(False)
        self.lista.setVisible(self.lista.count() > 0)
        self.relleno.setVisible(self.lista.count() == 0)
        if self.lista.currentItem() is None and self.lista.count():
            self.lista.setCurrentRow(0)
        self._al_elegir(self.lista.currentItem())

    def _al_elegir(self, item, *_):
        propia_id = item.data(Qt.UserRole) if item else None
        self.propia = acciones.buscar_propia(propia_id)
        self.vacio.setVisible(self.propia is None)
        self.contenido.setVisible(self.propia is not None)
        if self.propia:
            self.nombre.setText(self.propia["nombre"])
            usan = self._gestos_que_la_usan(self.propia)
            self.usada.setText(tr("La usan: ") + ", ".join(usan) if usan
                               else tr("Todavía no la usa ningún gesto."))
            self._rellenar_pasos(0)

    def _crear(self, nombre, pasos):
        existentes = {a["nombre"].lower() for a in self.config["acciones_propias"]}
        base, n = nombre, 2
        while nombre.lower() in existentes:
            nombre, n = f"{base} {n}", n + 1
        propia = {"id": nuevo_id_accion(self.config, nombre), "nombre": nombre, "pasos": copy.deepcopy(pasos)}
        self.config["acciones_propias"].append(propia)
        self.propia = propia
        self.cambiado.emit()
        self.rellenar()
        self.nombre.setFocus()
        self.nombre.selectAll()

    def _renombrar(self, texto):
        if self.propia and texto.strip():
            self.propia["nombre"] = texto.strip()
            self._refrescar_fila()
            self.cambiado.emit()

    def _refrescar_fila(self):
        item = self.lista.currentItem()
        if item:
            fila = self.lista.itemWidget(item)
            fila.titulo.setText(f"★  {self.propia['nombre']}")
            fila.resumen.setText(self._resumen(self.propia))

    def _duplicar(self):
        if self.propia:
            self._crear(f"{self.propia['nombre']} (copia)", self.propia["pasos"])

    def _borrar(self):
        if not self.propia:
            return
        usan = self._gestos_que_la_usan(self.propia)
        texto = tr("¿Borrar la acción «{nombre}»?", nombre=self.propia["nombre"])
        if usan:
            texto += "\n\nLos gestos que la usan se quedarán sin acción: " + ", ".join(usan)
        if QMessageBox.question(self, tr("Borrar acción"), texto) != QMessageBox.Yes:
            return
        for g in self.config["gestos"]:
            if g["accion"]["tipo"] == "mi_accion" and g["accion"].get("valor") == self.propia["id"]:
                g["accion"] = {"tipo": "ninguna"}
        self.config["acciones_propias"].remove(self.propia)
        self.propia = None
        self.cambiado.emit()
        self.rellenar()

    # ---------- Pasos ----------

    def _rellenar_pasos(self, fila_elegida):
        self.pasos.blockSignals(True)
        self.pasos.clear()
        for i, paso in enumerate(self.propia["pasos"], start=1):
            icono = "⏱" if paso["tipo"] == "esperar" else "▸"
            self.pasos.addItem(f"{i}.  {icono}  {acciones.nombre_accion(paso)}")
        self.pasos.blockSignals(False)
        if self.propia["pasos"]:
            self.pasos.setCurrentRow(max(0, min(fila_elegida, len(self.propia["pasos"]) - 1)))
        self._elegir_paso(self.pasos.currentRow())

    def _elegir_paso(self, fila):
        hay = 0 <= fila < len(self.propia["pasos"]) if self.propia else False
        self.editor.setVisible(hay)
        for b in (self.boton_subir, self.boton_bajar, self.boton_quitar):
            b.setEnabled(hay)
        if hay:
            self.editor.poner(self.propia["pasos"][fila])

    def _anadir_paso(self, paso, elegir=False):
        self.propia["pasos"].append(paso)
        self._rellenar_pasos(len(self.propia["pasos"]) - 1)
        self._refrescar_fila()
        self.cambiado.emit()
        if elegir:
            self.editor._elegir_accion()  # abre directamente el selector de acciones

    def _al_cambiar_paso(self, accion):
        fila = self.pasos.currentRow()
        if self.propia and 0 <= fila < len(self.propia["pasos"]):
            self.propia["pasos"][fila] = accion
            icono = "⏱" if accion["tipo"] == "esperar" else "▸"
            self.pasos.item(fila).setText(f"{fila + 1}.  {icono}  {nombre_accion(accion)}")
            self.cambiado.emit()

    def _mover(self, direccion):
        fila = self.pasos.currentRow()
        destino = fila + direccion
        pasos = self.propia["pasos"]
        if 0 <= fila < len(pasos) and 0 <= destino < len(pasos):
            pasos[fila], pasos[destino] = pasos[destino], pasos[fila]
            self._rellenar_pasos(destino)
            self.cambiado.emit()

    def _quitar_paso(self):
        fila = self.pasos.currentRow()
        if 0 <= fila < len(self.propia["pasos"]):
            del self.propia["pasos"][fila]
            self._rellenar_pasos(fila)
            self._refrescar_fila()
            self.cambiado.emit()
