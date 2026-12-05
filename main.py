"""control-gestos: reconoce gestos de la mano con la webcam y ejecuta acciones en el PC.

- Ventana con interfaz gráfica (PySide6) y un icono en la bandeja del sistema.
- Arranca DESACTIVADO: la cámara solo se enciende al activarlo.
- Atajos globales (por defecto): Ctrl+Alt+G activa/desactiva, Ctrl+Alt+Q cierra.
- Cerrar la ventana la deja en la bandeja; "Salir" en la bandeja cierra el programa.

Este archivo solo es la puerta de entrada y carga lo mínimo: primero mira si el programa ya
está abierto (entonces solo muestra su ventana, al momento) y solo si no lo está carga el
resto (nucleo/aplicacion.py). MediaPipe se carga más tarde, al encender la cámara.
"""
import sys

from PySide6.QtWidgets import QApplication

from sistema import instancia


def main():
    if "--comprobar" in sys.argv:   # autocomprobación del .exe (ver nucleo/comprobar.py)
        from nucleo.comprobar import comprobar
        posicion = sys.argv.index("--comprobar")
        sys.exit(comprobar(sys.argv[posicion + 1] if len(sys.argv) > posicion + 1 else None))
    if sys.platform == "win32":
        # Identidad propia en la barra de tareas: así Windows usa el icono del programa y no el de Python
        import ctypes
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("control-gestos")
        except (AttributeError, OSError):
            pass
    app = QApplication(sys.argv)
    app.setApplicationName("control-gestos")
    app.setQuitOnLastWindowClosed(False)  # cerrar la ventana no cierra el programa

    if "--cerrar" in sys.argv:   # acceso directo "Cerrar control-gestos" (programa instalado)
        from sistema.cerrar import cerrar
        cerrar(silencioso="--silencioso" in sys.argv)
        return

    huella = instancia.huella_codigo()
    if "--reinicio" in sys.argv:
        instancia.esperar_cierre(10)   # la copia anterior se está cerrando para que se abra esta
    if not instancia.preparar_arranque(huella):
        return  # ya estaba abierto: se ha mostrado su ventana

    from nucleo.aplicacion import arrancar   # lo pesado, solo si de verdad hay que arrancar
    arrancar(app, huella)


if __name__ == "__main__":
    main()
