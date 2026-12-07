"""Pantalla Estadísticas: qué gestos usas más, a qué horas, aciertos y fallos y la práctica.
Todo se guarda solo en tu PC (datos/estadisticas.json) y se puede borrar aquí."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QMessageBox, QScrollArea, QVBoxLayout, QWidget

from interfaz.componentes.animaciones import escalonar
from interfaz.componentes.controles import Boton
from interfaz.componentes.grafico import BarrasHorizontales, BarrasVerticales
from interfaz.componentes.panel import TituloTarjeta, panel_con_capa
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import pixmap
from interfaz.idioma import tr, trn


def ayuda_hora(hora, _etiqueta, valor):
    """Ayuda de una columna de «A qué horas»: la franja y el total exacto."""
    return tr("De {desde}:00 a {hasta}:00", desde=f"{hora:02d}", hasta=f"{(hora + 1) % 24:02d}") + " · " + trn(
        "1 gesto", "{n} gestos", valor)


def ayuda_dia(_indice, etiqueta, valor):
    """Ayuda de una columna de «Últimas dos semanas»: el día y el total exacto."""
    return f"{etiqueta} · " + trn("1 gesto", "{n} gestos", valor)


def ficha(titulo):
    """Panel pequeño con un número grande."""
    panel, capa = panel_con_capa(titulo=titulo, espacio=2)
    valor = QLabel("—", objectName="gesto_grande")
    detalle = QLabel(objectName="secundario")
    capa.addWidget(valor)
    capa.addWidget(detalle)
    return panel, valor, detalle


class PantallaEstadisticas(QWidget):
    borradas = Signal()
    pedir_practica = Signal()   # ir a la pantalla Práctica

    def __init__(self, estadisticas):
        super().__init__()
        self.e = estadisticas
        desplazable = QScrollArea(widgetResizable=True)
        desplazable.setFrameShape(QScrollArea.NoFrame)
        contenido = QWidget()
        desplazable.setWidget(contenido)
        exterior = QVBoxLayout(self)
        exterior.setContentsMargins(0, 0, 0, 0)
        exterior.addWidget(desplazable)
        capa = QVBoxLayout(contenido)
        capa.setContentsMargins(28, 6, 24, 24)
        capa.setSpacing(4)
        cabecera = QHBoxLayout()
        textos = QVBoxLayout()
        textos.setSpacing(0)
        textos.addWidget(QLabel(tr("Estadísticas"), objectName="titulo_pagina"))
        textos.addWidget(QLabel(tr("Solo en tu PC: nada sale de aquí."), objectName="subtitulo_pagina"))
        cabecera.addLayout(textos, stretch=1)
        borrar = Boton(tr("Borrar"), "trash-2", "boton_peligro")
        borrar.clicked.connect(self._borrar)
        cabecera.addWidget(borrar, alignment=Qt.AlignVCenter)
        capa.addLayout(cabecera)
        capa.addSpacing(8)

        fichas = QHBoxLayout()
        fichas.setSpacing(4)
        self.f_hoy = ficha(tr("Hoy"))
        self.f_total = ficha(tr("En total"))
        self.f_aciertos = ficha(tr("Aciertos"))
        self.f_hora = ficha(tr("Tu hora"))
        for f in (self.f_hoy, self.f_total, self.f_aciertos, self.f_hora):
            fichas.addWidget(f[0], stretch=1)
        capa.addLayout(fichas)

        rejilla = QGridLayout()
        rejilla.setSpacing(4)
        self.p_usados, c = panel_con_capa(titulo=tr("Los que más usas"))
        self.usados = BarrasHorizontales()
        c.addWidget(self.usados)
        # La leyenda solo tiene sentido con barras
        self.leyenda_usados = QLabel(tr("En rojo, las veces que deshiciste la acción enseguida (fallos)."),
                                     objectName="tenue", wordWrap=True)
        c.addWidget(self.leyenda_usados)
        c.addStretch(1)
        self.p_horas, c = panel_con_capa(titulo=tr("A qué horas"))
        self.horas = BarrasVerticales(cada=3, alto=160, ayuda=ayuda_hora)
        c.addWidget(self.horas)
        self.p_dias, c = panel_con_capa(titulo=tr("Últimas dos semanas"))
        self.dias = BarrasVerticales(cada=2, alto=140, ayuda=ayuda_dia)
        c.addWidget(self.dias)
        # Práctica: banner con su icono y un botón que lleva a la pantalla
        self.p_practica, c = panel_con_capa()
        banner = QHBoxLayout()
        banner.setSpacing(tokens.ESPACIO["l"])
        self.icono_practica = QLabel()
        self.icono_practica.setFixedSize(40, 40)
        self.icono_practica.setAlignment(Qt.AlignCenter)
        banner.addWidget(self.icono_practica)
        textos = QVBoxLayout()
        textos.setSpacing(2)
        textos.addWidget(TituloTarjeta(tr("Práctica")))
        self.texto_practica = QLabel(objectName="secundario")
        self.texto_practica.setWordWrap(True)
        textos.addWidget(self.texto_practica)
        banner.addLayout(textos, stretch=1)
        practicar = Boton(tr("Practicar ahora"), "arrow-right")
        practicar.poner_icono_a_la_derecha()
        practicar.clicked.connect(self.pedir_practica)
        banner.addWidget(practicar, alignment=Qt.AlignVCenter)
        c.addLayout(banner)
        TEMA.registrar(self)
        rejilla.addWidget(self.p_usados, 0, 0, 2, 1)
        rejilla.addWidget(self.p_horas, 0, 1)
        rejilla.addWidget(self.p_dias, 1, 1)
        rejilla.addWidget(self.p_practica, 2, 0, 1, 2)
        rejilla.setColumnStretch(0, 1)
        rejilla.setColumnStretch(1, 1)
        capa.addLayout(rejilla)
        capa.addStretch(1)
        self.paneles = [f[0] for f in (self.f_hoy, self.f_total, self.f_aciertos, self.f_hora)] + [
            self.p_usados, self.p_horas, self.p_dias, self.p_practica]
        self.aplicar_tema()

    def aplicar_tema(self):
        self.icono_practica.setPixmap(pixmap("target", TEMA.acento, 24))

    def showEvent(self, ev):
        super().showEvent(ev)
        self.actualizar()
        escalonar(self.paneles)

    def actualizar(self, animar=True):
        e = self.e
        self.f_hoy[1].setText(str(e.hoy()))
        self.f_hoy[2].setText(tr("gestos hoy"))
        self.f_total[1].setText(str(e.total()))
        self.f_total[2].setText(tr("gestos usados"))
        tasa = e.tasa_aciertos()
        self.f_aciertos[1].setText("—" if tasa is None else f"{tasa:.0%}")
        self.f_aciertos[2].setText(tr("no se deshicieron"))
        hora = e.hora_favorita()
        self.f_hora[1].setText("—" if hora is None else f"{hora:02d}:00")
        self.f_hora[2].setText(tr("cuando más los usas"))
        usados = e.mas_usados(8)
        self.usados.poner([(tr(n), u, f) for n, u, f in usados], animar)
        self.leyenda_usados.setVisible(bool(usados))
        self.horas.poner([(f"{h}h", n) for h, n in enumerate(e.por_hora())], animar)
        self.dias.poner(e.ultimos_dias(14), animar)
        p = e.datos["practica"]
        jugadas = p["aciertos"] + p["fallos"]
        self.texto_practica.setText(
            tr("Aún no has practicado. Prueba en «Práctica»: te propone tus gestos y te da puntos.") if not jugadas else
            tr("{a} aciertos y {f} fallos ({p} de acierto). Mejor racha: {r} 🔥", a=p["aciertos"], f=p["fallos"],
               p=f"{p['aciertos'] / jugadas:.0%}", r=p["mejor_racha"]))

    def _borrar(self):
        if QMessageBox.question(self, tr("Borrar estadísticas"),
                                tr("¿Borrar todas las estadísticas? No se puede deshacer.")) == QMessageBox.Yes:
            self.e.borrar()
            self.borradas.emit()
            self.actualizar()
