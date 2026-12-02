"""Controles pequeños reutilizables: captura de atajos y (por compatibilidad) el
interruptor y el deslizador, que ahora son los del sistema de diseño (componentes/)."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QPushButton

from interfaz.componentes.controles import Deslizador as _Deslizador
from interfaz.componentes.controles import Interruptor as _Interruptor


class Interruptor(_Interruptor):
    """Compatibilidad con las páginas antiguas: Interruptor(color, padre). El color ya lo
    pone el tema (componentes/controles.Interruptor)."""

    def __init__(self, color=None, parent=None):
        super().__init__(parent)


class CapturaAtajo(QPushButton):
    """Botón que, al pulsarlo, espera a que pulses una combinación de teclas.

    Emite `capturado("<ctrl>+<alt>+g")`. Esc cancela. Mientras captura emite
    `capturando(True)`, para que la aplicación pause los atajos globales.
    """
    capturado = Signal(str)
    capturando = Signal(bool)

    MODIFICADORES = [(Qt.ControlModifier, "<ctrl>"), (Qt.AltModifier, "<alt>"),
                     (Qt.ShiftModifier, "<shift>"), (Qt.MetaModifier, "<cmd>")]

    def __init__(self, atajo):
        super().__init__()
        self.atajo = atajo
        self.esperando = False
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumWidth(200)
        self.clicked.connect(self._empezar)
        self._mostrar()

    def _mostrar(self):
        from atajos import legible
        self.setText("Pulsa la combinación…  (Esc cancela)" if self.esperando else legible(self.atajo))

    def poner(self, atajo):
        self.atajo = atajo
        self._mostrar()

    def _empezar(self):
        self.esperando = True
        self.capturando.emit(True)
        self._mostrar()
        self.grabKeyboard()

    def _terminar(self):
        self.esperando = False
        self.releaseKeyboard()
        self.capturando.emit(False)
        self._mostrar()

    def focusOutEvent(self, evento):
        if self.esperando:
            self._terminar()
        super().focusOutEvent(evento)

    def keyPressEvent(self, evento):
        if not self.esperando:
            return super().keyPressEvent(evento)
        tecla = evento.key()
        if tecla == Qt.Key_Escape:
            self._terminar()
            return
        if tecla in (Qt.Key_Control, Qt.Key_Alt, Qt.Key_Shift, Qt.Key_Meta, Qt.Key_AltGr):
            return  # todavía solo hay modificadores: esperar a la tecla final
        partes = [texto for mod, texto in self.MODIFICADORES if evento.modifiers() & mod]
        if not partes:
            return  # un atajo global necesita al menos un modificador
        if Qt.Key_A <= tecla <= Qt.Key_Z or Qt.Key_0 <= tecla <= Qt.Key_9:
            final = chr(tecla).lower()
        elif Qt.Key_F1 <= tecla <= Qt.Key_F12:
            final = f"<f{tecla - Qt.Key_F1 + 1}>"
        else:
            return  # tecla no admitida
        self.atajo = "+".join(partes + [final])
        self._terminar()
        self.capturado.emit(self.atajo)


# Compatibilidad: el deslizador nuevo tiene la misma forma de uso
Deslizador = _Deslizador
