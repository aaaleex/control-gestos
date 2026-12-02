"""Pantalla Estadísticas: qué gestos usas más, a qué horas, aciertos y fallos y la práctica.
Todo se guarda solo en tu PC (datos/estadisticas.json) y se puede borrar aquí."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QMessageBox, QScrollArea, QVBoxLayout, QWidget

from interfaz.componentes.animaciones import escalonar
from interfaz.componentes.controles import Boton
from interfaz.componentes.grafico import BarrasHorizontales, BarrasVerticales
from interfaz.componentes.panel import panel_con_capa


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
        textos.addWidget(QLabel("Estadísticas", objectName="titulo_pagina"))
        textos.addWidget(QLabel("Solo en tu PC: nada sale de aquí.", objectName="subtitulo_pagina"))
        cabecera.addLayout(textos, stretch=1)
        borrar = Boton("Borrar", "trash-2", "boton_peligro")
        borrar.clicked.connect(self._borrar)
        cabecera.addWidget(borrar, alignment=Qt.AlignVCenter)
        capa.addLayout(cabecera)
        capa.addSpacing(8)

        fichas = QHBoxLayout()
        fichas.setSpacing(4)
        self.f_hoy = ficha("Hoy")
        self.f_total = ficha("En total")
        self.f_aciertos = ficha("Aciertos")
        self.f_hora = ficha("Tu hora")
        for f in (self.f_hoy, self.f_total, self.f_aciertos, self.f_hora):
            fichas.addWidget(f[0], stretch=1)
        capa.addLayout(fichas)

        rejilla = QGridLayout()
        rejilla.setSpacing(4)
        self.p_usados, c = panel_con_capa(titulo="Los que más usas")
        self.usados = BarrasHorizontales()
        c.addWidget(self.usados)
        c.addWidget(QLabel("En rojo, las veces que deshiciste la acción enseguida (fallos).", objectName="tenue"))
        c.addStretch(1)
        self.p_horas, c = panel_con_capa(titulo="A qué horas")
        self.horas = BarrasVerticales(cada=3, alto=160)
        c.addWidget(self.horas)
        self.p_dias, c = panel_con_capa(titulo="Últimas dos semanas")
        self.dias = BarrasVerticales(cada=2, alto=140)
        c.addWidget(self.dias)
        self.p_practica, c = panel_con_capa(titulo="Práctica")
        self.texto_practica = QLabel(objectName="secundario")
        self.texto_practica.setWordWrap(True)
        c.addWidget(self.texto_practica)
        c.addStretch(1)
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

    def showEvent(self, ev):
        super().showEvent(ev)
        self.actualizar()
        escalonar(self.paneles)

    def actualizar(self, animar=True):
        e = self.e
        self.f_hoy[1].setText(str(e.hoy()))
        self.f_hoy[2].setText("gestos hoy")
        self.f_total[1].setText(str(e.total()))
        self.f_total[2].setText("gestos usados")
        tasa = e.tasa_aciertos()
        self.f_aciertos[1].setText("—" if tasa is None else f"{tasa:.0%}")
        self.f_aciertos[2].setText("no se deshicieron")
        hora = e.hora_favorita()
        self.f_hora[1].setText("—" if hora is None else f"{hora:02d}:00")
        self.f_hora[2].setText("cuando más los usas")
        self.usados.poner(e.mas_usados(8), animar)
        self.horas.poner([(f"{h}h", n) for h, n in enumerate(e.por_hora())], animar)
        self.dias.poner(e.ultimos_dias(14), animar)
        p = e.datos["practica"]
        jugadas = p["aciertos"] + p["fallos"]
        self.texto_practica.setText(
            "Aún no has practicado. Prueba en «Práctica»: te propone tus gestos y te da puntos." if not jugadas else
            f"{p['aciertos']} aciertos y {p['fallos']} fallos ({p['aciertos'] / jugadas:.0%} de acierto). "
            f"Mejor racha: {p['mejor_racha']} 🔥")

    def _borrar(self):
        if QMessageBox.question(self, "Borrar estadísticas",
                                "¿Borrar todas las estadísticas? No se puede deshacer.") == QMessageBox.Yes:
            self.e.borrar()
            self.borradas.emit()
            self.actualizar()
