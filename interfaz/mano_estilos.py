"""Mano proyectada: una sola pieza limpia, en tres estilos.

Cómo se dibuja
1. Forma: el modelo anatómico (motor/mano_modelo.py) da los 21 puntos con los huesos a su
   longitud. Los dedos son cápsulas que se estrechan hacia la punta (el ancho no cambia al
   doblarlos) y la palma es redondeada, construida con la muñeca y las bases de los dedos.
2. Unión suave: la silueta se desenfoca un poco y se vuelve a recortar a la mitad. Es un
   «smooth-min» barato: los huecos entre dedo y palma se rellenan con una curva suave y no
   quedan picos ni esquinas.
3. Material, a partir de la distancia al borde (dentro de la silueta):
   cristal    cuerpo translúcido del tinte, borde fino de luz, reflejo especular en el lado
              iluminado (arriba a la izquierda; sigue la dirección de cada dedo porque la
              luz depende de la normal del borde) y sombra suave sobre el escritorio.
   contorno   solo el contorno, luminoso, con un halo suave del tinte (casi sin relleno).
   silueta    sólida y casi opaca, con un sombreado suave hacia los bordes y la sombra.

Todo con QPainter + numpy/OpenCV sobre una imagen del tamaño de la mano (unos pocos ms).
`pts`: 21 (x, y, z) en píxeles; z en píxeles también (ver Proyector.proyectar).
"""
import math

import cv2
import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPolygonF

from motor import mano_modelo

ESTILOS = [("cristal", "Cristal"), ("contorno", "Contorno luminoso"), ("silueta", "Silueta sólida")]
POR_DEFECTO = "cristal"
LUZ = np.array([-0.55, -0.83])   # la luz viene de arriba a la izquierda


def material_por_defecto(oscuro=False):
    """`fondo`: cómo es lo que hay detrás (claro u oscuro). Sobre claro, el cristal se lee por
    sus bordes más oscuros (como un vaso sobre un mantel); sobre oscuro, por su luz."""
    return {"tinte": "#7fb8ff" if oscuro else "#3b7cf0", "opacidad": 1.0, "brillo": 0.6, "reducida": False,
            "fondo": "oscuro" if oscuro else "claro"}


def _suave(x, a, b):
    t = np.clip((x - a) / max(1e-6, b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _capsula(q, a, b, ra, rb):
    """Cápsula que se estrecha de a (radio ra) a b (radio rb): el contorno tangente a los
    dos círculos."""
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    d = math.hypot(dx, dy)
    q.drawEllipse(QPointF(ax, ay), ra, ra)
    q.drawEllipse(QPointF(bx, by), rb, rb)
    if d <= abs(ra - rb) + 1e-6:
        return
    ux, uy = dx / d, dy / d
    s = (ra - rb) / d           # seno del ángulo de las tangentes
    c = math.sqrt(max(0.0, 1 - s * s))
    puntos = []
    for signo in (1, -1):
        nx, ny = ux * s - signo * uy * c, uy * s + signo * ux * c
        puntos.append(((ax + nx * ra, ay + ny * ra), (bx + nx * rb, by + ny * rb)))
    (a1, b1), (a2, b2) = puntos
    q.drawPolygon(QPolygonF([QPointF(*a1), QPointF(*b1), QPointF(*b2), QPointF(*a2)]))


def geometria(pts):
    """(puntos normalizados Nx3, palma P) con la forma anatómica."""
    p = mano_modelo.palma(pts)
    return mano_modelo.normalizar(pts, p), p


def caja(pts, margen=None):
    """Rectángulo (en las coordenadas de pts) que ocupa la mano con su sombra y su halo."""
    forma, p = geometria(pts)
    m = margen if margen is not None else 0.45 * p + 6
    xs, ys = forma[:, 0], forma[:, 1]
    return QRectF(xs.min() - m, ys.min() - m, xs.max() - xs.min() + 2 * m, ys.max() - ys.min() + 2 * m + 0.1 * p)


def _lienzo(ancho, alto):
    imagen = QImage(ancho, alto, QImage.Format_Grayscale8)
    imagen.fill(0)
    q = QPainter(imagen)
    q.setRenderHint(QPainter.Antialiasing)
    q.setPen(Qt.NoPen)
    q.setBrush(QColor(255, 255, 255))
    return imagen, q


def _a_numpy(imagen, ancho, alto):
    m = np.frombuffer(imagen.constBits(), np.uint8).reshape(alto, imagen.bytesPerLine())[:, :ancho]
    return m.astype(np.float32) / 255.0


def _dedo(q, loc, dedo, radios):
    r0, r1 = radios[dedo]
    cadena = mano_modelo.CADENAS[dedo]
    n = len(cadena) - 1
    for k, (i, j) in enumerate(zip(cadena, cadena[1:])):
        _capsula(q, loc[i], loc[j], r0 + (r1 - r0) * k / n, r0 + (r1 - r0) * (k + 1) / n)


def delante(forma, p):
    """Dedos que quedan por DELANTE de la palma (más cerca de la cámara: z menor): en un
    puño o con el pulgar cruzado, se les dibuja el contorno por dentro de la silueta."""
    palma_z = float(np.mean(forma[[0, 5, 9, 13, 17], 2]))
    resultado = []
    for dedo, cadena in mano_modelo.CADENAS.items():
        punta_z = float(np.mean(forma[list(cadena[1:]), 2]))
        if punta_z < palma_z - 0.12 * p:
            resultado.append((punta_z, dedo))
    return [dedo for _, dedo in sorted(resultado, reverse=True)]   # del más lejano al más cercano


def mascara(forma, p, ancho, alto, origen):
    """(silueta, {dedo: silueta del dedo}) en float 0-1 (alto x ancho), con la unión suave.
    Los dedos sueltos solo se devuelven para los que quedan por delante de la palma."""
    imagen, q = _lienzo(ancho, alto)
    ox, oy = origen
    loc = [(x - ox, y - oy) for x, y, _ in forma]
    radios = mano_modelo.radios(p)
    # Palma: la muñeca (más estrecha que los nudillos) y las bases de los dedos, redondeada
    w = np.array(loc[0])
    arriba = np.array(loc[9]) - w
    largo = np.linalg.norm(arriba) or 1.0
    perp = np.array([-arriba[1], arriba[0]]) / largo
    lado = 1 if np.dot(np.array(loc[17]) - w, perp) > 0 else -1   # hacia el meñique
    muneca_menique = w + perp * lado * 0.3 * p
    muneca_pulgar = w - perp * lado * 0.26 * p
    contorno = [muneca_pulgar, np.array(loc[1]), np.array(loc[2]), np.array(loc[5]), np.array(loc[9]),
                np.array(loc[13]), np.array(loc[17]), muneca_menique]
    q.drawPolygon(QPolygonF([QPointF(*c) for c in contorno]))
    # Bordes de la palma redondeados (cápsulas por el contorno)
    r_borde = 0.1 * p
    for a, b in zip(contorno, contorno[1:] + contorno[:1]):
        _capsula(q, a, b, r_borde, r_borde)
    # Dedos: de la base a la punta, estrechándose
    for dedo in mano_modelo.CADENAS:
        _dedo(q, loc, dedo, radios)
    q.end()
    sigma = max(0.7, 0.04 * p)
    m = _union_suave(_a_numpy(imagen, ancho, alto), sigma)
    sueltos = {}
    for dedo in delante(forma, p):
        imagen, q = _lienzo(ancho, alto)
        _dedo(q, loc, dedo, radios)
        q.end()
        sueltos[dedo] = _union_suave(_a_numpy(imagen, ancho, alto), sigma)
    return m, sueltos


def _union_suave(m, sigma):
    """Desenfocar y volver a cortar por la mitad (con 1 px de antialias): rellena con una
    curva suave los rincones entre piezas y redondea las esquinas."""
    m = cv2.GaussianBlur(m, (0, 0), sigma)
    borde = 0.5 / max(1.0, sigma)
    return _suave(m, 0.5 - borde * 1.2, 0.5 + borde * 1.2)


def filo_global(m, dpr):
    """Franja del borde exterior (las líneas interiores no se pintan encima)."""
    dentro = cv2.distanceTransform((m > 0.5).astype(np.uint8), cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
    return 1.0 - _suave(dentro, 1.0 * dpr, 2.5 * dpr)


def _color(texto):
    c = QColor(texto)
    return np.array([c.redF(), c.greenF(), c.blueF()], np.float32)


PALMA_MAXIMA = 90.0   # px de palma con que se calculan los efectos (más grande: se escala)


def capa(pts, estilo, material, dpr=1.0):
    """(QImage ARGB premultiplicada, QRectF donde va) de la mano en ese estilo.

    Con manos muy grandes los efectos se calculan a menos resolución (la palma a
    PALMA_MAXIMA px) y la imagen se escala al pintarla: el coste no se dispara."""
    forma, p = geometria(pts)
    rect = caja(pts)
    dpr = min(dpr, PALMA_MAXIMA / max(1.0, p))
    ancho, alto = max(2, int(math.ceil(rect.width() * dpr))), max(2, int(math.ceil(rect.height() * dpr)))
    forma_px = forma.copy()
    forma_px[:, :2] = (forma[:, :2] - [rect.left(), rect.top()]) * dpr
    pp = p * dpr
    m, sueltos = mascara(forma_px, pp, ancho, alto, (0.0, 0.0))
    # Contorno de los dedos que van por delante de la palma (puño, pulgar cruzado...)
    # (cada dedo tapa las líneas de los que tiene detrás: se pintan del más lejano al más cercano)
    interior = np.zeros_like(m)
    for mascara_dedo in sueltos.values():
        dentro_dedo = cv2.distanceTransform((mascara_dedo > 0.5).astype(np.uint8), cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
        linea = (1.0 - _suave(dentro_dedo, 0.0, 1.3 * dpr)) * mascara_dedo
        interior = interior * (1 - mascara_dedo) + linea
    interior = cv2.GaussianBlur(interior, (0, 0), 0.6 * dpr) * m * (1 - filo_global(m, dpr))
    reducida = material.get("reducida", False)
    tinte = _color(material.get("tinte", "#4f8dff"))
    brillo = 0.0 if reducida else float(material.get("brillo", 0.6))
    # Distancia al borde, dentro (px) y la normal del borde (para la luz)
    binaria = (m > 0.5).astype(np.uint8)
    dentro = cv2.distanceTransform(binaria, cv2.DIST_L2, cv2.DIST_MASK_PRECISE).astype(np.float32)
    # La distancia sale a escalones de píxel: suavizada, los brillos no salen punteados
    dentro = cv2.GaussianBlur(dentro, (0, 0), 0.8 * dpr) * m
    # Relieve para la luz: la máscara (ya suave) difuminada; su pendiente da la normal
    relieve = cv2.GaussianBlur(m, (0, 0), max(1.0, 0.06 * pp))
    gx = cv2.Sobel(relieve, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(relieve, cv2.CV_32F, 0, 1, ksize=3)
    largo = np.sqrt(gx * gx + gy * gy) + 1e-6
    # La normal del borde apunta hacia fuera (-gradiente); iluminado si mira hacia la luz
    hacia_luz = np.clip(-(gx * LUZ[0] + gy * LUZ[1]) / largo, 0, 1) * np.clip(largo * 6, 0, 1)
    filo = 1.0 - _suave(dentro, 0.0, 1.4 * dpr)            # la línea justo en el borde
    cerca_borde = np.exp(-dentro / max(1.0, 0.07 * pp))    # se aclara hacia los bordes (fresnel)
    vertical = np.linspace(1.0, 0.0, alto, dtype=np.float32)[:, None]   # más luz arriba

    # Canales separados (3, alto, ancho): las operaciones van sobre memoria contigua
    color = np.zeros((3, alto, ancho), np.float32)
    alfa = np.zeros((alto, ancho), np.float32)

    def encima(c, a):
        """Pinta el color c (3,) o (h,w,3) con alfa a (h,w) por encima de lo que hay
        («source over» con `color` premultiplicado por `alfa`; si no, lo semitransparente
        se oscurece). En el sitio, sin crear arrays grandes: es lo que más se repite."""
        nonlocal color, alfa
        a = np.clip(np.asarray(a, np.float32), 0, 1)
        inversa = 1.0 - a
        c = np.asarray(c, np.float32)
        for i in range(3):
            canal = color[i]
            canal *= inversa
            canal += (c[i] if c.ndim == 1 else c[i]) * a
        alfa *= inversa
        alfa += a

    # Sombra suave sobre el escritorio (desplazada hacia abajo), común a los tres estilos
    sombra = cv2.GaussianBlur(m, (0, 0), max(1.0, 0.11 * pp))
    desplazar = int(round(0.06 * pp))
    sombra = np.roll(sombra, desplazar, axis=0)
    if desplazar:
        sombra[:desplazar] = 0
    sombra *= (1 - m)   # solo sobre el escritorio, no a través de la mano
    negro = np.zeros(3, np.float32)
    blanco = np.ones(3, np.float32)
    claro = tinte + (1 - tinte) * 0.55
    if estilo == "contorno":
        halo = cv2.GaussianBlur(filo * m, (0, 0), max(1.0, 0.06 * pp))
        sobre_claro = material.get("fondo", "oscuro") == "claro"
        linea = tinte * 0.8 if sobre_claro else claro   # sobre claro, un trazo más oscuro se lee mejor
        encima(tinte, np.clip(halo * 2.2, 0, 1) * (0.35 + 0.5 * brillo) * (0.6 if sobre_claro else 1.0))
        encima(tinte, m * (0.10 if not reducida else 0.5))
        encima(linea, np.maximum(filo * m, interior * 0.8))
        encima(blanco, filo * m * hacia_luz * (0.3 if sobre_claro else 0.7))
    elif estilo == "silueta":
        encima(negro, sombra * 0.30)
        sombreado = (0.82 + 0.25 * vertical) * (1 - 0.18 * cerca_borde)
        cuerpo = np.clip(tinte[:, None, None] * sombreado[None], 0, 1)
        encima(cuerpo, m * 0.94)
        encima(blanco, m * cerca_borde * hacia_luz * (0.35 + 0.3 * brillo))
        encima(tinte * 0.55, interior * 0.75)
        encima(blanco, filo * m * 0.30)
    else:   # cristal
        encima(negro, sombra * (0.22 if not reducida else 0.3))
        if reducida:   # transparencia reducida: superficie opaca y sin brillos
            encima(claro, m * 0.95)
            encima(tinte, filo * m * 0.9)
        else:
            sobre_claro = material.get("fondo", "oscuro") == "claro"
            oscuro_borde = tinte * 0.45
            # Cuerpo translúcido del tinte: más denso abajo, más claro y limpio arriba
            encima(tinte, m * ((0.24 + 0.14 * (1 - vertical)) if sobre_claro else (0.30 + 0.16 * (1 - vertical))))
            # Bordes (fresnel): sobre fondo claro se oscurecen con el tinte, sobre oscuro se iluminan
            if sobre_claro:
                encima(oscuro_borde, m * cerca_borde * (1 - hacia_luz) * 0.55)
            else:
                encima(claro, m * cerca_borde * 0.45)
            # Reflejo especular del lado de la luz (sigue la dirección de cada dedo)
            encima(blanco, m * (hacia_luz ** 1.5) * cerca_borde * (0.55 + 0.45 * brillo))
            # Contornos de los dedos por delante (como una arista de cristal)
            encima(oscuro_borde if sobre_claro else blanco, interior * (0.6 if sobre_claro else 0.55))
            # Borde fino de luz y una línea oscura casi invisible por fuera (se lee sobre blanco)
            fuera = np.clip(cv2.GaussianBlur(m, (0, 0), 0.9 * dpr) - m, 0, 1)
            encima(np.array([0.05, 0.08, 0.15], np.float32), fuera * (0.75 if sobre_claro else 0.55))
            encima(blanco, filo * m * (0.95 if sobre_claro else 0.85))
    opacidad = float(material.get("opacidad", 1.0))
    alfa *= opacidad
    color *= opacidad
    rgba = np.empty((alto, ancho, 4), np.uint8)
    # QImage ARGB32 premultiplicada en memoria little-endian = B, G, R, A
    rgba[..., 0] = np.clip(color[2] * 255, 0, 255)
    rgba[..., 1] = np.clip(color[1] * 255, 0, 255)
    rgba[..., 2] = np.clip(color[0] * 255, 0, 255)
    rgba[..., 3] = np.clip(alfa * 255, 0, 255)
    imagen = QImage(rgba.data, ancho, alto, ancho * 4, QImage.Format_ARGB32_Premultiplied).copy()
    imagen.setDevicePixelRatio(dpr)
    return imagen, rect


def _dpr(p):
    """Píxeles del dispositivo por unidad de las coordenadas del pintor."""
    try:
        return p.device().devicePixelRatioF() * max(abs(p.transform().m11()), 1e-3)
    except Exception:
        return 1.0


def pintar(p, pts, estilo, material):
    """Pinta la mano en el QPainter `p` (pts en sus coordenadas)."""
    imagen, rect = capa(pts, estilo, material, _dpr(p))
    p.save()
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.drawImage(rect, imagen)
    p.restore()


class Cache:
    """Repintar una mano cuesta unos ms: como mucho `fps` veces por segundo. Entre medias se
    reutiliza la última imagen, solo desplazada con la muñeca (a la vista no se nota: la
    forma cambia al ritmo de la cámara, 30 fps)."""

    def __init__(self, fps=30):
        self.intervalo = 1.0 / fps
        self.entradas = {}   # clave -> (instante, muñeca, QImage, QRectF, firma)

    def pintar(self, p, clave, pts, estilo, material, ahora):
        firma = (estilo, tuple(sorted(material.items())), round(_dpr(p), 2))
        entrada = self.entradas.get(clave)
        if entrada is not None and entrada[4] == firma and ahora - entrada[0] < self.intervalo:
            _, (mx, my), imagen, rect = entrada[:4]
            rect = rect.translated(pts[0][0] - mx, pts[0][1] - my)
        else:
            imagen, rect = capa(pts, estilo, material, _dpr(p))
            self.entradas[clave] = (ahora, (pts[0][0], pts[0][1]), imagen, rect, firma)
        p.save()
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawImage(rect, imagen)
        p.restore()

    def vaciar(self):
        self.entradas = {}
