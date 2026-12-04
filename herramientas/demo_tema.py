"""Demostración de la fase A: ventana de cristal, barra lateral y pantalla de ejemplo.

    .venv\\Scripts\\python -m herramientas.demo_tema
    .venv\\Scripts\\python -m herramientas.demo_tema --modo oscuro --captura captura.png
    .venv\\Scripts\\python -m herramientas.demo_tema --medir 20      (consumo de CPU)

No guarda nada: lee las preferencias de datos/config.json (si existen) y los cambios que
hagas se pierden al cerrar. El programa de verdad no cambia hasta la fase B.
"""
import argparse
import json
import sys
import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QVBoxLayout, QWidget

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from interfaz.componentes.navegacion import BarraLateral  # noqa: E402
from interfaz.componentes.pila_animada import PilaAnimada  # noqa: E402
from nucleo import config as configuracion  # noqa: E402
from interfaz.pantallas.apariencia import PantallaApariencia  # noqa: E402
from interfaz.tema import tokens  # noqa: E402
from interfaz.tema.estado import TEMA  # noqa: E402
from interfaz.tema.iconos import pixmap  # noqa: E402
from interfaz.tema.ventana_cristal import VentanaCristal  # noqa: E402

ENTRADAS = [
    ("inicio", "house", "Inicio", False),
    ("gestos", "list", "Gestos", False),
    ("crear", "plus", "Crear gesto", False),
    ("acciones", "zap", "Acciones", False),
    ("practica", "target", "Práctica", False),
    ("estadisticas", "chart-column", "Estadísticas", False),
    ("pantalla", "maximize-2", "Modo pantalla", False),
    ("apariencia", "palette", "Apariencia", False),
    ("ajustes", "settings", "Ajustes", False),
    ("acerca", "info", "Acerca de", True),
    ("salir", "power", "Salir", True),
]


class Provisional(QWidget):
    """Pantalla que todavía no se ha rediseñado."""

    def __init__(self, icono, titulo):
        super().__init__()
        self.icono = icono
        capa = QVBoxLayout(self)
        capa.setContentsMargins(28, 6, 28, 28)
        capa.addWidget(QLabel(titulo, objectName="titulo_pagina"))
        capa.addStretch(1)
        self.imagen = QLabel(alignment=Qt.AlignCenter)
        capa.addWidget(self.imagen)
        capa.addWidget(QLabel("Esta pantalla se rediseña en las próximas fases.", objectName="secundario",
                              alignment=Qt.AlignCenter))
        capa.addStretch(2)
        TEMA.registrar(self)
        self.aplicar_tema()

    def aplicar_tema(self):
        self.imagen.setPixmap(pixmap(self.icono, TEMA.c["tenue"], 64, grosor=1.5))


def leer_preferencias():
    """La sección "interfaz" completa: la de datos/config.json (solo leída) o la de por defecto."""
    interfaz = configuracion.completar(json.loads(json.dumps(configuracion.POR_DEFECTO)))["interfaz"]
    try:
        datos = json.loads((RAIZ / "datos" / "config.json").read_text(encoding="utf-8"))
        guardada = datos.get("interfaz", {})
        if datos.get("version", 0) < configuracion.VERSION:
            configuracion.migrar_interfaz_v5(guardada)
        interfaz.update(guardada)
    except (OSError, ValueError):
        pass
    return interfaz


class Demo(VentanaCristal):
    def __init__(self, preferencias):
        super().__init__()
        self.setWindowTitle("control-gestos · sistema de diseño")
        self.resize(*tokens.TAMANO_VENTANA)
        self.setMinimumSize(*tokens.TAMANO_MINIMO)
        # Barra de título: logo a la izquierda
        self.logo = QLabel()
        self.titleBar.izquierda.addWidget(self.logo)
        self.titleBar.izquierda.addWidget(QLabel("control-gestos", objectName="logo"))
        self.titleBar.izquierda.addStretch(1)

        fila = QHBoxLayout()
        fila.setContentsMargins(10, 0, 4, 10)
        fila.setSpacing(4)
        self.barra = BarraLateral(ENTRADAS, acciones={"salir"}, pie="Versión 3.0 · vista previa")
        fila.addWidget(self.barra)
        self.pila = PilaAnimada()
        self.paginas = {}
        for clave, icono, texto, _ in ENTRADAS:
            if clave == "salir":
                continue
            if clave == "apariencia":
                pagina = PantallaApariencia({"interfaz": preferencias}, info_fondo=lambda: self.modo_fondo)
                pagina.aplicar.connect(lambda: self.aplicar_preferencias(preferencias))
                self.muestrario = pagina
            else:
                pagina = Provisional(icono, texto)
            self.paginas[clave] = pagina
            self.pila.addWidget(pagina)
        fila.addWidget(self.pila, stretch=1)
        self.cuerpo.addLayout(fila)

        self.barra.menu.elegido.connect(lambda clave: self.pila.mostrar(self.paginas[clave]))
        self.barra.menu.accion.connect(lambda _: self.close())
        self.barra.menu.poner("apariencia", animar=False)
        self.pila.setCurrentWidget(self.paginas["apariencia"])
        TEMA.registrar(self)

    def aplicar_tema(self):
        super().aplicar_tema()
        self.logo.setPixmap(pixmap("hand", TEMA.acento, 20))

    def aplicar_preferencias(self, preferencias):
        TEMA.configurar(preferencias)
        TEMA.aplicar()
        self.muestrario.aplicar_tema()   # ya con el fondo nuevo puesto


def capturar(ventana, ruta):
    """Imagen solo de la ventana (lo que pinta Qt), sobre un fondo neutro que hace de escritorio.

    No se fotografía la pantalla: así nunca sale nada de lo que haya detrás."""
    from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPixmap
    imagen = ventana.grab()
    lienzo = QPixmap(imagen.size())
    lienzo.setDevicePixelRatio(imagen.devicePixelRatio())
    p = QPainter(lienzo)
    degradado = QLinearGradient(0, 0, lienzo.width(), lienzo.height())
    oscuro = not TEMA.claro
    degradado.setColorAt(0, QColor("#2b3445" if oscuro else "#c9d3e3"))
    degradado.setColorAt(1, QColor("#1b2030" if oscuro else "#e7dfd6"))
    p.fillRect(lienzo.rect(), degradado)
    p.drawPixmap(0, 0, imagen)
    p.end()
    lienzo.save(ruta)
    print("captura:", ruta)


def main():
    argumentos = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    argumentos.add_argument("--modo", choices=("auto", "claro", "oscuro"))
    argumentos.add_argument("--paleta", choices=list(tokens.PALETAS))
    argumentos.add_argument("--reducida", action="store_true", help="transparencia reducida")
    argumentos.add_argument("--pagina", default="apariencia", help="sección inicial")
    argumentos.add_argument("--captura", help="guardar una captura y salir")
    argumentos.add_argument("--medir", type=float, help="medir la CPU durante estos segundos y salir")
    argumentos.add_argument("--sin-fondo-animado", action="store_true")
    argumentos.add_argument("--minimizada", action="store_true", help="(con --medir) medir minimizada")
    opciones = argumentos.parse_args()

    app = QApplication(sys.argv)
    preferencias = leer_preferencias()
    if opciones.modo:
        preferencias["modo"] = opciones.modo
    if opciones.paleta:
        preferencias["paleta"] = opciones.paleta
        preferencias["color_propio"] = ""
    if opciones.reducida:
        preferencias["transparencia_reducida"] = True
    if opciones.sin_fondo_animado:
        preferencias["fondo_animado"] = False
    TEMA.configurar(preferencias)
    TEMA.aplicar()
    ventana = Demo(preferencias)
    ventana.show()
    TEMA.aplicar()  # ahora que la ventana existe en Windows, poner su fondo
    ventana.muestrario.aplicar_tema()
    if opciones.pagina != "apariencia" and opciones.pagina in ventana.paginas:
        ventana.barra.menu.poner(opciones.pagina, animar=False)
        ventana.pila.setCurrentWidget(ventana.paginas[opciones.pagina])

    if opciones.captura:
        QTimer.singleShot(1500, lambda: (capturar(ventana, opciones.captura), app.quit()))
    if opciones.medir:
        ventana.pausar_si_inactiva = False          # medir como si la estuvieras usando
        ventana.fondo.pausar(False, "inactiva")
        if opciones.minimizada:
            ventana.showMinimized()
        inicio = (time.perf_counter(), time.process_time())

        def informe():
            pared, cpu = time.perf_counter() - inicio[0], time.process_time() - inicio[1]
            print(f"CPU media del proceso: {100 * cpu / pared:.1f} % de un núcleo durante {pared:.0f} s "
                  f"(fondo animado: {'sí' if TEMA.fondo_animado else 'no'}, fondo: {ventana.modo_fondo}, "
                  f"{'minimizada' if ventana.isMinimized() else 'a la vista'})")
            app.quit()
        QTimer.singleShot(int(opciones.medir * 1000), informe)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
