"""Pantalla Gestos: tarjetas de gestos con buscador, filtros por categoría y arrastrar para
reordenar; a la derecha, el detalle del gesto elegido.

Todo cambio se aplica al momento (el detector lee la misma configuración) y se avisa con
`cambiado` para que la aplicación lo guarde. Mantiene las señales y funciones de la
página anterior (main.py las usa).
"""
import copy
import json
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QFileDialog, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                               QScrollArea, QVBoxLayout, QWidget)

from nucleo import acciones
from nucleo import intercambio
from nucleo.config import nuevo_id, registrar_nombres
from interfaz.componentes.animaciones import escalonar
from interfaz.componentes.controles import Boton, Deslizador, Interruptor, Segmentado
from interfaz.componentes.panel import Panel
from interfaz.componentes.tarjeta_gesto import TarjetaGesto
from interfaz.editor_accion import EditorAccion
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import icono, icono_de_gesto, pixmap
from servicios import lista_gestos as lg
from interfaz.idioma import nombre_gesto, tr

MANOS = [("cualquiera", "Cualquiera"), ("izquierda", "Izquierda"), ("derecha", "Derecha"), ("ambas", "Las dos")]
ANCHO_DETALLE = 340
ANCHO_TARJETA = 240
TAMANO_MAXIMO_IMPORTAR = 5 * 1024 * 1024  # 5 MB: un archivo de gestos normal ocupa KB


def campo(titulo, control, ayuda=""):
    """Bloque del detalle: título pequeño, control y (opcional) una ayuda."""
    w = QWidget()
    capa = QVBoxLayout(w)
    capa.setContentsMargins(0, 2, 0, 2)
    capa.setSpacing(5)
    capa.addWidget(QLabel(titulo, objectName="nombre_fila"))
    capa.addWidget(control)
    if ayuda:
        texto = QLabel(ayuda, objectName="tenue")
        texto.setWordWrap(True)
        capa.addWidget(texto)
    return w


class PantallaGestos(QWidget):
    cambiado = Signal()            # algo ha cambiado: hay que guardar
    probar_accion = Signal(dict)   # ejecutar ahora la acción del gesto
    pedir_regrabar = Signal(dict)  # abrir el asistente para regrabar este gesto
    pausar_atajos = Signal(bool)   # mientras se capturan teclas para una acción
    pedir_nuevo = Signal()         # ir a «Crear gesto»

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.gesto = None      # gesto elegido
        self.tarjetas = {}     # id -> TarjetaGesto
        self.categorias = []
        self.columnas = 0
        TEMA.registrar(self)

        capa = QVBoxLayout(self)
        capa.setContentsMargins(28, 6, 24, 20)
        capa.setSpacing(8)

        cabecera = QHBoxLayout()
        textos = QVBoxLayout()
        textos.setSpacing(0)
        textos.addWidget(QLabel(tr("Gestos"), objectName="titulo_pagina"))
        self.subtitulo = QLabel(objectName="subtitulo_pagina")
        textos.addWidget(self.subtitulo)
        cabecera.addLayout(textos, stretch=1)
        importar = Boton("", "download", "boton_icono", ayuda=tr("Importar gestos de un archivo"))
        exportar = Boton("", "upload", "boton_icono", ayuda=tr("Exportar mis gestos a un archivo"))
        importar.clicked.connect(self._importar)
        exportar.clicked.connect(self._exportar)
        nuevo = Boton(tr("Nuevo gesto"), "plus", "boton_principal")
        nuevo.clicked.connect(self.pedir_nuevo)
        for b in (importar, exportar, nuevo):
            cabecera.addWidget(b, alignment=Qt.AlignVCenter)
        capa.addLayout(cabecera)

        filtros = QHBoxLayout()
        filtros.setSpacing(10)
        self.buscador = QLineEdit(objectName="buscador", placeholderText=tr("Buscar gesto o acción…"))
        self.buscador.setClearButtonEnabled(True)
        self.buscador.setFixedWidth(260)
        self.accion_buscar = self.buscador.addAction(icono("search", TEMA.c["tenue"], 16), QLineEdit.LeadingPosition)
        filtros.addWidget(self.buscador)
        self.filtro = Segmentado([], nombre_accesible=tr("Categoría"))
        filtros.addWidget(self.filtro, stretch=1)
        capa.addLayout(filtros)

        cuerpo = QHBoxLayout()
        cuerpo.setSpacing(6)
        capa.addLayout(cuerpo, stretch=1)

        # --- Tarjetas ---
        self.desplazable = QScrollArea(widgetResizable=True)
        self.desplazable.setFrameShape(QScrollArea.NoFrame)
        self.contenido = QWidget()
        self.rejilla = QGridLayout(self.contenido)
        self.rejilla.setContentsMargins(0, 0, 4, 0)
        self.rejilla.setSpacing(2)
        self.rejilla.setAlignment(Qt.AlignTop)
        self.desplazable.setWidget(self.contenido)
        self.vacio = QLabel(tr("Ningún gesto coincide con la búsqueda."), objectName="secundario", alignment=Qt.AlignCenter)
        self.vacio.hide()
        izquierda = QVBoxLayout()
        izquierda.addWidget(self.vacio)
        izquierda.addWidget(self.desplazable, stretch=1)
        cuerpo.addLayout(izquierda, stretch=1)

        # --- Detalle ---
        cuerpo.addWidget(self._crear_detalle())

        self.buscador.textChanged.connect(lambda: self.rellenar(animar=False))
        self.filtro.cambiado.connect(lambda _: self.rellenar())
        self._poner_categorias()
        self.rellenar(animar=False)

    def aplicar_tema(self):
        self.accion_buscar.setIcon(icono("search", TEMA.c["tenue"], 16))
        if self.gesto:
            self.icono_detalle.setPixmap(pixmap(icono_de_gesto(self.gesto), TEMA.acento, 30))

    # ---------- Detalle ----------

    def _crear_detalle(self):
        self.detalle = Panel(radio=tokens.RADIO["panel"])
        self.detalle.setFixedWidth(ANCHO_DETALLE)
        exterior = QVBoxLayout(self.detalle)
        exterior.setContentsMargins(6, 8, 6, 8)
        desplazable = QScrollArea(widgetResizable=True)
        desplazable.setFrameShape(QScrollArea.NoFrame)
        contenido = QWidget()
        desplazable.setWidget(contenido)
        exterior.addWidget(desplazable)
        capa = QVBoxLayout(contenido)
        capa.setContentsMargins(14, 8, 14, 8)
        capa.setSpacing(10)

        cabeza = QHBoxLayout()
        self.icono_detalle = QLabel()
        self.icono_detalle.setFixedSize(52, 52)
        self.icono_detalle.setAlignment(Qt.AlignCenter)
        cabeza.addWidget(self.icono_detalle)
        textos = QVBoxLayout()
        textos.setSpacing(0)
        self.titulo = QLabel(objectName="titulo_seccion")
        self.titulo.setWordWrap(True)
        self.subtitulo_detalle = QLabel(objectName="secundario")
        self.subtitulo_detalle.setWordWrap(True)
        textos.addWidget(self.titulo)
        textos.addWidget(self.subtitulo_detalle)
        cabeza.addLayout(textos, stretch=1)
        capa.addLayout(cabeza)

        self.nombre = QLineEdit()
        self.nombre.setMaxLength(40)
        self.bloque_nombre = campo(tr("Nombre"), self.nombre)
        capa.addWidget(self.bloque_nombre)
        self.mano = Segmentado([tr(t) for _, t in MANOS], nombre_accesible=tr("Mano"))
        capa.addWidget(campo(tr("Mano"), self.mano))
        self.editor_accion = EditorAccion()
        capa.addWidget(campo(tr("Acción"), self.editor_accion))
        self.sensibilidad = Deslizador(0.1, 0.9, 0.05, "{:.0%}", nombre_accesible=tr("Sensibilidad"))
        capa.addWidget(campo(tr("Sensibilidad"), self.sensibilidad, tr("Más alta: se reconoce antes, pero se confunde más.")))
        self.tiempo = Deslizador(0.0, 3.0, 0.05, "{:.2f} s", nombre_accesible=tr("Tiempo mantenido"))
        self.bloque_tiempo = campo(tr("Tiempo mantenido"), self.tiempo, " ")
        capa.addWidget(self.bloque_tiempo)
        self.pausa = Deslizador(0.0, 5.0, 0.1, "{:.1f} s", nombre_accesible=tr("Pausa después"))
        capa.addWidget(campo(tr("Pausa después"), self.pausa,
                             tr("Tiempo sin reconocer ningún gesto después de este: evita dispararlo dos veces.")))
        self.repetir = Interruptor(nombre_accesible=tr("Repetir mientras se mantiene"))
        self.fila_repetir = QWidget()
        fila = QHBoxLayout(self.fila_repetir)
        fila.setContentsMargins(0, 0, 0, 0)
        fila.addWidget(QLabel(tr("Repetir mientras se mantiene"), objectName="nombre_fila"), stretch=1)
        fila.addWidget(self.repetir)
        capa.addWidget(self.fila_repetir)

        self.aviso = QLabel(objectName="aviso")
        self.aviso.setWordWrap(True)
        capa.addWidget(self.aviso)
        capa.addStretch(1)

        self.boton_probar = Boton(tr("Probar la acción"), "play")
        capa.addWidget(self.boton_probar)
        botones = QHBoxLayout()
        self.boton_regrabar = Boton(tr("Regrabar"), "refresh-cw")
        self.boton_duplicar = Boton(tr("Duplicar"), "copy")
        self.boton_borrar = Boton(tr("Borrar"), "trash-2", "boton_peligro")
        for b in (self.boton_regrabar, self.boton_duplicar, self.boton_borrar):
            botones.addWidget(b)
        capa.addLayout(botones)

        self.vacio_detalle = QLabel(tr("Elige un gesto para ver y cambiar sus ajustes."), objectName="secundario")
        self.vacio_detalle.setWordWrap(True)
        self.vacio_detalle.setAlignment(Qt.AlignCenter)
        exterior.insertWidget(0, self.vacio_detalle)
        self.contenido_detalle = desplazable

        self.nombre.textEdited.connect(self._al_renombrar)
        self.boton_regrabar.clicked.connect(lambda: self.gesto and self.pedir_regrabar.emit(self.gesto))
        self.boton_duplicar.clicked.connect(self._duplicar)
        self.boton_borrar.clicked.connect(self._borrar)
        self.mano.cambiado.connect(self._al_cambiar_mano)
        self.editor_accion.cambiado.connect(self._al_cambiar_accion)
        self.editor_accion.pausar_atajos.connect(self.pausar_atajos)
        self.sensibilidad.cambiado.connect(lambda v: self._poner("sensibilidad", v))
        self.tiempo.cambiado.connect(lambda v: self._poner("tiempo_mantenido", v))
        self.pausa.cambiado.connect(lambda v: self._poner("pausa", v))
        self.repetir.toggled.connect(lambda si: self._poner("repetir", si))
        self.boton_probar.clicked.connect(lambda: self.gesto and self.probar_accion.emit(self.gesto["accion"]))
        return self.detalle

    def _cargar_detalle(self):
        g = self.gesto
        self.vacio_detalle.setVisible(g is None)
        self.contenido_detalle.setVisible(g is not None)
        if g is None:
            return
        self.nombre.blockSignals(True)
        self.repetir.blockSignals(True)
        self.icono_detalle.setPixmap(pixmap(icono_de_gesto(g), TEMA.acento, 30))
        self.titulo.setText(nombre_gesto(g))
        origen = "Personalizado" if g.get("personalizado") else ("Predefinido" if g["predefinido"] else "Creado por ti")
        self.subtitulo_detalle.setText(f"{tr(lg.TIPOS[g['tipo']])}: {lg.descripcion(g, tr)} · {tr(origen)}")
        self.nombre.setText(g["nombre"])
        self.bloque_nombre.setVisible(not g["predefinido"])
        self.boton_regrabar.setVisible(bool(g.get("personalizado")))
        self.boton_borrar.setVisible(not g["predefinido"])
        claves = [m for m, _ in MANOS]
        self.mano.poner(claves.index(g["mano"]) if g["mano"] in claves else 0, animar=False)
        # Un movimiento no se puede "mantener", así que no admite acciones delicadas
        self.editor_accion.poner(g["accion"], permitir_delicadas=g["tipo"] != "movimiento")
        self.sensibilidad.poner(g["sensibilidad"])
        self.tiempo.poner(g["tiempo_mantenido"])
        self.pausa.poner(g["pausa"])
        self.repetir.setChecked(g["repetir"])
        self.bloque_tiempo.setVisible(g["tipo"] != "movimiento")
        titulo_tiempo, ayuda_tiempo = self.bloque_tiempo.findChildren(QLabel, options=Qt.FindDirectChildrenOnly)
        if g["tipo"] == "secuencia":
            titulo_tiempo.setText(tr("Mantener cada pose"))
            ayuda_tiempo.setText(tr("Cuánto hay que mantener cada una de las dos poses para que cuente."))
        else:
            titulo_tiempo.setText(tr("Tiempo mantenido"))
            ayuda_tiempo.setText(tr("Cuánto hay que mantener la pose antes de que se ejecute la acción."))
        self.fila_repetir.setVisible(g["tipo"] == "pose")
        self.nombre.blockSignals(False)
        self.repetir.blockSignals(False)
        self._actualizar_aviso()

    def _actualizar_aviso(self):
        avisos = []
        if self.gesto.get("metodo_antiguo"):
            avisos.append(tr("⚠ Grabado con el método antiguo: solo seguía el recorrido, no la forma de la "
                             "mano, y se activaba con cualquier postura. Pulsa «Regrabar» para poder usarlo."))
        if self.gesto.get("revisar"):
            avisos.append(tr("⚠ Este gesto se importó: revisa la acción antes de activarlo."))
        if acciones.es_delicada(self.gesto["accion"]):
            extra = self.config["deteccion"]["extra_delicadas"]
            avisos.append(tr("Acción delicada: hay que mantener el gesto {s} s más.", s=f"{extra:.1f}"))
        self.aviso.setText(tr("\n").join(avisos))
        self.aviso.setVisible(bool(avisos))

    # ---------- Cambios ----------

    def _al_cambiar_mano(self, indice):
        """Cambia la mano del gesto si se puede; si no, se queda como estaba y dice por qué."""
        if self.gesto is None:
            return
        mano = MANOS[indice][0]
        motivo = lg.mano_no_permitida(self.gesto, mano)
        if motivo:
            claves = [m for m, _ in MANOS]
            actual = self.gesto["mano"]
            QTimer.singleShot(0, lambda: self.mano.poner(claves.index(actual) if actual in claves else 0))
            self.aviso.setText("⚠ " + tr(motivo))
            self.aviso.setVisible(True)
            return
        self._poner("mano", mano)
        self._actualizar_aviso()

    def _poner(self, clave, valor):
        if self.gesto is None:
            return
        self.gesto[clave] = valor
        self._refrescar_tarjeta(self.gesto)
        self.cambiado.emit()

    def _al_cambiar_accion(self, accion):
        if self.gesto is None:
            return
        self.gesto["accion"] = accion
        self._actualizar_aviso()
        self._refrescar_tarjeta(self.gesto)
        self.cambiado.emit()

    def _al_interruptor(self, gesto_id, activo):
        g = self._buscar(gesto_id)
        if g is None:
            return
        if activo and g.get("metodo_antiguo"):
            # No se puede activar hasta regrabarlo: se deja apagado y se enseña por qué
            g["activo"] = False
            self._refrescar_tarjeta(g)
            # (después: seleccionar rehace las tarjetas, y esta aún está atendiendo el clic)
            QTimer.singleShot(0, lambda: self.seleccionar(g["id"]))
            return
        if activo and g.get("revisar") and not self._confirmar_importado(g):
            g["activo"] = False
            self._refrescar_tarjeta(g)
            QTimer.singleShot(0, lambda: self.seleccionar(g["id"]))   # que vea la acción a la derecha
            return
        g["activo"] = activo
        if activo:
            g["revisar"] = False  # al activarlo (y confirmarlo), el usuario da la acción por revisada
        self._refrescar_tarjeta(g)
        if g is self.gesto:
            self._actualizar_aviso()
        self._actualizar_subtitulo()
        self.cambiado.emit()

    def _confirmar_importado(self, g):
        """Un gesto importado que abre o ejecuta cosas: se enseña lo que hará de verdad (el valor
        real de cada paso, no el nombre que trae el archivo) y se pide confirmarlo."""
        if not acciones.necesita_revision(g["accion"]):
            return True
        lineas = "\n".join(f"• {linea}" for linea in acciones.detalle_para_revisar(g["accion"]))
        texto = tr("«{nombre}» viene de un archivo importado y al hacerlo ejecutará:\n\n{lineas}\n\n"
                   "Actívalo solo si te fías de quien te lo pasó. ¿Activarlo?", nombre=g["nombre"], lineas=lineas)
        caja = QMessageBox(QMessageBox.Warning, tr("Revisar la acción"), texto, parent=self)
        activar = caja.addButton(tr("Activar"), QMessageBox.AcceptRole)
        caja.addButton(tr("Cancelar"), QMessageBox.RejectRole)
        caja.setDefaultButton(caja.buttons()[-1])   # por defecto, no
        caja.exec()
        return caja.clickedButton() is activar

    def _al_soltar(self, origen, destino):
        if lg.mover(self.config["gestos"], origen, destino):
            self.cambiado.emit()
            self.rellenar(animar=False)

    def _refrescar_tarjeta(self, g):
        tarjeta = self.tarjetas.get(g["id"])
        if tarjeta:
            tarjeta.refrescar(g)

    def _al_renombrar(self, texto):
        texto = texto.strip()
        if not texto or self.gesto is None:
            return
        self.gesto["nombre"] = texto
        self.titulo.setText(texto)
        registrar_nombres(self.config)  # las secuencias que usan esta pose muestran el nombre nuevo
        self._refrescar_tarjeta(self.gesto)
        self.cambiado.emit()

    def _duplicar(self):
        if self.gesto is None:
            return
        copia = copy.deepcopy(self.gesto)
        copia["nombre"] = f"{self.gesto['nombre']} (copia)"
        copia["id"] = nuevo_id(self.config, copia["nombre"])
        copia.update(predefinido=False, activo=False)
        if copia.get("personalizado") and copia["tipo"] == "pose":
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
        texto = tr("¿Borrar el gesto «{nombre}»? No se puede deshacer.", nombre=g["nombre"])
        if usan:
            texto += "\n\nTambién se borrarán las secuencias que lo usan: " + ", ".join(usan)
        if QMessageBox.question(self, tr("Borrar gesto"), texto) != QMessageBox.Yes:
            return
        self.config["gestos"][:] = [s for s in self.config["gestos"]
                                    if s is not g and clave not in (s.get("desde"), s.get("hasta"))]
        registrar_nombres(self.config)
        self.gesto = None
        self.cambiado.emit()
        self._poner_categorias()
        self.rellenar()

    # ---------- Exportar / importar ----------

    def _exportar(self):
        propios = [g for g in self.config["gestos"] if not g["predefinido"]]
        if not propios:
            QMessageBox.information(self, tr("Exportar"), tr("Todavía no has creado ni duplicado ningún gesto."))
            return
        ruta, _ = QFileDialog.getSaveFileName(self, tr("Exportar mis gestos"),
                                              str(Path.home() / "mis_gestos.json"), "Gestos (*.json)")
        if not ruta:
            return
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(intercambio.exportar(propios, self.config["acciones_propias"]), f, ensure_ascii=False)
        QMessageBox.information(self, tr("Exportar"), tr("Exportados {n} gestos.", n=len(propios)))

    def _importar(self):
        ruta, _ = QFileDialog.getOpenFileName(self, tr("Importar gestos"), str(Path.home()), "Gestos (*.json)")
        if not ruta:
            return
        try:
            if Path(ruta).stat().st_size > TAMANO_MAXIMO_IMPORTAR:
                raise intercambio.ErrorImportar("El archivo es demasiado grande.")
            with open(ruta, encoding="utf-8") as f:
                datos = json.load(f)
            importados, descartados = intercambio.importar(datos, self.config)
        except (OSError, ValueError, intercambio.ErrorImportar) as error:
            QMessageBox.warning(self, tr("Importar"), tr("No se ha podido importar: {error}", error=error))
            return
        registrar_nombres(self.config)
        texto = tr("Importados {n} gestos. Llegan desactivados.", n=len(importados))
        if any(g["revisar"] for g in importados):
            texto += "\n\n" + tr("Algunos abren programas, carpetas o webs, o pulsan atajos: están marcados "
                                   "con ⚠. Revisa su acción antes de activarlos (filtro «Por revisar»).")
        if descartados:
            texto += "\n\n" + tr("{n} gestos no eran válidos y se han descartado.", n=descartados)
        QMessageBox.information(self, tr("Importar"), texto)
        self.cambiado.emit()
        self._poner_categorias()
        if importados:
            self.seleccionar(importados[0]["id"])

    # ---------- Lo que usa la aplicación ----------

    def refrescar_textos(self):
        """Algo externo ha cambiado (p. ej. el nombre de una acción propia): repintar textos."""
        for g in self.config["gestos"]:
            self._refrescar_tarjeta(g)
        if self.gesto:
            self._cargar_detalle()

    def recolorear(self):
        """(Compatibilidad) El color lo aplica el tema a todos los componentes."""

    def seleccionar(self, gesto_id):
        """Muestra el gesto indicado (quitando filtros que lo oculten)."""
        self._poner_categorias()
        self.buscador.blockSignals(True)
        self.buscador.clear()
        self.buscador.blockSignals(False)
        self.filtro.poner(0, animar=False)
        self.gesto = self._buscar(gesto_id)
        self.rellenar(animar=False)
        tarjeta = self.tarjetas.get(gesto_id)
        if tarjeta:
            QTimer.singleShot(0, lambda: self.desplazable.ensureWidgetVisible(tarjeta))

    # ---------- Tarjetas ----------

    def _buscar(self, gesto_id):
        return next((g for g in self.config["gestos"] if g["id"] == gesto_id), None)

    def _poner_categorias(self):
        """Los filtros (con «Por revisar» solo si hace falta)."""
        nuevas = lg.categorias_visibles(self.config["gestos"])
        if nuevas == self.categorias:
            return
        actual = self.categorias[self.filtro.indice][0] if self.categorias else "todos"
        self.categorias = nuevas
        self.filtro.opciones = [tr(t) for _, t in nuevas]
        claves = [c for c, _ in nuevas]
        self.filtro.indice = -1
        self.filtro.poner(claves.index(actual) if actual in claves else 0, animar=False)
        self.filtro.updateGeometry()
        self.filtro.update()

    def _actualizar_subtitulo(self):
        total = len(self.config["gestos"])
        activos = sum(1 for g in self.config["gestos"] if g["activo"])
        self.subtitulo.setText(tr("{total} gestos · {activos} activos · arrastra ⠿ para cambiar el orden", total=total, activos=activos))

    def rellenar(self, animar=True):
        """Vuelve a construir las tarjetas según el buscador y el filtro."""
        categoria = self.categorias[self.filtro.indice][0] if self.categorias else "todos"
        texto = self.buscador.text()
        visibles = lg.filtrar(self.config["gestos"], texto, categoria)
        for tarjeta in self.tarjetas.values():
            tarjeta.deleteLater()
        self.tarjetas = {}
        arrastrable = categoria == "todos" and not texto.strip()
        for g in visibles:
            t = TarjetaGesto(g)
            t.poner_arrastrable(arrastrable)
            t.elegida.connect(self._elegir)
            t.interruptor_cambiado.connect(self._al_interruptor)
            t.soltada_encima.connect(self._al_soltar)
            self.tarjetas[g["id"]] = t
        self.columnas = 0
        self._colocar()
        self._ordenar_tabulacion()
        self.vacio.setVisible(not visibles)
        if self.gesto is None or self.gesto["id"] not in self.tarjetas:
            self.gesto = visibles[0] if visibles else None
        self._marcar()
        self._cargar_detalle()
        self._actualizar_subtitulo()
        if animar:
            escalonar(list(self.tarjetas.values()))

    def _ordenar_tabulacion(self):
        """Tab: filtros, la lista (cada tarjeta y su interruptor) y luego el detalle. Las
        tarjetas se crean después que el detalle: sin esto, irían al final."""
        cadena = [self.filtro]
        for tarjeta in self.tarjetas.values():
            cadena += [tarjeta, tarjeta.interruptor]
        cadena.append(self.mano)
        for antes, despues in zip(cadena, cadena[1:]):
            QWidget.setTabOrder(antes, despues)

    def _colocar(self):
        """Reparte las tarjetas en tantas columnas como quepan."""
        ancho = self.desplazable.viewport().width() or 600
        columnas = max(1, ancho // ANCHO_TARJETA)
        if columnas == self.columnas:
            return
        self.columnas = columnas
        for i, tarjeta in enumerate(self.tarjetas.values()):
            self.rejilla.addWidget(tarjeta, i // columnas, i % columnas)
        for c in range(4):
            self.rejilla.setColumnStretch(c, 1 if c < columnas else 0)

    def _elegir(self, gesto_id):
        self.gesto = self._buscar(gesto_id)
        self._marcar()
        self._cargar_detalle()

    def _marcar(self):
        for gesto_id, tarjeta in self.tarjetas.items():
            tarjeta.seleccionada = self.gesto is not None and gesto_id == self.gesto["id"]
            tarjeta.update()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        QTimer.singleShot(0, self._colocar)
