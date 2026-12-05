"""Genera packaging/icono.ico (el icono del .exe y del instalador) a partir del logo de la web.

Es el mismo dibujo que el favicon de web/index.html: los cinco dedos como líneas que salen
de la muñeca, con las yemas en cian, sobre un cuadrado redondeado oscuro. Se dibuja a 4x y
se reduce para que los bordes queden suaves.

    .venv/Scripts/python packaging/generar_icono.py
"""
from pathlib import Path

from PIL import Image, ImageDraw

SALIDA = Path(__file__).resolve().parent / "icono.ico"
TAMANOS = [16, 20, 24, 32, 40, 48, 64, 128, 256]
FONDO, LINEAS, YEMAS = "#071C26", "#EAF6FA", "#22D3EE"
# Logo de la web, en un lienzo de 24 x 24
MUNECA = (12, 20)
YEMAS_XY = [(12, 8), (7.3, 5.8), (16.2, 6.6), (18.8, 10.6), (5, 12.4)]
FINALES = [(12, 9), (7.5, 7), (16, 8), (18.5, 11), (5, 13)]


def dibujar(lado=256, escala=4):
    n = lado * escala
    k = n / 24
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, n - 1, n - 1), radius=6 * k, fill=FONDO)
    # Las líneas se engordan un poco en los tamaños pequeños para que se sigan viendo
    grosor = max(1.2, 1.2 * 32 / lado) if lado < 32 else 1.2
    for x, y in FINALES:
        d.line((MUNECA[0] * k, MUNECA[1] * k, x * k, y * k), fill=LINEAS, width=round(grosor * k))
    r_linea = grosor * k / 2
    for x, y in FINALES + [MUNECA]:   # extremos redondeados (stroke-linecap: round)
        d.ellipse((x * k - r_linea, y * k - r_linea, x * k + r_linea, y * k + r_linea), fill=LINEAS)
    r = 1.6 * k if lado >= 32 else 1.9 * k
    for x, y in YEMAS_XY:
        d.ellipse((x * k - r, y * k - r, x * k + r, y * k + r), fill=YEMAS)
    return img.resize((lado, lado), Image.LANCZOS)


def main():
    imagenes = [dibujar(t) for t in TAMANOS]
    imagenes[-1].save(SALIDA, format="ICO", sizes=[(t, t) for t in TAMANOS],
                      append_images=imagenes[:-1])
    imagenes[-1].save(SALIDA.with_suffix(".png"))   # para verlo y para la web/README
    print("Icono en", SALIDA)


if __name__ == "__main__":
    main()
