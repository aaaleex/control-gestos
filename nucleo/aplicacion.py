"""La aplicación: une ventana, bandeja, atajos, hilo de cámara y servicios.

Se arranca desde main.py (en la carpeta del proyecto), que antes comprueba si el programa ya
estaba abierto para no cargar nada de esto en balde.

- Ventana con interfaz gráfica (PySide6) y un icono en la bandeja del sistema.
- Arranca DESACTIVADO: la cámara solo se enciende al activarlo.
- Atajos globales (por defecto): Ctrl+Alt+G activa/desactiva, Ctrl+Alt+Q cierra.
- Cerrar la ventana la deja en la bandeja; "Salir" en la bandeja cierra el programa.
"""
import ctypes
import logging
import os
import sys
import threading
import traceback

from PySide6.QtCore import QObject, QProcess, QTimer, Signal
from PySide6.QtNetwork import QLocalServer
from PySide6.QtWidgets import QApplication, QDialog

from nucleo import acciones, rutas
from nucleo import config as configuracion
from sistema import inicio_windows
from sistema import instancia
from sistema.atajos import Atajos, legible
from interfaz.bandeja import Bandeja
from interfaz.tema.logo import icono_logo
from interfaz.flotantes import AvisoFlotante, VistaFlotante
from interfaz.modo_pantalla import ModoPantalla
from interfaz.tema.estado import TEMA
from interfaz.tema.iconos import icono_de_gesto
from interfaz.ventana import VentanaPrincipal
from motor.camara_hilo import HiloCamara
from interfaz import idioma
from servicios import presets
from servicios import tutorial as tutorial_logica
from servicios.copias import Copias
from servicios.deshacer import Deshacer
from servicios.estadisticas import Estadisticas
from interfaz.idioma import nombre_accion, nombre_gesto, tr
from nucleo import perfiles_camara

NOMBRE_INSTANCIA = instancia.NOMBRE
RUTA_LOG = configuracion.CARPETA_DATOS / "control-gestos.log"

log = logging.getLogger("control-gestos")


def configurar_log():
    configuracion.CARPETA_DATOS.mkdir(parents=True, exist_ok=True)
    manejadores = [logging.FileHandler(RUTA_LOG, mode="w", encoding="utf-8")]
    if sys.stderr is not None:  # con pythonw.exe no hay consola
        manejadores.append(logging.StreamHandler())
    logging.basicConfig(level=logging.INFO, handlers=manejadores,
                        format="%(asctime)s  %(message)s", datefmt="%H:%M:%S")


def mostrar_error(texto):
    """Ventana de error de Windows: se ve aunque el programa no tenga consola."""
    ctypes.windll.user32.MessageBoxW(None, texto, "control-gestos", 0x10)


MAX_MENSAJE_INSTANCIA = 256   # «hola <huella>» ocupa unos 20 bytes

class Aplicacion(QObject):
    # Los atajos llegan desde el hilo de pynput; con señales pasan al hilo de la interfaz
    atajo_alternar = Signal()
    atajo_salir = Signal()
    atajo_modo = Signal()
    atajo_mano = Signal()
    atajo_siguiente = Signal()
    atajo_deshacer = Signal()
    atajo_chuleta = Signal()

    def __init__(self, app, huella=""):
        super().__init__()
        self.app = app
        self.huella = huella  # versión del código (para saber si otra copia es más nueva)
        # Copia de seguridad ANTES de cargar (y quizá migrar) la configuración
        self.copias = Copias(configuracion.CARPETA_DATOS)
        try:
            self.copias.crear()
        except OSError as error:
            log.error("No se ha podido hacer la copia de seguridad: %s", error)
        self.config = configuracion.cargar()
        idioma.cargar(self.config["interfaz"].get("idioma", "auto"))   # antes de crear la interfaz
        self.reiniciando = False
        self.hilo = HiloCamara(self.config)
        self.estadisticas = Estadisticas(configuracion.RUTA_ESTADISTICAS)
        self.deshacer = Deshacer(acciones.ejecutar)
        self.ventana = VentanaPrincipal(self.config, self.hilo.esta_activo, self.estadisticas, self.copias,
                                        configuracion.CARPETA_DATOS, RUTA_LOG)
        self.inicio = self.ventana.inicio
        self.bandeja = Bandeja(self.config)
        self.aviso = AvisoFlotante(self.config)
        self.vista = VistaFlotante(self.config)
        self.modo = ModoPantalla(self.config)
        acciones.acciones_propias = self.config["acciones_propias"]  # la misma lista, no una copia
        self.atajos = None
        self.aviso_bandeja_mostrado = False
        # Quién ha encendido la cámara por su cuenta (asistente, práctica, tutorial, modo
        # pantalla): la apaga al terminar, salvo que el usuario la haya activado
        self.camara_prestada = set()
        self.aplicar_apariencia()

        # Guardar poco después de cada cambio (agrupa los cambios seguidos de un deslizador)
        self.temporizador_guardar = QTimer(singleShot=True, interval=400)
        self.temporizador_guardar.timeout.connect(lambda: configuracion.guardar(self.config))
        # Las estadísticas se guardan cada poco si han cambiado (y al salir)
        self.estadisticas_cambiadas = False
        self.temporizador_estadisticas = QTimer(interval=15000)
        self.temporizador_estadisticas.timeout.connect(self._guardar_estadisticas)
        self.temporizador_estadisticas.start()
        # El botón Deshacer caduca solo: se revisa de vez en cuando
        self.temporizador_deshacer = QTimer(interval=5000)
        self.temporizador_deshacer.timeout.connect(self._actualizar_deshacer)
        self.temporizador_deshacer.start()

        self._conectar_hilo()
        self._conectar_paginas()
        self._conectar_bandeja_y_atajos()

        # Segunda instancia -> mostrar esta ventana
        QLocalServer.removeServer(NOMBRE_INSTANCIA)  # por si quedó uno colgado
        self.servidor = QLocalServer()
        # Solo procesos de este mismo usuario de Windows pueden conectarse (otro usuario del
        # mismo PC no puede mandarle «salir»)
        self.servidor.setSocketOptions(QLocalServer.UserAccessOption)
        self.servidor.newConnection.connect(self._otra_instancia)
        self.servidor.listen(NOMBRE_INSTANCIA)

    # ---------- Conexiones ----------

    def _conectar_hilo(self):
        h, asistente = self.hilo, self.ventana.asistente
        h.fotograma.connect(self.inicio.mostrar_fotograma)
        h.fotograma.connect(asistente.al_fotograma)
        h.fotograma.connect(self.vista.mostrar)
        h.deteccion.connect(self.inicio.mostrar_deteccion)
        h.mano.connect(asistente.al_mano)
        # El esqueleto lo dibuja cada vista en su propia capa, con los puntos suavizados
        # (si está activado en Apariencia)
        def con_esqueleto(esqueletos):
            return esqueletos if self.config["interfaz"]["esqueleto"] else []
        h.esqueletos.connect(lambda e: self.inicio.poner_esqueletos(con_esqueleto(e)))
        # En el asistente se ve siempre: son los puntos que se están grabando
        for vista in (asistente.camara_grabar, asistente.camara_probar):
            h.esqueletos.connect(lambda e, v=vista: v.poner_esqueletos(e) if v.isVisible() else None)
        h.esqueletos.connect(self.vista.poner_esqueletos)
        h.gesto_disparado.connect(self.ejecutar_gesto)
        h.camara_encendida.connect(self.al_cambiar_estado)
        h.camara_encendida.connect(asistente.al_cambiar_camara)
        h.camara_encendida.connect(self.vista.al_cambiar_camara)
        h.error.connect(self.al_error)
        # Panel de diagnóstico (Ajustes): cifras cada segundo; con la cámara apagada, vacío
        ajustes = self.ventana.ajustes
        h.diagnostico.connect(lambda datos: ajustes.mostrar_diagnostico(datos, self.hilo.resolucion_real))
        # Barra de estado de la ventana: el estado real del motor (ver actualizar_bandeja) y
        # los fps al ritmo de los textos de Inicio; modo pantalla y captura del escritorio
        estado = self.ventana.estado
        self.inicio.fps_cambiado.connect(estado.poner_fps)
        h.error.connect(lambda _texto: estado.poner_camara("error"))
        h.camara_encendida.connect(lambda encendida: encendida or ajustes.mostrar_diagnostico(None))
        # Práctica y tutorial
        practica, tutorial = self.ventana.practica, self.ventana.tutorial
        h.fotograma.connect(practica.al_fotograma)
        h.esqueletos.connect(lambda e: practica.poner_esqueletos(con_esqueleto(e)))
        h.camara_encendida.connect(practica.al_cambiar_camara)
        h.fotograma.connect(tutorial.al_fotograma)
        h.mano.connect(tutorial.al_mano)
        h.esqueletos.connect(tutorial.poner_esqueletos)
        h.calidad_imagen.connect(tutorial.al_calidad)
        h.camara_encendida.connect(tutorial.al_cambiar_camara)
        h.error.connect(tutorial.al_error)
        # Modo pantalla
        # (sin imagen de la cámara: solo la mano; recortada solo si se pide ese estilo)
        h.mano.connect(self.modo.al_mano)
        h.esqueletos.connect(self.modo.al_esqueletos)
        h.recorte.connect(self.modo.al_recorte)
        self.modo.recorte_pedido.connect(lambda si: setattr(self.hilo, "recortar", si))
        h.camara_encendida.connect(lambda encendida: encendida or self.modo.desactivar())
        # Página Modo pantalla: imagen con la zona, distancia de la mano y calidad de la imagen
        pagina = self.ventana.modo_pantalla
        h.mano.connect(pagina.al_mano)
        h.fotograma.connect(pagina.al_fotograma)
        h.calidad_imagen.connect(pagina.al_calidad_imagen)
        h.camara_ajustada.connect(pagina.camara_ajustada)
        h.camara_encendida.connect(lambda encendida: encendida and self._perfil_camara())

    def _conectar_paginas(self):
        guardar = self.temporizador_guardar.start
        v = self.ventana
        self.inicio.pedir_alternar.connect(self.alternar)
        self.inicio.pedir_gestos.connect(lambda: v.ir_a(1))
        self.inicio.pedir_deshacer.connect(self.deshacer_ultima)
        v.pedir_deshacer.connect(self.deshacer_ultima)

        v.practica.pedir_camara.connect(lambda encender: self.camara_para("practica", encender))
        v.practica.resultado.connect(self._resultado_practica)
        v.tutorial.pedir_camara.connect(lambda encender: self.camara_para("tutorial", encender))
        v.tutorial.preset_elegido.connect(self.aplicar_preset)
        v.tutorial.terminado.connect(self._tutorial_terminado)
        v.tutorial.cambiar_camara.connect(self._tutorial_cambiar_camara)
        v.tutorial.progreso_cambiado.connect(guardar)
        v.tutorial.empezar_a_usar.connect(self._empezar_a_usar)
        v.tutorial.ir_a.connect(v.ir_a)
        v.ajustes.pedir_practicar.connect(v.tutorial.practicar)
        self.inicio.pedir_pantalla.connect(self._primeros_pasos_ir)
        self.inicio.primeros_pasos_cerrados.connect(self._cerrar_primeros_pasos)
        v.pagina_cambiada.connect(lambda clave: clave == "estadisticas" and self.primer_paso("estadisticas"))
        v.paleta.elegido.connect(self.ir_a_destino)
        if v.estadisticas is not None:
            v.estadisticas.borradas.connect(self._guardar_estadisticas_ya)

        v.gestos.cambiado.connect(guardar)
        v.gestos.cambiado.connect(self.inicio.actualizar_activos)
        v.gestos.probar_accion.connect(self.probar_accion)
        v.gestos.pedir_regrabar.connect(self.regrabar_gesto)
        v.gestos.pausar_atajos.connect(self.pausar_atajos)
        v.asistente.pausar_atajos.connect(self.pausar_atajos)

        v.asistente.pedir_camara.connect(self.camara_para_asistente)
        v.asistente.guardado.connect(self.al_guardar_gesto)

        v.acciones.cambiado.connect(guardar)
        v.acciones.cambiado.connect(self.inicio.actualizar_activos)
        v.acciones.cambiado.connect(v.gestos.refrescar_textos)
        v.acciones.probar.connect(self.probar_accion)
        v.acciones.pausar_atajos.connect(self.pausar_atajos)

        v.modo_pantalla.alternar.connect(self.modo.alternar)
        v.modo_pantalla.ajustar_camara.connect(self.hilo.ajustar_camara)
        v.modo_pantalla.cambiado.connect(guardar)
        v.modo_pantalla.cambiado.connect(lambda: perfiles_camara.guardar(self.config["modo_pantalla"]))
        v.modo_pantalla.opciones_cambiadas.connect(self.modo.opciones_cambiadas)
        v.modo_pantalla.calibrar.connect(self.modo.calibrar)
        v.modo_pantalla.cancelar_calibracion.connect(self.modo.cancelar_calibracion)
        self.modo.calibracion_cambiada.connect(v.modo_pantalla.mostrar_calibracion)
        v.modo_pantalla.calibrar_pellizco.connect(self.modo.calibrar_pellizco)
        v.modo_pantalla.cancelar_pellizco.connect(self.modo.cancelar_calibracion_pellizco)
        self.modo.pellizco_calibrado.connect(v.modo_pantalla.mostrar_pellizco)
        v.apariencia.mano_cambiada.connect(self.modo.opciones_cambiadas)
        self.modo.cambiado.connect(self.al_cambiar_modo)
        self.modo.superposicion.captura_cambiada.connect(v.estado.poner_captura)
        self.modo.pedir_camara.connect(self.camara_para_modo)

        v.apariencia.cambiado.connect(guardar)
        v.apariencia.aplicar.connect(self.aplicar_apariencia)
        v.apariencia.probar_aviso.connect(self.probar_aviso)
        # Editor «Liquid Glass»: un único tema para la mano, el puntero y la interfaz
        v.editor_cristal.cambiado.connect(guardar)
        v.editor_cristal.aplicar.connect(self.aplicar_apariencia)
        v.editor_cristal.mano_cambiada.connect(self.modo.opciones_cambiadas)
        v.editor_cristal.mano_cambiada.connect(v.apariencia.cargar)
        v.apariencia.cambiado.connect(v.editor_cristal.cargar)

        v.ajustes.cambiado.connect(guardar)
        v.ajustes.atajos_cambiados.connect(self.crear_atajos)
        v.ajustes.pausar_atajos.connect(self.pausar_atajos)
        v.ajustes.reiniciar_camara.connect(self.hilo.reiniciar_reconocedor)
        v.ajustes.restablecer.connect(self.restablecer)
        v.ajustes.pedir_reinicio.connect(self.reiniciar)
        v.ajustes.restaurar_copia.connect(self.restaurar_copia)

        acciones.al_desactivar = lambda: self.hilo.activar(False)

    def _conectar_bandeja_y_atajos(self):
        self.bandeja.pedir_alternar.connect(self.alternar)
        self.bandeja.pedir_mostrar.connect(self.ventana.mostrar)
        self.bandeja.pedir_salir.connect(self.salir)
        self.bandeja.pedir_pantalla.connect(lambda clave: (self.ventana.mostrar(), self.ventana.ir_a(clave)))
        self.ventana.pagina_cambiada.connect(lambda _: self.actualizar_bandeja())
        self.ventana.cerrada_a_bandeja.connect(self.al_cerrar_ventana)
        self.ventana.pedir_salir.connect(self.salir)
        self.ventana.ajuste_cambiado.connect(self.temporizador_guardar.start)
        self.atajo_alternar.connect(self.alternar)
        self.atajo_salir.connect(self.salir)
        self.atajo_modo.connect(self.modo.alternar)
        self.atajo_mano.connect(self.alternar_mano)
        self.atajo_siguiente.connect(self.modo.siguiente_pantalla)
        self.atajo_deshacer.connect(self.deshacer_ultima)
        self.atajo_chuleta.connect(self.abrir_chuleta)
        self.bandeja.pedir_chuleta.connect(self.abrir_chuleta)

    def iniciar(self):
        self.hilo.start()
        self.crear_atajos()
        self.bandeja.show()
        # Monitores que se conectan o desconectan: la ventana y el modo pantalla se recolocan
        # solos, sin reiniciar (con un pequeño retraso: Windows avisa varias veces seguidas)
        self._recolocar = QTimer(self, singleShot=True, interval=700, timeout=self.al_cambiar_pantallas)
        self.app.screenAdded.connect(lambda _s: self._recolocar.start())
        self.app.screenRemoved.connect(lambda _s: self._recolocar.start())
        if not self.config["interfaz"]["iniciar_minimizado"]:
            self.ventana.mostrar()
            self.ventana.aplicar_tema()  # ya existe en Windows: poner su fondo de cristal
            if not self.config["interfaz"]["tutorial_visto"]:
                QTimer.singleShot(600, self.ventana.tutorial.abrir)
        if not configuracion.RUTA_MODELO.exists():
            QTimer.singleShot(900, self._avisar_modelo)
        self._crear_accesos_la_primera_vez()
        if self.config["actualizaciones"]["avisar"]:
            QTimer.singleShot(8000, self._buscar_actualizaciones)   # sin estorbar al arrancar
        log.info("control-gestos iniciado (desactivado)")

    # ---------- Actualizaciones (solo si el usuario lo ha activado en Ajustes) ----------

    def _buscar_actualizaciones(self):
        """Como mucho una vez al día. Solo avisa; nunca descarga ni instala nada."""
        from datetime import date
        from servicios.actualizaciones import BuscadorActualizaciones
        from version import __version__
        opciones = self.config["actualizaciones"]
        hoy = date.today().isoformat()
        if not opciones["avisar"] or opciones["ultima_comprobacion"] == hoy:
            return
        self.buscador_actualizaciones = BuscadorActualizaciones(__version__, self)
        self.buscador_actualizaciones.encontrada.connect(lambda v: self._actualizacion_encontrada(v, hoy))
        self.buscador_actualizaciones.fallo.connect(lambda e: log.info("No se ha podido buscar actualizaciones: %s", e))
        self.buscador_actualizaciones.start()

    def _actualizacion_encontrada(self, version, hoy):
        import webbrowser
        from servicios.actualizaciones import URL_DESCARGAS
        opciones = self.config["actualizaciones"]
        opciones["ultima_comprobacion"] = hoy
        if version is not None and version["version"] != opciones["avisada"]:
            opciones["avisada"] = version["version"]
            log.info("Hay una versión nueva: %s", version["version"])
            self.ventana.notificacion.mostrar(
                tr("Hay una versión nueva de control-gestos: {v}. Descárgala desde la web e instálala encima; "
                   "tus gestos y ajustes se conservan.", v=version["version"]),
                [(tr("Abrir la web"), "external-link", lambda: webbrowser.open(URL_DESCARGAS))], "actualizacion")
        configuracion.guardar(self.config)

    def _crear_accesos_la_primera_vez(self):
        """Accesos directos en el escritorio y el menú Inicio, solo la primera vez
        (si luego los borras, no vuelven a aparecer; se pueden crear en Ajustes).
        Con el programa instalado los crea el instalador (respetando lo que elijas en él)."""
        interfaz = self.config["interfaz"]
        if interfaz["accesos_creados"] or rutas.CONGELADO:
            return
        try:
            inicio_windows.crear_accesos()
            log.info("Accesos directos creados en el escritorio y el menú Inicio")
        except Exception as error:
            log.error("No se han podido crear los accesos directos: %s", error)
        interfaz["accesos_creados"] = True
        configuracion.guardar(self.config)

    # ---------- Atajos globales ----------

    def crear_atajos(self):
        """(Re)registra los atajos globales con los valores de la configuración."""
        self.pausar_atajos(True)
        atajos = self.config["atajos"]
        try:
            self.atajos = Atajos({
                atajos["activar_desactivar"]: self.atajo_alternar.emit,
                atajos["salir"]: self.atajo_salir.emit,
                atajos["modo_pantalla"]: self.atajo_modo.emit,
                atajos["mostrar_mano"]: self.atajo_mano.emit,
                atajos["pantalla_siguiente"]: self.atajo_siguiente.emit,
                atajos["deshacer"]: self.atajo_deshacer.emit,
                atajos["chuleta"]: self.atajo_chuleta.emit,
            })
            self.atajos.iniciar()
        except ValueError as error:
            self.atajos = None
            self.al_error(tr("Atajo no válido: {error}", error=error))
        self.inicio.poner_atajo(legible(atajos["activar_desactivar"]))

    def pausar_atajos(self, pausar):
        """Mientras se captura un atajo nuevo, los globales no deben dispararse."""
        if pausar and self.atajos:
            self.atajos.detener()
            self.atajos = None
        elif not pausar and self.atajos is None:
            self.crear_atajos()

    # ---------- Estado ----------

    def alternar(self):
        if not self.hilo.esta_activo() and not configuracion.RUTA_MODELO.exists():
            self._avisar_modelo()   # sin el modelo no se puede reconocer nada
            return
        # a partir de ahora la cámara la controla el usuario
        self.camara_prestada.clear()
        encender = not self.hilo.esta_activo()
        if encender:
            self.ventana.estado.poner_camara("iniciando")
            self.inicio.empezar_carga()
        self.hilo.activar(encender)

    def al_cambiar_estado(self, activo):
        if activo:
            self.ventana.notificacion.ocultar("camara")   # ya funciona: fuera el aviso
        self.inicio.mostrar_activo(activo)
        self.actualizar_bandeja(motor_cambiado=True)
        log.info("Reconocimiento %s", "ACTIVADO" if activo else "DESACTIVADO (cámara liberada)")

    def acciones_en_pausa(self):
        """¿Se reconocen gestos pero sin ejecutar acciones? (creando un gesto, practicando...)"""
        return self.ventana.sin_acciones() or self.modo.activo

    def estado_motor(self):
        """"apagado" (cámara apagada), "pausado" (reconoce sin ejecutar acciones) o "activo"."""
        if not self.hilo.esta_activo():
            return "apagado"
        return "pausado" if self.acciones_en_pausa() else "activo"

    def actualizar_bandeja(self, motor_cambiado=False):
        """El estado del motor en la bandeja y en la píldora de la barra de título (los dos a
        la vez: así nunca dicen cosas distintas)."""
        estado = self.estado_motor()
        self.bandeja.poner_estado(estado)
        pildora = {"apagado": "apagada", "pausado": "pausada", "activo": "activa"}[estado]
        transitorio = self.ventana.estado.camara in ("iniciando", "error")
        if pildora != "apagada" or motor_cambiado or not transitorio:
            self.ventana.estado.poner_camara(pildora)

    def al_error(self, mensaje):
        """Un problema: aviso dentro de la ventana con botones para arreglarlo (o en la bandeja)."""
        log.error(mensaje)
        texto, botones, clave = self._explicar_error(mensaje)
        if self.ventana.isVisible() and not self.ventana.isMinimized():
            self.ventana.notificacion.mostrar(texto, botones, clave)
        else:
            self.bandeja.showMessage("control-gestos", texto, Bandeja.Warning, 5000)

    def _explicar_error(self, mensaje):
        """(texto para la persona, [(botón, icono, qué hace)], tipo de problema)"""
        reintentar = (tr("Reintentar"), "refresh-cw", lambda: self.hilo.activar(True))
        ajustes_camara = (tr("Ajustes de cámara"), "settings", lambda: self.ventana.ir_a("ajustes"))
        if mensaje.startswith("No se pudo abrir la cámara"):
            return (tr("No se puede abrir la cámara. Puede que otra aplicación la esté usando (Teams, Zoom…) "
                       "o que no sea la cámara correcta."), [reintentar, ajustes_camara], "camara")
        if "dejado de enviar imagen" in mensaje:
            return tr("La cámara ha dejado de enviar imagen."), [reintentar, ajustes_camara], "camara"
        if "imagen negra" in mensaje:
            return (tr("La cámara envía imagen negra: ¿está tapada o desactivada con la tecla de cámara del "
                       "portátil?"), [reintentar], "camara")
        if mensaje.startswith(("Atajo no válido", tr("Atajo no válido: {error}", error="").strip())):
            return mensaje, [(tr("Revisar los atajos"), "keyboard", lambda: self.ventana.ir_a("ajustes"))], "atajo"
        return mensaje, [(tr("Abrir el registro"), "file-text", lambda: os.startfile(str(RUTA_LOG)))], "otro"

    def _avisar_modelo(self):
        carpeta = configuracion.RUTA_MODELO.parent
        self.ventana.notificacion.mostrar(
            tr("Falta el modelo de reconocimiento (models/gesture_recognizer.task). Sin él no se pueden "
               "reconocer gestos: descárgalo como explica el README."),
            [(tr("Abrir la carpeta"), "folder", lambda: os.startfile(str(carpeta)) if carpeta.exists() else None)],
            "modelo")
        log.error("No se encuentra el modelo: %s", configuracion.RUTA_MODELO)

    # ---------- Reiniciar (idioma, restaurar una copia) ----------

    def reiniciar(self, guardar=True):
        """Vuelve a abrir el programa (la copia nueva espera a que esta se cierre)."""
        if guardar:
            configuracion.guardar(self.config)
        self.reiniciando = True
        programa, argumentos = rutas.orden_abrir("--reinicio")
        QProcess.startDetached(programa, argumentos, str(rutas.CARPETA_PROGRAMA))
        log.info("Reiniciando control-gestos")
        self.salir(guardar=guardar)

    def restaurar_copia(self, nombre):
        try:
            self.temporizador_guardar.stop()
            self.copias.restaurar(nombre)
            log.info("Copia restaurada: %s", nombre)
        except OSError as error:
            self.ventana.notificacion.mostrar(tr("No se ha podido restaurar la copia: {error}", error=error))
            return
        self.reiniciar(guardar=False)   # ¡no guardar encima de lo restaurado!

    # ---------- Gestos ----------

    def ejecutar_gesto(self, gesto_id):
        gesto = configuracion.buscar_gesto(self.config, gesto_id)
        if gesto is None or not gesto["activo"]:
            return
        if gesto.get("revisar") and acciones.necesita_revision(gesto["accion"]):
            # Importado y sin confirmar (solo pasa si se editó config.json a mano): no se ejecuta
            log.warning("%s está por revisar: no se ejecuta su acción", gesto["nombre"])
            return
        if self.ventana.practicando():
            self.ventana.practica.gesto_hecho(gesto_id)   # en la práctica, el gesto va al juego
            return
        if self.ventana.sin_acciones():
            log.info("%s reconocido, pero no se ejecuta (creando un gesto o en el tutorial)", gesto["nombre"])
            return
        if self.modo.activo:
            return  # en el modo pantalla la mano controla el ratón: nada de acciones
        contexto = self.deshacer.antes_de_ejecutar(gesto["accion"])
        resultado = acciones.ejecutar(gesto["accion"])
        texto = tr(resultado) if resultado else tr("{accion} (sin efecto)", accion=nombre_accion(gesto["accion"]))
        self.deshacer.registrar(gesto["accion"], gesto_id, contexto, resultado)
        self.estadisticas.registrar_uso(gesto_id, gesto["nombre"])
        self.primer_paso("probar_gesto")
        self.estadisticas_cambiadas = True
        self.inicio.anadir_historial(nombre_gesto(gesto), texto, icono_de_gesto(gesto), bool(resultado))
        self._actualizar_deshacer()
        if resultado:
            self.aviso.mostrar(tr(resultado), nombre_gesto(gesto), icono_de_gesto(gesto))
        # En el registro, solo el tipo de acción: nunca el texto escrito, el comando ni la web
        # (el registro se adjunta a veces al informar de un fallo)
        log.info("%s -> %s (%s)", gesto["nombre"], gesto["accion"]["tipo"], "hecho" if resultado else "sin efecto")

    # ---------- Deshacer, estadísticas, práctica y tutorial ----------

    def deshacer_ultima(self):
        hecho = self.deshacer.deshacer()
        if hecho is None:
            self.aviso.mostrar(tr("No hay nada que deshacer"), tr("Solo se deshacen acciones como volumen o ventanas"), "undo-2")
        else:
            texto, gesto_id, rapido = hecho
            if rapido and gesto_id:   # deshacerlo enseguida = el gesto se disparó sin querer
                self.estadisticas.registrar_fallo(gesto_id)
                self.estadisticas_cambiadas = True
            self.inicio.anadir_historial(tr("Deshacer"), texto, "undo-2", True)
            self.aviso.mostrar(tr(texto), tr("Deshecho"), "undo-2")
            log.info("Deshecho: %s", texto)
        self._actualizar_deshacer()

    def _actualizar_deshacer(self):
        self.inicio.poner_deshacer(self.deshacer.disponible(), self.deshacer.descripcion(),
                                   legible(self.config["atajos"]["deshacer"]))

    def _resultado_practica(self, acierto, racha):
        self.estadisticas.registrar_practica(acierto, racha)
        self.estadisticas_cambiadas = True

    def _guardar_estadisticas(self):
        if self.estadisticas_cambiadas:
            self.estadisticas_cambiadas = False
            try:
                self.estadisticas.guardar()
            except OSError as error:
                log.error("No se han podido guardar las estadísticas: %s", error)

    def _guardar_estadisticas_ya(self):
        self.estadisticas_cambiadas = True
        self._guardar_estadisticas()

    def aplicar_preset(self, clave):
        activados = presets.aplicar(self.config, clave)
        configuracion.guardar(self.config)
        self.ventana.gestos.rellenar(animar=False)
        self.inicio.actualizar_activos()
        log.info("Perfil «%s» aplicado: %s", clave, ", ".join(activados))

    def _tutorial_terminado(self):
        self.config["interfaz"]["tutorial_visto"] = True
        self.temporizador_guardar.start()
        self.actualizar_bandeja()
        self.inicio.primeros.actualizar()

    def _tutorial_cambiar_camara(self, indice):
        """El tutorial prueba otra cámara: la misma que se elige en Ajustes."""
        self.config["camara"]["indice"] = indice
        self.temporizador_guardar.start()
        self.hilo.reiniciar_reconocedor()
        self.camara_para("tutorial", True)

    def _empezar_a_usar(self):
        """«Empezar a usarlo»: la cámara que encendió el tutorial pasa a ser del usuario."""
        self.camara_prestada.discard("tutorial")
        if not self.hilo.esta_activo():
            self.alternar()
        else:
            self.camara_prestada.clear()

    # ---------- Primeros pasos (Inicio) ----------

    def primer_paso(self, clave):
        interfaz = self.config["interfaz"]
        if not tutorial_logica.primeros_pasos(interfaz)["visible"]:
            return
        if tutorial_logica.marcar_paso(interfaz, clave):
            self.temporizador_guardar.start()
            self.inicio.primeros.actualizar(recien_completada=tutorial_logica.completos(
                tutorial_logica.primeros_pasos(interfaz)))

    def _primeros_pasos_ir(self, clave):
        if clave == "inicio":
            if not self.hilo.esta_activo():
                self.alternar()
        else:
            self.ventana.ir_a(clave)

    def _cerrar_primeros_pasos(self):
        tutorial_logica.cerrar_primeros_pasos(self.config["interfaz"])
        self.temporizador_guardar.start()

    def abrir_chuleta(self):
        self.ventana.mostrar()
        self.ventana.chuleta.abrir()

    def probar_aviso(self):
        self.aviso.mostrar(tr("Así se verá el aviso"), tr("Gesto de ejemplo"), "bell")

    def ir_a_destino(self, destino):
        """Lo elegido en la paleta de comandos."""
        tipo, valor = destino
        if tipo == "pantalla":
            self.ventana.ir_a(valor)
        elif tipo == "gesto":
            self.ventana.editar_gesto(valor)
        elif valor == "alternar":
            self.alternar()
        elif valor == "modo_pantalla":
            self.modo.alternar()
        elif valor == "chuleta":
            self.ventana.chuleta.abrir()
        elif valor == "deshacer":
            self.deshacer_ultima()
        elif valor == "tutorial":
            self.ventana.tutorial.abrir()
        elif valor == "practicar_gestos":
            self.ventana.tutorial.practicar()
        elif valor == "probar_aviso":
            self.probar_aviso()

    def camara_para(self, origen, encender):
        """Una pantalla necesita la cámara un rato; se apaga al terminar si la encendió ella."""
        if encender:
            if not self.hilo.esta_activo():
                self.camara_prestada.add(origen)
                self.hilo.activar(True)
        elif origen in self.camara_prestada:
            self.camara_prestada.discard(origen)
            if not self.camara_prestada:
                self.hilo.activar(False)

    def probar_accion(self, accion):
        # Pequeño retraso para que dé tiempo a soltar el ratón (p. ej. con Alt+Tab)
        def probar():
            resultado = acciones.ejecutar(accion)
            texto = tr(resultado) if resultado else tr("{accion} (sin efecto)", accion=nombre_accion(accion))
            self.inicio.anadir_historial(tr("Prueba"), texto, "play", bool(resultado))
        QTimer.singleShot(300, probar)

    # ---------- Modo pantalla ----------

    def camara_para_modo(self, encender):
        self.camara_para("modo", encender)

    def alternar_mano(self):
        """Atajo: mostrar u ocultar la mano proyectada del modo pantalla."""
        if not self.modo.activo:
            return
        visible = self.modo.alternar_mano()
        atajo = legible(self.config["atajos"]["mostrar_mano"])
        self.aviso.mostrar(tr("Mano visible") if visible else tr("Mano oculta"),
                           tr("{atajo} para mostrarla u ocultarla", atajo=atajo), "eye")
        configuracion.guardar(self.config)

    def al_cambiar_pantallas(self):
        log.info("Pantallas cambiadas: %s", [s.name() for s in self.app.screens()])
        self.ventana.pantallas_cambiadas()
        if hasattr(self.modo, "pantallas_cambiadas"):
            self.modo.pantallas_cambiadas()

    def _perfil_camara(self):
        """Cámara abierta: recupera su zona, espejo y pellizco (o los apunta, si es nueva)."""
        op = self.config["modo_pantalla"]
        nombre = perfiles_camara.clave(self.config["camara"]["indice"], self.hilo.resolucion_real)
        recuperado = perfiles_camara.aplicar(op, nombre)
        pagina = self.ventana.modo_pantalla
        pagina.mostrar_zona()
        pagina.mostrar_perfil(tr("Perfil de esta cámara ({nombre}): {estado}.", nombre=nombre,
                                 estado=tr("recuperado") if recuperado else tr("nuevo")))
        self.modo.opciones_cambiadas()

    def al_cambiar_modo(self, activo):
        self.ventana.modo_pantalla.mostrar_activo(activo)
        self.ventana.estado.poner_modo(activo)
        self.actualizar_bandeja()
        log.info("Modo pantalla %s", "ACTIVADO" if activo else "desactivado")

    # ---------- Asistente ----------

    def camara_para_asistente(self, encender):
        """El asistente necesita la cámara para grabar/probar; se apaga al salir si la encendió él."""
        self.camara_para("asistente", encender)

    def al_guardar_gesto(self, gesto_id):
        self.primer_paso("crear_gesto")
        configuracion.guardar(self.config)
        self.inicio.actualizar_activos()
        log.info("Gesto guardado: %s", gesto_id)
        self.ventana.gestos.seleccionar(gesto_id)
        self.ventana.ir_a(1)

    def regrabar_gesto(self, gesto):
        self.ventana.ir_a(2)
        self.ventana.asistente.regrabar(gesto)

    # ---------- Apariencia y ajustes ----------

    def aplicar_apariencia(self):
        """Aplica al momento el tema (modo, color, cristal...) y las ventanas flotantes."""
        interfaz = self.config["interfaz"]
        TEMA.configurar(interfaz)
        from interfaz import esqueleto_estilos
        from nucleo.esqueleto_temas import opciones_de_config
        esqueleto_estilos.poner_actuales(opciones_de_config(interfaz.get("esqueleto_estilo")))
        interfaz["color"] = TEMA.acento  # color en uso: lo leen el esqueleto del modo pantalla y la bandeja
        # Los diálogos antiguos miran esta propiedad para poner su barra de título oscura
        self.app.setProperty("tema", "cristal" if TEMA.claro else "cristal_oscuro")
        TEMA.aplicar()   # hoja de estilos, componentes y fondo de la ventana
        self.inicio.mostrar_activo(self.hilo.esta_activo())
        self.actualizar_bandeja()
        self.vista.actualizar()
        self.ventana.apariencia.aplicar_tema()

    def restablecer(self):
        configuracion.restablecer(self.config)
        configuracion.guardar(self.config)
        self.crear_atajos()
        self.hilo.reiniciar_reconocedor()
        self.aplicar_apariencia()
        self.ventana.apariencia.cargar()
        self.ventana.ajustes.cargar()
        self.inicio.actualizar_activos()
        log.info("Valores restablecidos")

    # ---------- Ventana, instancias y salida ----------

    def al_cerrar_ventana(self):
        if not self.aviso_bandeja_mostrado:
            self.bandeja.showMessage("control-gestos",
                                     tr("Sigue funcionando en la bandeja del sistema."),
                                     Bandeja.Information, 3000)
            self.aviso_bandeja_mostrado = True

    def _otra_instancia(self):
        """Mensajes de otra copia que se está abriendo, o de cerrar.bat. Solo se entienden
        «hola <huella>», «salir» y «ping» (lo demás se ignora), y nunca se ejecuta nada que
        llegue en el mensaje: como mucho, mostrar la ventana o cerrar el programa."""
        conexion = self.servidor.nextPendingConnection()

        def al_recibir():
            mensaje = bytes(conexion.read(MAX_MENSAJE_INSTANCIA)).decode(errors="ignore")
            conexion.readAll()   # lo que sobre, fuera
            if mensaje.startswith("hola"):
                if mensaje.split(" ", 1)[-1] == self.huella:
                    conexion.write(b"ok")       # misma versión: me muestro y no se abre otra
                    self.ventana.mostrar()
                else:
                    conexion.write(b"me cierro")  # se abre una versión más nueva
                    log.info("Se abre una versión más nueva: esta se cierra")
                    QTimer.singleShot(200, self.salir)
            elif mensaje == "salir":
                conexion.write(b"adios")
                QTimer.singleShot(200, self.salir)
            elif mensaje == "ping":
                conexion.write(b"pong")
            conexion.flush()

        conexion.readyRead.connect(al_recibir)

    def salir(self, guardar=True):
        if self.ventana.saliendo:
            return  # ya se está cerrando
        log.info("Cerrando control-gestos")
        # Al salir, Qt cierra todas las ventanas: la principal no debe preguntar ni esconderse
        self.ventana.saliendo = True
        if self.temporizador_guardar.isActive():
            self.temporizador_guardar.stop()
            if guardar:
                configuracion.guardar(self.config)
        self._guardar_estadisticas()
        self.pausar_atajos(True)
        self.modo.desactivar()  # suelta el ratón si estaba pulsado
        self.hilo.detener()  # libera la cámara y el modelo
        self.bandeja.hide()
        self.vista.hide()
        self.aviso.hide()
        # Un diálogo abierto (elegir juego, examinar, una pregunta...) tiene su propio bucle
        # de espera y retendría el cierre: se cierran primero
        for ventana in QApplication.topLevelWidgets():
            if isinstance(ventana, QDialog) and ventana.isVisible():
                ventana.reject()
        # Seguro: si aun así algo retuviera el cierre, el proceso termina igualmente
        # (la cámara ya está liberada y la configuración guardada)
        vigilante = threading.Timer(4.0, os._exit, args=(0,))
        vigilante.daemon = True
        vigilante.start()
        self.ventana.close()
        self.app.quit()


def arrancar(app, huella):
    """Crea la aplicación y la deja funcionando (main.py ya ha comprobado que no hay otra copia)."""
    app.setWindowIcon(icono_logo())
    try:
        configurar_log()
        aplicacion = Aplicacion(app, huella)
        aplicacion.iniciar()
    except Exception:
        # Sin consola no se vería nada: se avisa con una ventana y queda en el log
        detalle = traceback.format_exc()
        log.error(detalle)
        mostrar_error(f"control-gestos no ha podido arrancar:\n\n{detalle[-1500:]}")
        return
    app.exec()
