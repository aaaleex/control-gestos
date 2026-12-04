"""Galería de poses: dibuja la mano y el esqueleto con puntos fijos y guarda las imágenes.

    .venv\\Scripts\\python -m herramientas.galeria_poses [carpeta] [--tamano 260]

Para revisar el dibujo sin cámara y de forma repetible: 6 poses (palma abierta, puño,
índice, pellizco, victoria y pulgar arriba, de motor/poses_sinteticas.py) en cada estilo
de mano y de esqueleto, sobre un fondo claro y otro oscuro con texto (para ver la
transparencia). Guarda una imagen por estilo (fila de poses) y un mosaico con todo.
"""
import argparse
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

LADO = 300   # cada casilla (píxeles lógicos)


def fondo(p, ancho, alto, oscuro):
    """Escritorio de muestra: degradado suave, una ventana y líneas de texto."""
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QColor, QFont, QLinearGradient
    g = QLinearGradient(0, 0, ancho, alto)
    g.setColorAt(0, QColor("#1b1f27" if oscuro else "#e9edf3"))
    g.setColorAt(1, QColor("#23262e" if oscuro else "#f6f3ef"))
    p.fillRect(QRectF(0, 0, ancho, alto), g)
    p.setPen(QColor(255, 255, 255, 60) if oscuro else QColor(0, 0, 0, 70))
    p.setFont(QFont("Segoe UI", 9))
    for i in range(0, alto, 22):
        p.drawText(QRectF(10, i, ancho - 20, 20), Qt.AlignLeft | Qt.AlignVCenter,
                   "Lorem ipsum dolor sit amet, consectetur adipiscing elit sed do eiusmod")


def puntos_en_casilla(nombre, lado, tamano):
    """Los 21 puntos de la pose en píxeles de una casilla de `lado`, con la mano de `tamano`
    píxeles (muñeca a la punta del corazón) centrada."""
    import numpy as np
    from motor.poses_sinteticas import pose
    m = np.asarray(pose(nombre), dtype=float)
    # Escala por la palma (muñeca -> base del corazón), que no cambia al cerrar los dedos:
    # una mano abierta mide unas 2,1 palmas de la muñeca a la punta del corazón
    palma = float(np.linalg.norm(m[9] - m[0])) or 0.094
    k = tamano / (2.1 * palma)
    cx = (m[:, 0].min() + m[:, 0].max()) / 2
    cy = (m[:, 1].min() + m[:, 1].max()) / 2
    return [(lado / 2 + (x - cx) * k, lado / 2 + (y - cy) * k, z * k / lado) for x, y, z in m]


def estilos():
    """{nombre: función(p, pts, oscuro)} de lo que se dibuja (pts en píxeles)."""
    from PySide6.QtCore import QPointF
    from interfaz import mano_proyectada as mp
    from interfaz.componentes import esqueleto
    resultado = {}
    try:   # estilos nuevos de la mano (fase 4), si existen
        from interfaz import mano_estilos
        for clave, _texto in mano_estilos.ESTILOS:
            resultado[f"mano_{clave}"] = (lambda c: lambda p, pts, oscuro: mano_estilos.pintar(
                p, pts, c, mano_estilos.material_por_defecto(oscuro)))(clave)
    except ImportError:
        resultado["mano_cristal_actual"] = lambda p, pts, oscuro: mp.pintar_cristal(p, pts, "#0a84ff", 0.6)
    try:   # estilos nuevos del esqueleto (fase 4), si existen
        from interfaz import esqueleto_estilos as ee
        for clave, _texto in ee.ESTILOS:
            resultado[f"esqueleto_{clave}"] = (lambda c: lambda p, pts, oscuro: ee.pintar(
                p, pts, dict(ee.POR_DEFECTO, estilo=c)))(clave)
    except ImportError:
        resultado["esqueleto_actual"] = lambda p, pts, oscuro: esqueleto.pintar_esqueleto(
            p, pts, lambda x, y: QPointF(x, y), 1.2, "#0a84ff")
    return resultado


def generar(carpeta, tamano=200):
    from PySide6.QtGui import QColor, QFont, QImage, QPainter
    from PySide6.QtCore import Qt
    from motor.poses_sinteticas import NOMBRES, POSES
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    filas = []
    for nombre_estilo, dibujar in estilos().items():
        for oscuro in (False, True):
            fila = QImage(LADO * len(POSES), LADO + 24, QImage.Format_ARGB32_Premultiplied)
            fila.fill(QColor("#ffffff"))
            p = QPainter(fila)
            p.setRenderHint(QPainter.Antialiasing)
            for i, pose in enumerate(POSES):
                p.save()
                p.translate(i * LADO, 24)
                fondo(p, LADO, LADO, oscuro)
                dibujar(p, puntos_en_casilla(pose, LADO, tamano), oscuro)
                p.restore()
                p.setPen(QColor("#000000"))
                p.setFont(QFont("Segoe UI", 9, QFont.DemiBold))
                p.drawText(i * LADO + 6, 16, f"{nombre_estilo} · {NOMBRES[pose]}{' · oscuro' if oscuro else ''}")
            p.end()
            ruta = carpeta / f"{nombre_estilo}{'_oscuro' if oscuro else ''}.png"
            fila.save(str(ruta))
            filas.append(fila)
    if filas:
        mosaico = QImage(filas[0].width(), sum(f.height() for f in filas), QImage.Format_RGB32)
        mosaico.fill(Qt.white)
        p = QPainter(mosaico)
        y = 0
        for f in filas:
            p.drawImage(0, y, f)
            y += f.height()
        p.end()
        mosaico.save(str(carpeta / "mosaico.png"))
    return carpeta


def main():
    from PySide6.QtWidgets import QApplication
    argumentos = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    argumentos.add_argument("carpeta", nargs="?", default=str(RAIZ / "galeria"))
    argumentos.add_argument("--tamano", type=int, default=200, help="largo de la mano en píxeles")
    datos = argumentos.parse_args()
    app = QApplication.instance() or QApplication(sys.argv[:1])   # noqa: F841 (Qt necesita la aplicación)
    from interfaz.tema.estado import TEMA
    from nucleo import config as configuracion
    TEMA.configurar(configuracion.POR_DEFECTO["interfaz"])
    print("Galería en", generar(datos.carpeta, datos.tamano))


if __name__ == "__main__":
    main()
