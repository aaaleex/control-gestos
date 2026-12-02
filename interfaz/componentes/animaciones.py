"""Animaciones reutilizables. Respetan TEMA.animaciones (Windows "reducir animaciones" o la
preferencia del usuario): con las animaciones apagadas, todo aparece al instante."""
from PySide6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, QTimer, QVariantAnimation
from PySide6.QtWidgets import QGraphicsOpacityEffect

from interfaz.tema import tokens
from interfaz.tema.estado import TEMA


def curva(nombre):
    tipo = getattr(QEasingCurve.Type, tokens.CURVA[nombre])
    c = QEasingCurve(tipo)
    if nombre == "resorte":
        c.setOvershoot(1.6)
    return c


def animar_valor(padre, desde, hasta, duracion, al_cambiar, curva_nombre="salida", al_terminar=None):
    """Anima un número de `desde` a `hasta` llamando a `al_cambiar(valor)` en cada paso."""
    ms = TEMA.duracion(duracion) if isinstance(duracion, str) else (duracion if TEMA.animaciones else 0)
    if ms <= 0:
        al_cambiar(hasta)
        if al_terminar:
            al_terminar()
        return None
    animacion = QVariantAnimation(padre)
    animacion.setStartValue(float(desde))
    animacion.setEndValue(float(hasta))
    animacion.setDuration(ms)
    animacion.setEasingCurve(curva(curva_nombre))
    animacion.valueChanged.connect(al_cambiar)
    if al_terminar:
        animacion.finished.connect(al_terminar)
    animacion.start(QVariantAnimation.DeleteWhenStopped)
    return animacion


def aparecer(widget, retraso=0, desplazamiento=14, duracion="normal"):
    """El widget aparece fundiéndose y subiendo un poco (para listas escalonadas y páginas).

    El efecto de opacidad se quita al terminar: mientras existe, cuesta CPU en cada repintado."""
    if not TEMA.animaciones:
        return
    efecto = QGraphicsOpacityEffect(widget)
    efecto.setOpacity(0.0)
    widget.setGraphicsEffect(efecto)

    def empezar():
        if widget.graphicsEffect() is not efecto:
            return
        fundido = QPropertyAnimation(efecto, b"opacity", widget)
        fundido.setDuration(TEMA.duracion(duracion))
        fundido.setStartValue(0.0)
        fundido.setEndValue(1.0)
        fundido.setEasingCurve(curva("salida"))
        fundido.finished.connect(lambda: widget.setGraphicsEffect(None))
        fundido.start(QPropertyAnimation.DeleteWhenStopped)
        if desplazamiento and widget.parentWidget() and widget.parentWidget().layout() is None:
            destino = widget.pos()
            mover = QPropertyAnimation(widget, b"pos", widget)
            mover.setDuration(TEMA.duracion(duracion))
            mover.setStartValue(destino + QPoint(0, desplazamiento))
            mover.setEndValue(destino)
            mover.setEasingCurve(curva("salida"))
            mover.start(QPropertyAnimation.DeleteWhenStopped)

    QTimer.singleShot(retraso, empezar)


def escalonar(widgets, paso=None):
    """Aparición escalonada: cada elemento un poco después del anterior."""
    paso = tokens.DURACION["escalonado"] if paso is None else paso
    for i, w in enumerate(widgets[:14]):  # más allá de 14 no se nota y solo gasta
        aparecer(w, retraso=i * paso)
