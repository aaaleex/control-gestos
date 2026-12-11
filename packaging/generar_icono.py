"""Genera TODOS los iconos de control-gestos desde un único dibujo: packaging/icono/logo.svg.

    .venv/Scripts/python packaging/generar_icono.py

Qué genera (no edites estos archivos a mano: cambia el SVG y vuelve a lanzar el script):
- packaging/icono.ico y icono.png ............ el .exe, el instalador y sus accesos directos
- packaging/icono/asistente*.bmp ............. imágenes del asistente de instalación (Inno Setup)
- interfaz/tema/logo/logo-N.png .............. ventana, barra de tareas, título y «Acerca de»
- interfaz/tema/logo/bandeja-ESTADO-N.png .... bandeja: el logo con una insignia de estado
- interfaz/tema/logo/icono.ico ............... accesos directos cuando se ejecuta desde el código
- web/favicon.svg, favicon.ico, apple-touch-icon.png, icon-192.png, icon-512.png
- web/og.png ................................. imagen al compartir: el logo junto al nombre
- docs/icono_comparativa.png ................. el icono a todos los tamaños sobre barras claras y oscuras

Cada tamaño se renderiza a su resolución (no se reduce el grande). En los pequeños se
engordan los dedos y las yemas (tabla AJUSTES), porque a 16 px un trazo de 1,9/24 mide
poco más de 1 píxel y el abanico se empasta.
"""
import io
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent
MAESTRO = RAIZ / "packaging" / "icono" / "logo.svg"
CARPETA_APP = RAIZ / "interfaz" / "tema" / "logo"
WEB = RAIZ / "web"
SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)

TAMANOS_ICO = [16, 20, 24, 32, 40, 48, 64, 128, 256]
TAMANOS_BANDEJA = [16, 20, 24, 32, 40, 48, 64]   # 100 % a 400 % de escala (16 px de base)
# Ajustes por tamaño (hasta ese lado en px), en unidades del viewBox de 24: ampliación de la
# mano, grosor de los dedos, radio de las yemas y opacidad del contorno claro (que en estos
# tamaños mide 1 px justo). Elegidos comparando variantes renderizadas a 16, 20 y 24 px: más
# finos se pierden; más gruesos, los dedos se juntan en una mancha blanca.
AJUSTES = [
    (16, {"escala": 1.18, "dedos": 1.6, "yemas": 2.0, "contorno": 0.4}),
    (20, {"escala": 1.15, "dedos": 1.6, "yemas": 2.0, "contorno": 0.38}),
    (24, {"escala": 1.12, "dedos": 1.6, "yemas": 1.95, "contorno": 0.35}),
    (32, {"escala": 1.06, "dedos": 1.7, "yemas": 1.85, "contorno": 0.3}),
    (48, {"escala": 1.0, "dedos": 1.8, "yemas": 1.75, "contorno": 0.25}),
]
CENTRO_MANO = (12, 13)
# Insignia de estado de la bandeja (sin insignia = cámara apagada)
INSIGNIAS = {"activo": "#22C55E", "pausado": "#A1A1AA"}
MARINO, CLARO, CIAN = "#071C26", "#EAF6FA", "#22D3EE"


def svg_para(lado, a_sangre=False):
    """El SVG maestro con los ajustes de ese tamaño (texto). `a_sangre`: fondo cuadrado sin
    esquinas transparentes (apple-touch-icon: iOS ya redondea)."""
    arbol = ET.parse(MAESTRO)  # noqa: S314 (el SVG es del propio repositorio, no viene de fuera)
    raiz = arbol.getroot()
    ajuste = next((a for limite, a in AJUSTES if lado <= limite), None)
    for elemento in raiz.iter():
        ident = elemento.get("id")
        if ajuste and ident == "mano" and ajuste["escala"] != 1:
            x, y = CENTRO_MANO
            elemento.set("transform", f"translate({x} {y}) scale({ajuste['escala']}) translate({-x} {-y})")
        elif ajuste and ident == "dedos":
            elemento.set("stroke-width", str(ajuste["dedos"]))
        elif ajuste and ident == "yemas":
            for circulo in elemento:
                circulo.set("r", str(ajuste["yemas"]))
        elif ident == "contorno":
            if a_sangre:
                elemento.set("stroke-opacity", "0")
            elif ajuste:
                ancho = 24 / lado   # 1 px
                elemento.set("stroke-opacity", str(ajuste["contorno"]))
                elemento.set("stroke-width", f"{ancho:.3f}")
                for atributo in ("x", "y"):
                    elemento.set(atributo, f"{ancho / 2:.3f}")
                for atributo in ("width", "height"):
                    elemento.set(atributo, f"{24 - ancho:.3f}")
                elemento.set("rx", f"{6 - ancho / 2:.3f}")
        elif ident == "fondo" and a_sangre:
            elemento.set("rx", "0")
    return ET.tostring(raiz, encoding="unicode")


def svg_compacto(texto):
    """Sin comentarios ni espacios de más (para web/favicon.svg)."""
    texto = re.sub(r"\s*<!--.*?-->\s*", "", texto, flags=re.S)
    texto = re.sub(r">\s+<", "><", texto).strip()
    return re.sub(r'\s+id="[^"]+"', "", texto)


def renderizar(lado, a_sangre=False):
    """QImage del logo a `lado` px."""
    from PySide6.QtCore import QByteArray, QRectF, Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer
    imagen = QImage(lado, lado, QImage.Format_ARGB32_Premultiplied)
    imagen.fill(Qt.transparent)
    p = QPainter(imagen)
    p.setRenderHint(QPainter.Antialiasing)
    QSvgRenderer(QByteArray(svg_para(lado, a_sangre).encode())).render(p, QRectF(0, 0, lado, lado))
    p.end()
    return imagen


def con_insignia(imagen, color):
    """El logo con un punto de estado abajo a la derecha. Alrededor del punto se recorta un
    anillo transparente (se ve la barra de tareas: separa el punto del logo) y el punto lleva un
    borde marino fino (se distingue también sobre una barra clara)."""
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QColor, QPainter, QPen
    lado = imagen.width()
    radio = lado * 0.2
    hueco = max(1.0, lado / 16)
    centro = QPointF(lado - radio - lado * 0.01, lado - radio - lado * 0.01)
    resultado = imagen.copy()
    p = QPainter(resultado)
    p.setRenderHint(QPainter.Antialiasing)
    p.setCompositionMode(QPainter.CompositionMode_Clear)
    p.setPen(Qt.NoPen)
    p.setBrush(Qt.black)
    p.drawEllipse(centro, radio + hueco, radio + hueco)
    p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    borde = max(1.0, lado / 24)
    p.setPen(QPen(QColor(MARINO), borde))
    p.setBrush(QColor(color))
    p.drawEllipse(centro, radio - borde / 2, radio - borde / 2)
    p.end()
    return resultado


def a_pil(imagen):
    from PySide6.QtCore import QBuffer, QIODevice
    datos = QBuffer()
    datos.open(QIODevice.WriteOnly)
    imagen.save(datos, "PNG")
    return Image.open(io.BytesIO(bytes(datos.data()))).convert("RGBA")


def guardar_ico(ruta, tamanos):
    imagenes = [a_pil(renderizar(t)) for t in tamanos]
    imagenes[-1].save(ruta, format="ICO", sizes=[(t, t) for t in tamanos], append_images=imagenes[:-1])


def imagenes_asistente():
    """Inno Setup: imagen grande del lateral (164×314 a 100 %) y pequeña de la cabecera
    (55×55), en 100/125/150/200 % para que no se vean borrosas con escalado."""
    carpeta = RAIZ / "packaging" / "icono"
    for factor, sufijo in ((1, "100"), (1.25, "125"), (1.5, "150"), (2, "200")):
        ancho, alto = round(164 * factor), round(314 * factor)
        fondo = Image.new("RGB", (ancho, alto), MARINO)
        # Degradado vertical suave hacia el cian, como la web
        arriba = Image.new("RGB", (ancho, alto), "#0B3542")
        mascara = Image.linear_gradient("L").resize((ancho, alto)).point(lambda v: 255 - v)
        fondo = Image.composite(arriba, fondo, mascara)
        lado = round(ancho * 0.62)
        logo = a_pil(renderizar(lado))
        fondo.paste(logo, ((ancho - lado) // 2, round(alto * 0.3)), logo)
        fondo.save(carpeta / f"asistente-{sufijo}.bmp")
        lado = round(55 * factor)
        pequena = Image.new("RGB", (lado, lado), "#FFFFFF")   # la cabecera del asistente es blanca
        logo = a_pil(renderizar(lado))
        pequena.paste(logo, (0, 0), logo)
        pequena.save(carpeta / f"asistente-pequena-{sufijo}.bmp")


def imagen_redes():
    """web/og.png: parte de packaging/icono/og_base.png (el fondo, el titular y la mano) y pone
    el logo delante del nombre, arriba a la izquierda."""
    base = Image.open(RAIZ / "packaging" / "icono" / "og_base.png").convert("RGBA")
    lado = 46
    logo = a_pil(renderizar(lado))
    base.alpha_composite(logo, (73, 55))
    base.convert("RGB").save(WEB / "og.png", optimize=True)


def comparativa():
    """docs/icono_comparativa.png: logo y estados de la bandeja a 100–200 % sobre barras de
    tareas clara y oscura (los colores de Windows 11), para revisarlo de un vistazo."""
    from PySide6.QtCore import QRect, Qt
    from PySide6.QtGui import QColor, QFont, QImage, QPainter
    barras = [("Barra clara", "#EEF1F5", "#1C1C1C"), ("Barra oscura", "#1C1C1C", "#F3F3F3")]
    escalas = [(16, "100 %"), (20, "125 %"), (24, "150 %"), (32, "200 %")]
    estados = [("Apagado", None), ("Reconociendo", "activo"), ("En pausa", "pausado")]
    zoom = 3   # cada icono se amplía ×3 (vecino más próximo) para ver los píxeles
    celda_ancho, fila_alto, margen = 190, 128, 24
    ancho = margen * 2 + 150 + celda_ancho * len(escalas)
    alto = margen * 2 + 40 + (fila_alto * len(estados) + 46) * len(barras) + 230
    lienzo = QImage(ancho, alto, QImage.Format_ARGB32_Premultiplied)
    lienzo.fill(QColor("#FFFFFF"))
    p = QPainter(lienzo)
    p.setRenderHint(QPainter.Antialiasing)
    fuente = QFont("Segoe UI", 10)
    p.setFont(fuente)
    p.setPen(QColor("#111111"))
    y = margen
    p.drawText(QRect(margen, y, ancho, 24), Qt.AlignLeft,
               "control-gestos: icono en la bandeja (tamaño real a la izquierda de cada celda, ×3 a la derecha)")
    y += 40
    for nombre, fondo, texto in barras:
        p.setPen(QColor("#111111"))
        p.drawText(QRect(margen, y, 300, 20), Qt.AlignLeft, nombre)
        x0 = margen + 150
        for i, (_, etiqueta) in enumerate(escalas):
            p.drawText(QRect(x0 + i * celda_ancho, y, celda_ancho, 20), Qt.AlignLeft, etiqueta)
        y += 26
        for estado, clave in estados:
            p.fillRect(QRect(margen, y, ancho - margen * 2, fila_alto - 8), QColor(fondo))
            p.setPen(QColor(texto))
            p.drawText(QRect(margen + 10, y, 140, fila_alto - 8), Qt.AlignVCenter, estado)
            for i, (lado, _) in enumerate(escalas):
                imagen = renderizar(lado)
                if clave:
                    imagen = con_insignia(imagen, INSIGNIAS[clave])
                x = x0 + i * celda_ancho
                cy = y + (fila_alto - 8) // 2
                p.drawImage(x, cy - lado // 2, imagen)
                grande = imagen.scaled(lado * zoom, lado * zoom, Qt.IgnoreAspectRatio, Qt.FastTransformation)
                p.drawImage(x + lado + 14, cy - lado * zoom // 2, grande)
            y += fila_alto
        y += 20
    # Los tamaños del .exe y de la web, uno al lado de otro
    p.setPen(QColor("#111111"))
    p.drawText(QRect(margen, y, ancho, 20), Qt.AlignLeft, "Todos los tamaños (.ico, ventana y web)")
    y += 30
    x = margen
    for lado in TAMANOS_ICO[:-1] + [160]:
        p.drawImage(x, y + 160 - lado, renderizar(lado))
        x += lado + 18
    p.end()
    lienzo.save(str(RAIZ / "docs" / "icono_comparativa.png"))


def main():
    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])   # Qt necesita la aplicación para dibujar
    CARPETA_APP.mkdir(exist_ok=True)
    for viejo in CARPETA_APP.glob("*.png"):
        viejo.unlink()

    # .exe, instalador y accesos directos
    guardar_ico(RAIZ / "packaging" / "icono.ico", TAMANOS_ICO)
    a_pil(renderizar(256)).save(RAIZ / "packaging" / "icono.png")
    guardar_ico(CARPETA_APP / "icono.ico", TAMANOS_ICO)
    imagenes_asistente()

    # App: ventana y barra de tareas (todos los tamaños) y bandeja (con insignia)
    for lado in TAMANOS_ICO:
        renderizar(lado).save(str(CARPETA_APP / f"logo-{lado}.png"))
    for estado, color in INSIGNIAS.items():
        for lado in TAMANOS_BANDEJA:
            con_insignia(renderizar(lado), color).save(str(CARPETA_APP / f"bandeja-{estado}-{lado}.png"))

    # Web (el favicon.svg lleva el ajuste de 32 px: es el tamaño al que más se ve)
    (WEB / "favicon.svg").write_text(svg_compacto(svg_para(32)) + "\n", encoding="utf-8")
    guardar_ico(WEB / "favicon.ico", [16, 32, 48])
    a_pil(renderizar(180, a_sangre=True)).convert("RGB").save(WEB / "apple-touch-icon.png", optimize=True)
    for lado in (192, 512):
        a_pil(renderizar(lado)).save(WEB / f"icon-{lado}.png", optimize=True)
    imagen_redes()
    comparativa()
    print("Iconos generados desde", MAESTRO.relative_to(RAIZ))
    app.quit()


if __name__ == "__main__":
    main()
