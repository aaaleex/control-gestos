"""Puntero del modo pantalla: está ENTRE las puntas del pulgar y el índice, donde se hace el
clic. Sencillo y con tres estados:

    reposo        un anillo de cristal pequeño; su tamaño refleja cuánto separas los dedos.
    acercándote   el anillo se cierra y gana brillo poco a poco (`cercania` de 0 a 1).
    pellizco      un punto lleno, con una onda que se abre y un destello suave al pulsar.

Formas: "anillo" (por defecto), "punto" o "cruz" fina. Opcional: un hilo de cristal entre
las dos puntas. Todo con QPainter; sin animaciones (Windows o Apariencia), sin onda.
"""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QRadialGradient

DURACION_ONDA = 0.35     # segundos que dura la onda al pellizcar
DURACION_DESTELLO = 0.22


def _alfa(color, a):
    c = QColor(color)
    c.setAlpha(max(0, min(255, int(a))))
    return c


def radio_anillo(apertura, cercania, tamano=1.0):
    """Radio del anillo en reposo y al acercarte: con los dedos muy separados, más grande;
    al juntar los dedos se va cerrando hasta el tamaño del punto."""
    abierto = 10 + 14 * max(0.0, min(1.0, (apertura - 0.3) / 0.8))   # 10 a 24 px
    return tamano * (abierto + (5 - abierto) * cercania)


def opacidad_hilo(cercania):
    """El hilo solo aparece al acercar los dedos (con la mano abierta cruzaría toda la mano):
    invisible hasta un 25 % de cercanía y entero a partir del 70 %."""
    return max(0.0, min(1.0, (cercania - 0.25) / 0.45))


def pintar_hilo(p, punta_pulgar, punta_indice, color, brillo=0.6, opacidad=1.0):
    """Hilo fino de cristal entre las dos puntas (se ve hacia dónde va el pellizco)."""
    if opacidad <= 0.01:
        return
    a, b = QPointF(*punta_pulgar[:2]), QPointF(*punta_indice[:2])
    p.save()
    p.setOpacity(p.opacity() * opacidad)
    p.setRenderHint(QPainter.Antialiasing)
    if brillo > 0:
        p.setPen(QPen(_alfa(color, 70 * brillo), 5, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(a, b)
    p.setPen(QPen(QColor(0, 0, 0, 70), 3.0, Qt.SolidLine, Qt.RoundCap))   # se lee también sobre blanco
    p.drawLine(a, b)
    p.setPen(QPen(QColor(255, 255, 255, 220), 1.4, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(a, b)
    p.restore()


def pintar_puntero(p, x, y, color, apertura=1.0, cercania=0.0, pulsado=False, desde_pulso=None,
                   forma="anillo", tamano=1.0, brillo=0.6, animaciones=True):
    """Puntero en (x, y). `desde_pulso`: segundos desde el último pellizco (onda y destello)."""
    centro = QPointF(x, y)
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    blanco = QColor(255, 255, 255, 240)
    sombra = QColor(0, 0, 0, 80)
    luz = brillo * (0.35 + 0.65 * (1.0 if pulsado else cercania))   # gana brillo al acercarte

    # Resplandor (más fuerte cuanto más cerca del clic)
    if luz > 0.02:
        radio = 26 * tamano
        halo = QRadialGradient(centro, radio)
        halo.setColorAt(0, _alfa(color, 150 * luz))
        halo.setColorAt(1, _alfa(color, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(halo)
        p.drawEllipse(centro, radio, radio)

    # Onda y destello justo después de pellizcar
    if animaciones and desde_pulso is not None and desde_pulso < DURACION_ONDA:
        t = desde_pulso / DURACION_ONDA
        radio = tamano * (6 + 26 * t)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(_alfa(color, 200 * (1 - t)), 2.0 * (1 - t) + 0.5))
        p.drawEllipse(centro, radio, radio)
        if desde_pulso < DURACION_DESTELLO:
            d = 1 - desde_pulso / DURACION_DESTELLO
            destello = QRadialGradient(centro, 18 * tamano)
            destello.setColorAt(0, QColor(255, 255, 255, int(170 * d)))
            destello.setColorAt(1, QColor(255, 255, 255, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(destello)
            p.drawEllipse(centro, 18 * tamano, 18 * tamano)

    if pulsado:
        # Pellizco: punto lleno con borde blanco
        radio = 6.5 * tamano
        p.setPen(QPen(sombra, 4))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(centro, radio, radio)
        p.setPen(QPen(blanco, 1.6))
        p.setBrush(QColor(color))
        p.drawEllipse(centro, radio, radio)
    elif forma == "punto":
        radio = tamano * (4 + 2.5 * (1 - cercania))
        p.setPen(QPen(blanco, 1.4))
        p.setBrush(_alfa(color, 150 + 105 * cercania))
        p.drawEllipse(centro, radio, radio)
    elif forma == "cruz":
        brazo = radio_anillo(apertura, cercania, tamano)
        hueco = 3 * tamano
        for pluma in (QPen(sombra, 3.5, Qt.SolidLine, Qt.RoundCap),
                      QPen(_alfa(blanco, 200 + 55 * cercania), 1.5, Qt.SolidLine, Qt.RoundCap)):
            p.setPen(pluma)
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                p.drawLine(QPointF(x + dx * hueco, y + dy * hueco), QPointF(x + dx * brazo, y + dy * brazo))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(color))
        p.drawEllipse(centro, 1.8 * tamano, 1.8 * tamano)
    else:
        # Anillo de cristal: su tamaño = cuánto separas los dedos; se cierra al acercarte
        radio = radio_anillo(apertura, cercania, tamano)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(sombra, 4.2))
        p.drawEllipse(centro, radio, radio)
        p.setBrush(QColor(255, 255, 255, int(35 + 50 * cercania)))
        p.setPen(QPen(_alfa(blanco, 190 + 65 * cercania), 1.8 + 1.0 * cercania))
        p.drawEllipse(centro, radio, radio)
        if cercania > 0.05:   # el color va llenando el borde a medida que te acercas
            p.setPen(QPen(_alfa(color, 140 + 115 * cercania), 2.0 + 1.2 * cercania))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(centro, radio, radio)
        # Punto central pequeño: el sitio exacto del clic
        p.setPen(Qt.NoPen)
        p.setBrush(_alfa(color, 220))
        p.drawEllipse(centro, 1.8 * tamano, 1.8 * tamano)
    p.restore()


def caja_puntero(x, y, tamano=1.0):
    """Recuadro que ocupa el puntero con su resplandor y su onda (para repintar solo eso)."""
    r = 36 * tamano + 4
    return QRectF(x - r, y - r, 2 * r, 2 * r)
