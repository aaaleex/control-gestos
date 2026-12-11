"""Escenario de mentira para probar los gestos sin riesgo (tutorial, «Pruébalo»).

Dibuja lo que pasaría en el PC con cada acción, sin tocar nada de verdad:
- «musica»: un reproductor con su volumen (subir, bajar, silenciar, pausar, cambiar de canción).
- «diapositivas»: una presentación (siguiente, anterior, empezar, salir).
- «ventanas»: un escritorio con ventanas (minimizar todo, devolverlas, cambiar de ventana, scroll).
Lo que pasa también se escribe debajo (y en la descripción accesible): no depende solo de verlo.
"""
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from interfaz.componentes.animaciones import animar_valor
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import pixmap
from interfaz.idioma import nombre_accion, tr

DIAPOSITIVAS = 8
VENTANAS = 3
PASO_VOLUMEN = 8


def efecto(tipo, accion):
    """Qué cambia en el escenario con esta acción: (clave del cambio, valor) o None."""
    t = accion.get("tipo")
    if t == "pulsar_atajo":
        return {"<right>": ("diapositiva", 1), "<left>": ("diapositiva", -1), "<f5>": ("presentar", True),
                "<esc>": ("presentar", False)}.get(accion.get("valor"))
    return {"subir_volumen": ("volumen", PASO_VOLUMEN), "bajar_volumen": ("volumen", -PASO_VOLUMEN),
            "silenciar": ("silencio", None), "reproducir_pausar": ("reproducir", None),
            "siguiente_cancion": ("cancion", 1), "cancion_anterior": ("cancion", -1),
            "minimizar_ventanas": ("minimizar", True), "restaurar_ventanas": ("minimizar", False),
            "cambiar_ventana": ("ventana", 1), "scroll_arriba": ("scroll", -1), "scroll_abajo": ("scroll", 1)}.get(t)


class EscenarioSimulado(QWidget):
    cambiado = Signal(str)   # lo que acaba de pasar, en palabras

    def __init__(self, tipo="musica"):
        super().__init__()
        self.tipo = tipo
        self.volumen, self.volumen_mostrado, self.silencio = 40, 40.0, False
        self.reproduciendo, self.cancion = True, 1
        self.diapositiva, self.presentando = 1, False
        self.minimizadas, self.frente, self.scroll = False, 0, 0.0
        self.transicion = 1.0     # 0 -> 1 al cambiar de canción, diapositiva o ventana
        self.sentido = 1
        self.plegado = 0.0        # ventanas minimizadas (0 abiertas, 1 en la barra)
        self.ultimo = ""
        self.setMinimumHeight(tokens.TUTORIAL["escenario"])
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setAccessibleName(tr("Así quedaría en tu PC"))
        TEMA.registrar(self)

    def sizeHint(self):
        return QSize(420, tokens.TUTORIAL["escenario"] + 40)

    def poner_tipo(self, tipo):
        self.tipo = tipo
        self.update()

    # ---------- Acciones ----------

    def hacer(self, accion):
        """Simula una acción. Devuelve el texto de lo que ha pasado."""
        cambio = efecto(self.tipo, accion)
        if cambio is None:
            texto = tr("Haría: {accion}", accion=nombre_accion(accion))
        else:
            texto = self._aplicar(*cambio)
        self.ultimo = texto
        self.setAccessibleDescription(texto)
        self.cambiado.emit(texto)
        self.update()
        return texto

    def _aplicar(self, clave, valor):
        if clave == "volumen":
            self.silencio = False
            desde = self.volumen_mostrado
            self.volumen = max(0, min(100, self.volumen + valor))
            animar_valor(self, desde, self.volumen, "rapida", self._volumen, "salida", clave="volumen")
            return tr("Volumen {n} %", n=self.volumen)
        if clave == "silencio":
            self.silencio = not self.silencio
            return tr("Sonido silenciado") if self.silencio else tr("Sonido activado")
        if clave == "reproducir":
            self.reproduciendo = not self.reproduciendo
            return tr("Música en marcha") if self.reproduciendo else tr("Música en pausa")
        if clave == "cancion":
            self.cancion = max(1, self.cancion + valor)
            self._transicion(valor)
            return tr("Canción {n}", n=self.cancion)
        if clave == "diapositiva":
            self.diapositiva = max(1, min(DIAPOSITIVAS, self.diapositiva + valor))
            self._transicion(valor)
            return tr("Diapositiva {n} de {total}", n=self.diapositiva, total=DIAPOSITIVAS)
        if clave == "presentar":
            self.presentando = valor
            return tr("Presentación a pantalla completa") if valor else tr("Presentación cerrada")
        if clave == "minimizar":
            self.minimizadas = valor
            animar_valor(self, self.plegado, 1.0 if valor else 0.0, "normal", self._plegar, "salida", clave="plegar")
            return tr("Todas las ventanas minimizadas") if valor else tr("Ventanas de vuelta")
        if clave == "ventana":
            self.frente = (self.frente + 1) % VENTANAS
            self._transicion(1)
            return tr("Ventana {n} delante", n=self.frente + 1)
        if clave == "scroll":
            desde = self.scroll
            animar_valor(self, desde, desde + valor, "normal", self._desplazar, "salida", clave="scroll")
            return tr("La página baja") if valor > 0 else tr("La página sube")
        return ""

    def _transicion(self, sentido):
        self.sentido = 1 if sentido >= 0 else -1
        animar_valor(self, 0.0, 1.0, "normal", self._avanzar, "salida", clave="transicion")

    def _avanzar(self, valor):
        self.transicion = valor
        self.update()

    def _volumen(self, valor):
        self.volumen_mostrado = valor
        self.update()

    def _plegar(self, valor):
        self.plegado = valor
        self.update()

    def _desplazar(self, valor):
        self.scroll = valor
        self.update()

    # ---------- Pintar ----------

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        c = TEMA.c
        radio = tokens.RADIO["tarjeta"]
        p.setPen(QPen(QColor(c["borde_solido"]), 1))
        p.setBrush(QColor(c["solido2"]))
        p.drawRoundedRect(r, radio, radio)
        dentro = r.adjusted(tokens.ESPACIO["l"], tokens.ESPACIO["l"], -tokens.ESPACIO["l"], -tokens.ESPACIO["l"])
        {"musica": self._musica, "diapositivas": self._diapositivas, "ventanas": self._ventanas}.get(
            self.tipo, self._musica)(p, dentro)

    def _fuente(self, tamano, peso=QFont.Normal):
        fuente = QFont(self.font())
        fuente.setPointSizeF(tokens.TAMANO[tamano])
        fuente.setWeight(peso)
        return fuente

    def _musica(self, p, r):
        c = TEMA.c
        lado = min(r.height() * 0.62, r.width() * 0.3)
        portada = QRectF(r.left(), r.top(), lado, lado)
        desliz = (1 - self.transicion) * self.sentido * lado * 0.3
        p.setOpacity(0.35 + 0.65 * self.transicion)
        degradado = QLinearGradient(portada.topLeft(), portada.bottomRight())
        tono = QColor(TEMA.acento)
        degradado.setColorAt(0, tono.lighter(100 + (self.cancion * 23) % 60))
        degradado.setColorAt(1, tono.darker(130))
        p.setPen(Qt.NoPen)
        p.setBrush(degradado)
        p.drawRoundedRect(portada.translated(desliz, 0), tokens.RADIO["pequeno"], tokens.RADIO["pequeno"])
        icono = pixmap("music", tokens.texto_sobre(TEMA.acento), round(lado * 0.4))
        p.drawPixmap(QPointF(portada.center().x() - lado * 0.2 + desliz, portada.center().y() - lado * 0.2), icono)
        p.setOpacity(1.0)
        x = portada.right() + tokens.ESPACIO["l"]
        p.setPen(QColor(c["texto"]))
        p.setFont(self._fuente("subtitulo", QFont.DemiBold))
        p.drawText(QRectF(x, r.top(), r.right() - x, lado * 0.4), Qt.AlignLeft | Qt.AlignVCenter,
                   tr("Canción {n}", n=self.cancion))
        p.setPen(QColor(c["secundario"]))
        p.setFont(self._fuente("pequeno"))
        p.drawText(QRectF(x, r.top() + lado * 0.4, r.right() - x, lado * 0.3), Qt.AlignLeft | Qt.AlignVCenter,
                   tr("Música en marcha") if self.reproduciendo else tr("Música en pausa"))
        boton = QRectF(x, r.top() + lado * 0.72, lado * 0.32, lado * 0.32)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(TEMA.acento))
        p.drawEllipse(boton)
        icono = pixmap("pause" if self.reproduciendo else "play", tokens.texto_sobre(TEMA.acento), round(boton.width() * 0.5))
        p.drawPixmap(QPointF(boton.center().x() - boton.width() * 0.25, boton.center().y() - boton.width() * 0.25), icono)
        # Volumen
        y = r.bottom() - tokens.TUTORIAL["carril"] - tokens.ESPACIO["xs"]
        icono_vol = "volume-x" if self.silencio or self.volumen == 0 else "volume-2"
        tam = tokens.TUTORIAL["icono_tarjeta"]
        p.drawPixmap(QPointF(r.left(), y - tam / 2 + tokens.TUTORIAL["carril"] / 2), pixmap(icono_vol, c["secundario"], tam))
        carril = QRectF(r.left() + tam + tokens.ESPACIO["s"], y, r.width() - tam - 70, tokens.TUTORIAL["carril"])
        p.setBrush(QColor(c["control_apagado"]))
        p.drawRoundedRect(carril, carril.height() / 2, carril.height() / 2)
        lleno = QRectF(carril)
        lleno.setWidth(carril.width() * (0 if self.silencio else self.volumen_mostrado / 100))
        p.setBrush(QColor(TEMA.acento))
        p.drawRoundedRect(lleno, carril.height() / 2, carril.height() / 2)
        p.setPen(QColor(c["texto"]))
        p.setFont(self._fuente("pequeno", QFont.DemiBold))
        p.drawText(QRectF(carril.right() + tokens.ESPACIO["s"], y - 10, 60, carril.height() + 20),
                   Qt.AlignLeft | Qt.AlignVCenter, "—" if self.silencio else f"{self.volumen} %")

    def _diapositivas(self, p, r):
        c = TEMA.c
        alto = r.height() - (0 if self.presentando else 18)
        ancho = min(r.width(), alto * 16 / 9)
        diapo = QRectF(r.center().x() - ancho / 2, r.top(), ancho, alto)
        desliz = (1 - self.transicion) * self.sentido * ancho * 0.25
        p.setPen(QPen(QColor(c["borde_solido"]), 1))
        p.setBrush(QColor(c["camara"] if self.presentando else c["opaco_panel"]))
        p.drawRoundedRect(diapo, tokens.RADIO["pequeno"], tokens.RADIO["pequeno"])
        p.setOpacity(0.3 + 0.7 * self.transicion)
        texto = QColor(tokens.texto_sobre(c["camara"]) if self.presentando else c["texto"])
        p.setPen(texto)
        p.setFont(self._fuente("grande", QFont.Bold))
        p.drawText(diapo.translated(desliz, -diapo.height() * 0.12), Qt.AlignCenter, str(self.diapositiva))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(TEMA.acento))
        for i in range(3):
            linea = QRectF(diapo.left() + diapo.width() * 0.2 + desliz, diapo.center().y() + diapo.height() * (0.1 + i * 0.1),
                           diapo.width() * (0.6 - i * 0.15), 5)
            p.drawRoundedRect(linea, 2.5, 2.5)
        p.setOpacity(1.0)
        if not self.presentando:
            radio = 3.5
            total = DIAPOSITIVAS * radio * 4
            x0 = r.center().x() - total / 2
            for i in range(DIAPOSITIVAS):
                p.setBrush(QColor(TEMA.acento if i + 1 == self.diapositiva else c["control_apagado"]))
                p.drawEllipse(QPointF(x0 + i * radio * 4 + radio * 2, r.bottom() - radio - 2), radio, radio)

    def _ventanas(self, p, r):
        c = TEMA.c
        barra = QRectF(r.left(), r.bottom() - 22, r.width(), 22)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(c["opaco_borde"]))
        p.drawRoundedRect(barra, 6, 6)
        escritorio = QRectF(r.left(), r.top(), r.width(), r.height() - 30)
        orden = [(self.frente + 1 + i) % VENTANAS for i in range(VENTANAS)]   # la de delante, la última
        for capa, indice in enumerate(orden):
            base = QRectF(escritorio.left() + escritorio.width() * (0.04 + indice * 0.17),
                          escritorio.top() + escritorio.height() * (0.04 + indice * 0.1),
                          escritorio.width() * 0.56, escritorio.height() * 0.78)
            icono_barra = QRectF(barra.center().x() - 40 + indice * 30, barra.top() + 4, 20, 14)
            ventana = QRectF(base.left() + (icono_barra.left() - base.left()) * self.plegado,
                             base.top() + (icono_barra.top() - base.top()) * self.plegado,
                             base.width() + (icono_barra.width() - base.width()) * self.plegado,
                             base.height() + (icono_barra.height() - base.height()) * self.plegado)
            delante = capa == VENTANAS - 1
            p.setOpacity(1.0 - 0.35 * self.plegado)
            p.setPen(QPen(QColor(TEMA.acento if delante else c["borde_solido"]), 1.4 if delante else 1))
            p.setBrush(QColor(c["opaco_panel"]))
            p.drawRoundedRect(ventana, 6, 6)
            if self.plegado < 0.6:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(c["solido2"]))
                p.drawRoundedRect(QRectF(ventana.left(), ventana.top(), ventana.width(), 16), 6, 6)
                p.setPen(QColor(c["secundario"]))
                p.setFont(self._fuente("pie", QFont.DemiBold))
                p.drawText(QRectF(ventana.left() + 8, ventana.top(), ventana.width() - 8, 16),
                           Qt.AlignLeft | Qt.AlignVCenter, tr("Ventana {n}", n=indice + 1))
                p.setClipRect(ventana.adjusted(6, 20, -6, -6))
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(c["control_apagado"]))
                for i in range(-2, 9):
                    y = ventana.top() + 24 + (i - (self.scroll if delante else 0) * 3) * 12
                    p.drawRoundedRect(QRectF(ventana.left() + 10, y, ventana.width() * (0.7 - (i % 3) * 0.12), 5), 2.5, 2.5)
                p.setClipping(False)
        p.setOpacity(1.0)
