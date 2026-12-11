"""Genera las capturas del README (docs/capturas/*.png) (herramienta de desarrollo).

    .venv\\Scripts\\python -m herramientas.capturas
    .venv\\Scripts\\python -m herramientas.capturas --salida C:\\carpeta   (para revisar, sin tocar docs)

Usa la configuración POR DEFECTO en una carpeta temporal (no sale nada tuyo), una cámara
simulada y acciones falsas. Las capturas son solo de la ventana (lo que pinta Qt), sobre un
fondo neutro: nunca se fotografía la pantalla.
"""
import math
import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
SALIDA = RAIZ / "docs" / "capturas"


def opcion(nombre, defecto=None):
    return sys.argv[sys.argv.index(nombre) + 1] if nombre in sys.argv else defecto


def main():
    global SALIDA
    if "--salida" in sys.argv:
        SALIDA = Path(opcion("--salida"))
    if "--escala" in sys.argv:   # escalado de Windows (125 %, 150 %...) simulado
        import os
        os.environ["QT_SCALE_FACTOR"] = opcion("--escala")
    from interfaz import idioma
    if "--idioma" in sys.argv:
        cargar = idioma.cargar
        idioma.cargar = lambda codigo="auto": cargar(opcion("--idioma"))
    from nucleo import config as configuracion
    tmp = Path(tempfile.mkdtemp(prefix="control-gestos-capturas-"))
    for nombre, ruta in (("CARPETA_DATOS", tmp), ("RUTA_CONFIG", tmp / "config.json"),
                         ("RUTA_PERSONALIZADOS", tmp / "p.json"), ("RUTA_COPIA_V4", tmp / "c.json"),
                         ("RUTA_CONFIG_V1", tmp / "no.json"), ("RUTA_ESTADISTICAS", tmp / "e.json")):
        setattr(configuracion, nombre, ruta)
    from nucleo import acciones
    acciones.ejecutar = lambda accion: acciones.ACCIONES[accion["tipo"]]["nombre"]
    from PySide6.QtCore import QObject, QPointF, QTimer, Signal
    from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QRadialGradient
    from PySide6.QtWidgets import QApplication

    from nucleo import aplicacion as programa
    from sistema import inicio_windows
    inicio_windows.crear_accesos = lambda: []   # no tocar el escritorio ni el menú Inicio de verdad
    from herramientas.demo_tema import capturar

    class SinServidor(QObject):
        newConnection = Signal()

        @staticmethod
        def removeServer(nombre):
            pass

        def listen(self, nombre):
            return True

        UserAccessOption = 0

        def setSocketOptions(self, opciones):
            pass
    programa.QLocalServer = SinServidor
    app = QApplication(sys.argv[:1])
    a = programa.Aplicacion(app, "capturas")
    c = a.config
    c["interfaz"].update(tutorial_visto=True, idioma="es", color_propio="", paleta="Grafito", direccion="grafito")
    a.hilo.activar = lambda activo: None
    encendida = {"si": False}
    a.hilo.esta_activo = lambda: encendida["si"]   # la cámara simulada no enciende el hilo
    for gesto_id in ("pulgar_arriba", "pulgar_abajo", "victoria", "deslizar_derecha", "deslizar_izquierda"):
        configuracion.buscar_gesto(c, gesto_id)["activo"] = True
    # Estadísticas de ejemplo
    ahora = time.time()
    for i in range(60):
        g = ("pulgar_arriba", "victoria", "deslizar_derecha", "pulgar_abajo")[i % 4 if i % 3 else 0]
        a.estadisticas.registrar_uso(g, configuracion.buscar_gesto(c, g)["nombre"], ahora - (i % 9) * 86400 - (i % 7) * 3600)
    a.estadisticas.registrar_fallo("victoria")
    a.estadisticas.registrar_practica(True, 6)
    v = a.ventana
    v.pausar_si_inactiva = False
    SALIDA.mkdir(parents=True, exist_ok=True)

    imagen = QImage(640, 480, QImage.Format_RGB888)
    p = QPainter(imagen)
    fondo = QLinearGradient(0, 0, 640, 480)
    fondo.setColorAt(0, QColor("#6d5a4b"))
    fondo.setColorAt(1, QColor("#2d3440"))
    p.fillRect(imagen.rect(), fondo)
    luz = QRadialGradient(QPointF(330, 250), 170)
    luz.setColorAt(0, QColor("#d9a888"))
    luz.setColorAt(1, QColor(0, 0, 0, 0))
    p.fillRect(imagen.rect(), luz)
    p.end()
    base = (0.52, 0.80)
    puntos = [base] + [(base[0] + math.cos(math.radians(an - 90)) * l * k / 4 * 0.9, base[1] + math.sin(math.radians(an - 90)) * l * k / 4)
                       for an, l in [(-60, 0.2), (-25, 0.32), (-5, 0.35), (15, 0.33), (35, 0.27)] for k in range(1, 5)]

    def fotograma():
        a.hilo.fotograma.emit(imagen)
        a.hilo.mano.emit({"lectura": {"puntos": puntos, "mano": "derecha", "aspecto": 4 / 3}, "poses": {}})
        a.hilo.esqueletos.emit([{"mano": "derecha", "puntos": [(x, y, 0.0) for x, y in puntos],
                                 "opacidad": 1.0, "confianza": 0.95, "retenida": False}])
        a.hilo.calidad_imagen.emit({"brillo": 120, "avisos": []})
        a.hilo.deteccion.emit({"etiqueta": "Thumb_Up", "confianza": 0.92, "mano": "derecha", "dedos": 1, "fps": 30,
                               "progreso": ("pulgar_arriba", 0.62)})
    camara = QTimer(interval=33)
    camara.timeout.connect(fotograma)

    def encender(si):
        """Lo mismo que hace la aplicación cuando el hilo de la cámara se enciende o se apaga."""
        encendida["si"] = si
        a.al_cambiar_estado(si)

    def modo(nombre):
        c["interfaz"]["modo"] = nombre
        a.aplicar_apariencia()

    def foto(nombre):
        capturar(v, str(SALIDA / f"{nombre}.png"))

    if "--tutorial" in sys.argv:
        pasos = pasos_tutorial(a, v, c, encender, camara, foto)
    else:
        pasos = pasos_readme(a, v, c, encender, camara, foto, modo)

    def ejecutar(i=0):
        if i >= len(pasos):
            camara.stop()
            v.saliendo = True
            a.temporizador_guardar.stop()
            print(f"Capturas en {SALIDA}")
            app.quit()
            return
        funcion, espera = pasos[i]
        funcion()
        QTimer.singleShot(espera, lambda: ejecutar(i + 1))
    QTimer.singleShot(500, ejecutar)
    app.exec()


def pasos_tutorial(a, v, c, encender, camara, foto):
    """Cada paso del tutorial con la cámara simulada (y los estados que se pueden forzar)."""
    c["interfaz"].update(direccion=opcion("--direccion", "grafito"), modo=opcion("--modo", "claro"))
    ancho, alto = (int(n) for n in opcion("--tamano", "1180x780").split("x"))
    t = v.tutorial
    sufijo = "_".join(x for x in (opcion("--idioma", "es"), opcion("--direccion", "grafito"),
                                  opcion("--modo", "claro"), f"{ancho}x{alto}",
                                  ("x" + opcion("--escala")) if "--escala" in sys.argv else "") if x)

    def preparar():
        v.show()
        v.showNormal()
        v.setMinimumSize(1, 1)
        v.resize(ancho, alto)
        a.aplicar_apariencia()
        v.aplicar_tema()

    def ir(i):
        if i == 1 or not encender_hecho:
            encender_hecho.append(True)
            encender(True)
            camara.start()
        t._ir(i)

    encender_hecho = []
    pasos = [(preparar, 700), (lambda: (c["interfaz"].update(tutorial_visto=False), t.abrir()), 900)]
    for i, extra in enumerate(getattr(t, "ESTADOS_CAPTURA", None) or [None] * t.pila.count()):
        indice = i if extra is None else extra[0]
        nombre = f"tutorial_{i + 1:02d}" + ("" if extra is None or not extra[1] else f"_{extra[1]}")
        pasos.append((lambda n=indice: ir(n), 900))
        if extra is not None and extra[2]:
            pasos.append((lambda e=extra[2]: e(t), 900))
        pasos.append((lambda n=nombre: foto(f"{n}_{sufijo}"), 100))
    # Al terminar: la tarjeta «Primeros pasos» de Inicio
    pasos.append((lambda: (t.terminar(), camara.stop(), encender(False), v.ir_a("inicio")), 1200))
    pasos.append((lambda: foto(f"tutorial_inicio_primeros_pasos_{sufijo}"), 100))
    return pasos


def pasos_readme(a, v, c, encender, camara, foto, modo):
    return [
        (lambda: (v.show(), v.aplicar_tema(), modo("claro")), 600),
        (lambda: foto("inicio_apagado"), 100),
        (lambda: (encender(True), camara.start()), 400),
        (lambda: [a.hilo.gesto_disparado.emit("pulgar_arriba") for _ in range(2)] + [a.hilo.gesto_disparado.emit("victoria")], 1200),
        (lambda: foto("inicio_claro"), 100),
        (lambda: modo("oscuro"), 900),
        (lambda: foto("inicio_oscuro"), 100),
        (lambda: (modo("claro"), v.ir_a("gestos")), 1000),
        (lambda: foto("gestos"), 100),
        (lambda: (v.ir_a("crear"), v.asistente.nombre.setText("Rock"), v.asistente._al_siguiente()), 600),
        (lambda: v.asistente._empezar_cuenta_atras(3), 450),
        (lambda: foto("crear_gesto"), 100),
        (lambda: (v.asistente.al_salir(), v.ir_a("practica")), 300),
        (lambda: (v.practica.empezar(), a.hilo.gesto_disparado.emit(v.practica.juego.objetivo["id"])), 700),
        (lambda: foto("practica"), 100),
        (lambda: (v.practica.parar(), v.ir_a("estadisticas")), 1100),
        (lambda: foto("estadisticas"), 100),
        (lambda: (modo("oscuro"), v.ir_a("apariencia")), 1100),
        (lambda: foto("apariencia_oscuro"), 100),
        (lambda: (modo("claro"), v.ir_a("pantalla")), 1100),
        (lambda: foto("modo_pantalla"), 100),
        (lambda: (modo("claro"), v.ir_a("inicio"), v.paleta.abrir()), 600),
        (lambda: v.paleta.campo.setText("vol"), 500),
        (lambda: foto("paleta_comandos"), 100),
        (lambda: (v.paleta.cerrar(), a.abrir_chuleta()), 700),
        (lambda: foto("chuleta"), 100),
        (lambda: (v.chuleta.cerrar() if hasattr(v.chuleta, "cerrar") else v.chuleta.hide(), v.ir_a("ajustes"),
                  v.ajustes.mostrar_diagnostico({"fps": 30, "latencia_ms": 41, "confianza": 0.93, "perdidas": 2,
                                                 "rechazados": 1, "con_mano": 1.0}, (1280, 720))), 700),
        (lambda: foto("ajustes"), 100),
    ]


if __name__ == "__main__":
    main()
