"""Animaciones reutilizables. Respetan TEMA.animaciones (Windows "reducir animaciones" o la
preferencia del usuario): con las animaciones apagadas, todo cambia al instante.

Duraciones y curvas vienen de tema/tokens.py.
"""
from PySide6.QtCore import QEasingCurve, QPoint, QPropertyAnimation, QTimer, QVariantAnimation
from PySide6.QtWidgets import QGraphicsOpacityEffect

from interfaz.tema import tokens
from interfaz.tema.estado import TEMA


def curva(nombre):
    c = QEasingCurve(getattr(QEasingCurve.Type, tokens.CURVA[nombre]))
    if nombre in tokens.REBOTE:
        c.setOvershoot(tokens.REBOTE[nombre])
    return c


def animar_valor(padre, desde, hasta, duracion, al_cambiar, curva_nombre="salida", al_terminar=None,
                 clave=None):
    """Anima un número de `desde` a `hasta` llamando a `al_cambiar(valor)` en cada paso.

    `duracion`: nombre de tokens.DURACION o milisegundos. `clave`: si se da, una animación
    anterior con la misma clave en el mismo `padre` se para (p. ej. pulsar dos veces seguidas)."""
    nombre_atributo = f"_animacion_{clave}" if clave else None
    if nombre_atributo:
        anterior = getattr(padre, nombre_atributo, None)
        if anterior is not None:
            try:
                anterior.stop()
            except RuntimeError:  # ya se había borrado
                pass
            setattr(padre, nombre_atributo, None)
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
    if nombre_atributo:
        setattr(padre, nombre_atributo, animacion)
    animacion.start(QVariantAnimation.DeleteWhenStopped)
    return animacion


def aparecer(widget, retraso=0, desplazamiento=12, duracion="normal"):
    """El widget aparece fundiéndose y subiendo un poco (listas escalonadas, páginas).

    El efecto de opacidad se quita al terminar: mientras existe, cuesta CPU en cada repintado.
    El desplazamiento solo se hace si el widget no está dentro de una disposición (layout),
    porque la disposición lo devolvería a su sitio."""
    if not TEMA.animaciones:
        return
    efecto = QGraphicsOpacityEffect(widget)
    efecto.setOpacity(0.0)
    widget.setGraphicsEffect(efecto)

    def empezar():
        try:
            if widget.graphicsEffect() is not efecto:
                return
        except RuntimeError:  # el widget ya no existe
            return
        fundido = QPropertyAnimation(efecto, b"opacity", widget)
        fundido.setDuration(TEMA.duracion(duracion))
        fundido.setStartValue(0.0)
        fundido.setEndValue(1.0)
        fundido.setEasingCurve(curva("salida"))
        fundido.finished.connect(lambda: widget.setGraphicsEffect(None))
        fundido.start(QPropertyAnimation.DeleteWhenStopped)
        padre = widget.parentWidget()
        if desplazamiento and padre is not None and padre.layout() is None:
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
    for i, w in enumerate(list(widgets)[:14]):  # más allá de 14 no se nota y solo gasta
        aparecer(w, retraso=i * paso)
