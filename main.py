"""control-gestos: reconoce gestos de la mano con la webcam y ejecuta acciones en el PC.

- Ventana con interfaz gráfica (PySide6) y un icono en la bandeja del sistema.
- Arranca DESACTIVADO: la cámara solo se enciende al activarlo.
- Atajos globales (por defecto): Ctrl+Alt+G activa/desactiva, Ctrl+Alt+Q cierra.
- Cerrar la ventana la deja en la bandeja; "Salir" en la bandeja cierra el programa.
"""
import logging
import sys

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

import acciones
import config as configuracion
from atajos import Atajos
from interfaz.bandeja import Bandeja
from interfaz.estilos import hoja_de_estilos
from interfaz.ventana import VentanaPrincipal
from motor.camara_hilo import HiloCamara

NOMBRE_INSTANCIA = "control-gestos-instancia-unica"
RUTA_LOG = configuracion.CARPETA_DATOS / "control-gestos.log"

log = logging.getLogger("control-gestos")


def configurar_log():
    configuracion.CARPETA_DATOS.mkdir(exist_ok=True)
    manejadores = [logging.FileHandler(RUTA_LOG, mode="w", encoding="utf-8")]
    if sys.stderr is not None:  # con pythonw.exe no hay consola
        manejadores.append(logging.StreamHandler())
    logging.basicConfig(level=logging.INFO, handlers=manejadores,
                        format="%(asctime)s  %(message)s", datefmt="%H:%M:%S")


def avisar_a_instancia_abierta():
    """Si ya hay una copia abierta, le pide que muestre su ventana y devuelve True."""
    socket = QLocalSocket()
    socket.connectToServer(NOMBRE_INSTANCIA)
    if socket.waitForConnected(300):
        socket.write(b"mostrar")
        socket.waitForBytesWritten(300)
        socket.disconnectFromServer()
        return True
    return False


class Aplicacion(QObject):
    # Los atajos llegan desde el hilo de pynput; con señales pasan al hilo de la interfaz
    atajo_alternar = Signal()
    atajo_salir = Signal()

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.config = configuracion.cargar()
        interfaz = self.config["interfaz"]
        app.setStyleSheet(hoja_de_estilos(interfaz["tema"], interfaz["color"]))

        self.ventana = VentanaPrincipal(self.config)
        self.inicio = self.ventana.inicio
        self.bandeja = Bandeja(self.config)
        self.hilo = HiloCamara(self.config)
        self.aviso_bandeja_mostrado = False

        # Hilo de cámara -> interfaz
        self.hilo.fotograma.connect(self.inicio.mostrar_fotograma)
        self.hilo.deteccion.connect(self.inicio.mostrar_deteccion)
        self.hilo.gesto_disparado.connect(self.ejecutar_gesto)
        self.hilo.camara_encendida.connect(self.al_cambiar_estado)
        self.hilo.error.connect(self.al_error)

        # Página Gestos: los cambios se aplican al momento y se guardan poco después
        self.temporizador_guardar = QTimer(singleShot=True, interval=400)
        self.temporizador_guardar.timeout.connect(lambda: configuracion.guardar(self.config))
        self.ventana.gestos.cambiado.connect(self.temporizador_guardar.start)
        self.ventana.gestos.probar_accion.connect(self.probar_accion)
        acciones.al_desactivar = lambda: self.hilo.activar(False)

        # Asistente de gestos personalizados
        asistente = self.ventana.asistente
        self.camara_por_asistente = False
        self.hilo.fotograma.connect(asistente.al_fotograma)
        self.hilo.mano.connect(asistente.al_mano)
        self.hilo.camara_encendida.connect(asistente.al_cambiar_camara)
        asistente.pedir_camara.connect(self.camara_para_asistente)
        asistente.guardado.connect(self.al_guardar_gesto)
        self.ventana.gestos.pedir_regrabar.connect(self.regrabar_gesto)

        # Botones y menús -> acciones
        self.inicio.pedir_alternar.connect(self.alternar)
        self.bandeja.pedir_alternar.connect(self.alternar)
        self.bandeja.pedir_mostrar.connect(self.ventana.mostrar)
        self.bandeja.pedir_salir.connect(self.salir)
        self.ventana.cerrada_a_bandeja.connect(self.al_cerrar_ventana)

        # Atajos globales de teclado
        self.atajo_alternar.connect(self.alternar)
        self.atajo_salir.connect(self.salir)
        atajos = self.config["atajos"]
        self.atajos = Atajos({
            atajos["activar_desactivar"]: self.atajo_alternar.emit,
            atajos["salir"]: self.atajo_salir.emit,
        })

        # Segunda instancia -> mostrar esta ventana
        QLocalServer.removeServer(NOMBRE_INSTANCIA)  # por si quedó uno colgado
        self.servidor = QLocalServer()
        self.servidor.newConnection.connect(self._otra_instancia)
        self.servidor.listen(NOMBRE_INSTANCIA)

    def iniciar(self):
        self.hilo.start()
        self.atajos.iniciar()
        self.bandeja.show()
        if not self.config["interfaz"]["iniciar_minimizado"]:
            self.ventana.mostrar()
        log.info("control-gestos iniciado (desactivado)")

    # ---- Estado ----

    def alternar(self):
        self.camara_por_asistente = False  # a partir de ahora la cámara la controla el usuario
        self.hilo.activar(not self.hilo.esta_activo())

    def al_cambiar_estado(self, activo):
        self.inicio.mostrar_activo(activo)
        self.bandeja.mostrar_activo(activo)
        log.info("Reconocimiento %s", "ACTIVADO" if activo else "DESACTIVADO (cámara liberada)")

    def al_error(self, mensaje):
        log.error(mensaje)
        self.bandeja.showMessage("control-gestos", mensaje, Bandeja.Warning, 4000)

    # ---- Gestos ----

    def ejecutar_gesto(self, gesto_id):
        gesto = configuracion.buscar_gesto(self.config, gesto_id)
        if gesto is None or not gesto["activo"]:
            return
        if self.ventana.creando_gesto():
            log.info("%s reconocido, pero no se ejecuta: estás creando un gesto", gesto["nombre"])
            return
        resultado = acciones.ejecutar(gesto["accion"])
        texto = resultado or f"{acciones.nombre_accion(gesto['accion'])} (sin efecto)"
        self.inicio.anadir_historial(gesto["nombre"], texto)
        log.info("%s -> %s", gesto["nombre"], texto)

    # ---- Asistente ----

    def camara_para_asistente(self, encender):
        """El asistente necesita la cámara para grabar/probar; se apaga al salir si la encendió él."""
        if encender and not self.hilo.esta_activo():
            self.camara_por_asistente = True
            self.hilo.activar(True)
        elif not encender and self.camara_por_asistente:
            self.camara_por_asistente = False
            self.hilo.activar(False)

    def al_guardar_gesto(self, gesto_id):
        configuracion.guardar(self.config)
        log.info("Gesto guardado: %s", gesto_id)
        self.ventana.gestos.seleccionar(gesto_id)
        self.ventana.ir_a(1)

    def regrabar_gesto(self, gesto):
        self.ventana.ir_a(2)
        self.ventana.asistente.regrabar(gesto)

    def probar_accion(self, accion):
        # Pequeño retraso para que dé tiempo a soltar el ratón (p. ej. con Alt+Tab)
        QTimer.singleShot(300, lambda: self.inicio.anadir_historial(
            "Prueba", acciones.ejecutar(accion) or f"{acciones.nombre_accion(accion)} (sin efecto)"))

    # ---- Ventana, instancias y salida ----

    def al_cerrar_ventana(self):
        if not self.aviso_bandeja_mostrado:
            self.bandeja.showMessage("control-gestos",
                                     "Sigue funcionando en la bandeja del sistema.",
                                     Bandeja.Information, 3000)
            self.aviso_bandeja_mostrado = True

    def _otra_instancia(self):
        conexion = self.servidor.nextPendingConnection()
        conexion.readyRead.connect(lambda: (conexion.readAll(), self.ventana.mostrar()))

    def salir(self):
        log.info("Cerrando control-gestos")
        if self.temporizador_guardar.isActive():
            self.temporizador_guardar.stop()
            configuracion.guardar(self.config)
        self.atajos.detener()
        self.hilo.detener()  # libera la cámara y el modelo
        self.bandeja.hide()
        self.app.quit()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("control-gestos")
    app.setQuitOnLastWindowClosed(False)  # cerrar la ventana no cierra el programa

    if avisar_a_instancia_abierta():
        return  # ya estaba abierto: se ha mostrado su ventana

    configurar_log()
    aplicacion = Aplicacion(app)
    aplicacion.iniciar()
    app.exec()


if __name__ == "__main__":
    main()
