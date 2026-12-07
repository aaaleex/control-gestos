"""Modo pantalla (experimental): la mano controla el ratón y se ve proyectada sobre el
escritorio. Ni tu cuerpo ni el fondo: SOLO la mano (ver motor/modo_pantalla.py para los
gestos y motor/escritorio.py para colocarla en los monitores).

Funciona con varios monitores: una superposición transparente por monitor
(interfaz/superposicion.py) y tres formas de repartir la cámara entre ellos (escritorio
completo, una pantalla o seguir la pantalla activa). Al conectar o desconectar un monitor
se reconfigura solo, y los ajustes se guardan por cada distribución de monitores.
"""
import time

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget
from pynput.mouse import Button
from pynput.mouse import Controller as Raton

from interfaz.componentes.controles import Boton, Deslizador
from interfaz.componentes.formulario import CasillaInterruptor, SelectorOpciones, pagina_con_scroll, seccion
from interfaz.componentes.grafico_pellizco import GraficoPellizco
from interfaz.componentes.mapa_pantallas import EditorZona, MapaPantallas, MedidorDistancia
from interfaz.componentes.panel import TituloTarjeta
from interfaz.idioma import tr
from interfaz.tema import tokens
from interfaz.tema.estado import TEMA
from interfaz.superposicion import Escena
from motor.modo_pantalla import ANCLA, ControlPuntero
from motor.pellizco import CalibradorPellizco, Pellizco, PruebaPellizco, distancia_yemas, opciones_desde
from motor.escritorio import Proyector, firma as firma_monitores
from motor.proyeccion import Calibrador, zona_activa
from sistema import pantallas
from sistema.atajos import legible

# Ajustes del modo pantalla que se guardan por distribución de monitores
AJUSTES_POR_DISTRIBUCION = ("mapeo", "monitor", "monitores_apagados")


class ModoPantalla(QObject):
    cambiado = Signal(bool)          # activo o no
    pedir_camara = Signal(bool)
    recorte_pedido = Signal(bool)    # el hilo de la cámara debe (o no) recortar la mano
    calibracion_cambiada = Signal(str)   # "marcando", "terminado" o "cancelado"
    pellizco_calibrado = Signal(str)     # "midiendo", "terminado", "cancelado" o "fallido"
    mano_leida = Signal(object)          # (u, v) de la mano en la zona y su calidad (para el mapa)

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.activo = False
        self.raton = Raton()
        self.escena = Escena(config)
        self.superposicion = self.escena   # (nombre antiguo, lo usa la aplicación)
        self.control = None
        self.proyector = None
        self.calibrador = None
        self.calibrador_pellizco = None
        self.sonido = None   # "tic" al pellizcar (se crea la primera vez que hace falta)
        self.monitores = []

    def _opciones(self):
        return self.config["modo_pantalla"]

    # ---------- Monitores y distribuciones ----------

    def _preparar_monitores(self):
        """Lee los monitores de ahora, recupera los ajustes guardados para esta distribución y
        crea el proyector (todo en píxeles reales del escritorio)."""
        self.monitores = pantallas.monitores()
        op = self._opciones()
        guardados = op.setdefault("distribuciones", {}).get(firma_monitores(self.monitores))
        if guardados:
            op.update({k: v for k, v in guardados.items() if k in AJUSTES_POR_DISTRIBUCION})
        self.proyector = Proyector(self.monitores, op)
        self.escena.proyector = self.proyector
        if self.control is not None:
            self.control.proyector = self.proyector

    def guardar_distribucion(self):
        """Apunta el mapeo, el monitor y los monitores apagados para esta distribución: al
        volver a ella (p. ej. de 2 a 3 monitores y otra vez a 3) se recuperan."""
        if not self.monitores:
            return
        op = self._opciones()
        op.setdefault("distribuciones", {})[firma_monitores(self.monitores)] = {
            k: op.get(k) for k in AJUSTES_POR_DISTRIBUCION}

    def pantallas_cambiadas(self):
        """Se ha conectado o desconectado un monitor: todo se reconfigura sin reiniciar."""
        self.guardar_distribucion()
        if not self.activo:
            return
        if self.control and self.control.pulsado:
            self.raton.release(Button.left)
            self.control.reiniciar()
        self._preparar_monitores()
        if self.escena.visible():
            self.escena.mostrar(self.monitores)
        self.escena.avisar(tr("Pantallas cambiadas: {n} monitor(es)", n=len(self.monitores)), 2.5)

    def siguiente_pantalla(self):
        """Atajo del modo «seguir»: pasa al siguiente monitor."""
        if self.activo and self.proyector is not None:
            nuevo = self.proyector.cambiar(None, time.monotonic())
            self.escena.despertar()
            return nuevo

    # ---------- Activar ----------

    def alternar(self):
        self.desactivar() if self.activo else self.activar()

    def activar(self):
        if self.activo:
            return
        self._preparar_monitores()
        self.control = ControlPuntero(self.proyector)
        self.activo = True
        self.pedir_camara.emit(True)
        self._actualizar_superposicion()
        self.cambiado.emit(True)

    def desactivar(self):
        if not self.activo:
            return
        if self.control and self.control.pulsado:
            self.raton.release(Button.left)  # que no se quede el botón pulsado
        if self.calibrador:
            self._fin_calibracion("cancelado")
        if self.calibrador_pellizco:
            self._fin_calibracion_pellizco("cancelado")
        self.activo = False
        self._actualizar_superposicion()
        self.pedir_camara.emit(False)
        self.cambiado.emit(False)

    # ---------- Superposición ----------

    def visible(self):
        calibrando = self.calibrador is not None or self.calibrador_pellizco is not None
        return self.activo and (self._opciones()["mano_visible"] or calibrando)

    def _actualizar_superposicion(self):
        """Muestra u oculta la superposición, y pide el recorte solo si de verdad hace falta."""
        if self.visible():
            if not self.escena.visible():
                self.escena.mostrar(self.monitores)
        else:
            self.escena.ocultar()
        # Sin el modelo descargado no se pide (se ve la mano de cristal, sin errores)
        from motor.segmentacion import modelo_listo
        self.recorte_pedido.emit(self.visible() and self._opciones()["estilo"] == "real" and modelo_listo())

    def alternar_mano(self):
        """Atajo: mostrar u ocultar la mano proyectada. Devuelve si queda visible."""
        op = self._opciones()
        op["mano_visible"] = not op["mano_visible"]
        self._actualizar_superposicion()
        return op["mano_visible"]

    def opciones_cambiadas(self):
        """Estilo, mapeo, monitores... cambiados en Apariencia o en la página: al momento."""
        self.guardar_distribucion()
        if not self.activo:
            return
        self.proyector.actual = None if self._opciones().get("mapeo") != "seguir" else self.proyector.actual
        self.proyector.olvidar()
        for s in self.escena.superposiciones.values():
            s.cache.vaciar()
        self._actualizar_superposicion()
        self.escena.despertar()

    # ---------- Calibración ----------

    def calibrar(self):
        """Empieza a calibrar la zona de la cámara (enciende el modo si hace falta)."""
        if not self.activo:
            self.activar()
        self.calibrador = Calibrador(time.monotonic())
        self.escena.calibracion = self.calibrador.actualizar(None, time.monotonic())
        self._actualizar_superposicion()
        self.calibracion_cambiada.emit("marcando")

    def cancelar_calibracion(self):
        if self.calibrador:
            self._fin_calibracion("cancelado")

    def _fin_calibracion(self, estado):
        if estado == "terminado":
            self._opciones()["zona"] = list(self.calibrador.zona)
            self.escena.avisar(tr("Área de la cámara calibrada"))
        self.calibrador = None
        self.escena.calibracion = None
        self._actualizar_superposicion()
        self.calibracion_cambiada.emit(estado)

    def calibrar_pellizco(self):
        """Calibración guiada del pellizco: dedos separados y luego juntos (enciende el modo)."""
        if not self.activo:
            self.activar()
        self.calibrador_pellizco = CalibradorPellizco(time.monotonic())
        self.escena.calib_pellizco = self.calibrador_pellizco.actualizar(None, time.monotonic())
        self._actualizar_superposicion()
        self.pellizco_calibrado.emit("midiendo")

    def cancelar_calibracion_pellizco(self):
        if self.calibrador_pellizco:
            self._fin_calibracion_pellizco("cancelado")

    def _fin_calibracion_pellizco(self, estado):
        if estado == "terminado":
            op = self._opciones()
            op.update(self.calibrador_pellizco.resultado)
            self.escena.avisar(tr("Pellizco calibrado"))
        elif estado == "fallido":
            self.escena.avisar(tr("No se notaba la diferencia: prueba a separar más los dedos"), 3)
        self.calibrador_pellizco = None
        self.escena.calib_pellizco = None
        self._actualizar_superposicion()
        self.pellizco_calibrado.emit(estado)

    def _sonar(self):
        """Un "tic" suave al pellizcar (si está activado en Apariencia → Puntero)."""
        if not self._opciones().get("puntero", {}).get("sonido"):
            return
        if self.sonido is None:
            from interfaz.sonido import crear_tic
            self.sonido = crear_tic(self)
        if self.sonido is not None:
            self.sonido.play()

    # ---------- Datos del hilo de cámara ----------

    def al_esqueletos(self, esqueletos):
        if self.visible():
            self.escena.poner_esqueletos(esqueletos)

    def al_recorte(self, datos):
        if self.visible():
            self.escena.recorte = datos

    def al_mano(self, datos):
        if not self.activo or self.control is None:
            return
        lectura = datos["lectura"] if datos else None
        s = self.escena
        if lectura is not None:
            x0, y0, x1, y1 = zona_activa(self._opciones())
            ax, ay = lectura["puntos"][ANCLA][:2]
            self.mano_leida.emit(((ax - x0) / (x1 - x0), (ay - y0) / (y1 - y0)))
        if self.calibrador:
            # Calibrando: el nudillo del índice marca las esquinas; el ratón no se mueve
            punto = tuple(lectura["puntos"][ANCLA][:2]) if lectura else None
            s.calibracion = self.calibrador.actualizar(punto, time.monotonic())
            s.despertar()
            if s.calibracion["estado"] != "marcando":
                self._fin_calibracion(s.calibracion["estado"])
            return
        if self.calibrador_pellizco:
            # Calibrando el pellizco: solo se mide la distancia entre las puntas; ni clics ni movimiento
            distancia = distancia_yemas(lectura)[0] if lectura else None
            if distancia is not None:
                s.apertura = distancia
            s.calib_pellizco = self.calibrador_pellizco.actualizar(distancia, time.monotonic())
            s.despertar()
            if s.calib_pellizco["estado"] != "midiendo":
                self._fin_calibracion_pellizco(s.calib_pellizco["estado"])
            return
        for evento in self.control.actualizar(lectura, time.monotonic()):
            tipo = evento[0]
            if tipo == "mover":
                self.raton.position = (int(evento[1]), int(evento[2]))   # píxeles reales del escritorio
            elif tipo == "pulsar":
                self.raton.press(Button.left)
                s.pellizco()
                self._sonar()
            elif tipo == "soltar":
                self.raton.release(Button.left)
            elif tipo == "clic_derecho":
                self.raton.click(Button.right)
            elif tipo == "scroll":
                self.raton.scroll(0, evento[1])
        s.hay_mano = lectura is not None or self.control.estado != "sin_mano"
        cambio = (s.estado, round(s.cercania, 2)) != (self.control.estado, round(self.control.cercania, 2))
        s.estado = self.control.estado
        s.cercania = self.control.cercania
        s.apertura = self.control.apertura
        s.calidad_mano = self.control.calidad
        s.cursor = self.control.posicion
        if cambio or lectura is not None:
            s.despertar()


# «Cómo se usa»: icono, gesto y lo que hace (breve: en tarjetas de dos en dos)
AYUDA_USO = (("hand", "1. Mueve", "La mano mueve el puntero, que está donde pellizcas."),
             ("pointer", "2. Pellizca = clic", "Pulgar e índice. Mantén para arrastrar; dos veces, doble clic. "
                                               "Con el corazón: clic derecho."),
             ("scroll", "3. Dos dedos = scroll", "Índice y corazón estirados: sube o baja la mano."),
             ("grab", "4. Puño = pausa", "El puntero se queda quieto. Abre la mano para seguir."))


def _tarjeta_ayuda(nombre_icono, titulo, texto):
    """Tarjeta compacta de «Cómo se usa»: icono de 24 px, título y una línea de explicación."""
    from interfaz.tema.iconos import pixmap
    tarjeta = QFrame(objectName="tarjeta_ayuda")
    capa = QVBoxLayout(tarjeta)
    capa.setContentsMargins(tokens.ESPACIO["m"], tokens.ESPACIO["m"], tokens.ESPACIO["m"], tokens.ESPACIO["m"])
    capa.setSpacing(tokens.ESPACIO["xs"])
    icono = QLabel()
    # Del color principal, también cuando cambia el tema
    icono.aplicar_tema = lambda: icono.setPixmap(pixmap(nombre_icono, TEMA.acento, 24))
    icono.aplicar_tema()
    TEMA.registrar(icono)
    capa.addWidget(icono)
    nombre = QLabel(titulo, objectName="nombre_fila", wordWrap=True)
    capa.addWidget(nombre)
    explicacion = QLabel(texto, objectName="secundario", wordWrap=True)
    capa.addWidget(explicacion)
    capa.addStretch(1)
    return tarjeta


class PaginaModoPantalla(QWidget):
    alternar = Signal()
    ajustar_camara = Signal(dict)   # pedir a la cámara exposición, brillo o zoom
    cambiado = Signal()
    calibrar = Signal()
    cancelar_calibracion = Signal()
    opciones_cambiadas = Signal()   # monitor o zona: el modo pantalla los aplica al momento
    calibrar_pellizco = Signal()
    cancelar_pellizco = Signal()

    def __init__(self, config):
        super().__init__()
        self.config = config
        opciones = config["modo_pantalla"]
        pagina, capa = pagina_con_scroll(tr("Modo pantalla"), tr("Experimental: la mano mueve el ratón."))
        QVBoxLayout(self).setContentsMargins(0, 0, 0, 0)
        self.layout().addWidget(pagina)

        # Introducción y botón principal juntos (el atajo, como insignia dentro del botón)
        marco, f = seccion(
            tr("Controla el ordenador con la mano"),
            tr("Tu mano aparece sobre el escritorio (sin tu imagen ni el fondo) y mueve el puntero. "
               "Los clics atraviesan la mano: no estorba. Mientras está activo, los gestos normales "
               "no ejecutan acciones."))
        self.boton = Boton(tr("Activar el modo pantalla"), "mouse-pointer-2", "boton_principal")
        self.boton.setMinimumHeight(tokens.ALTO_BOTON["grande"])
        self.boton.clicked.connect(self.alternar)
        f.addRow(self.boton)
        self.ayuda_atajo = QLabel(objectName="tenue", wordWrap=True)
        f.addRow(self.ayuda_atajo)

        # «Cómo se usa», dentro de la misma sección: cuatro tarjetas de dos en dos
        f.addRow(TituloTarjeta(tr("Cómo se usa")))
        rejilla = QGridLayout()
        rejilla.setSpacing(tokens.ESPACIO["s"])
        for i, (icono_fila, titulo, texto) in enumerate(AYUDA_USO):
            rejilla.addWidget(_tarjeta_ayuda(icono_fila, tr(titulo), tr(texto)), i // 2, i % 2)
        rejilla.setColumnStretch(0, 1)
        rejilla.setColumnStretch(1, 1)
        f.addRow(rejilla)
        f.addRow(QLabel(tr("El aspecto de la mano (cristal, real, esqueleto o puntero) se elige en Apariencia."),
                        objectName="tenue", wordWrap=True))
        capa.addWidget(marco)

        # --- Pantallas: mapa, modo de mapeo y monitores activos ---
        marco, f = seccion(tr("Pantallas"),
                           tr("Dónde puede ir la mano. Se detectan solas, también al conectar o "
                              "desconectar un monitor, y lo elegido se recuerda por cada distribución."))
        self.mapeo = SelectorOpciones(nombre_accesible=tr("Cómo se reparte la cámara entre las pantallas"))
        for clave, texto in (("escritorio", tr("Escritorio completo")), ("una", tr("Una pantalla")),
                             ("seguir", tr("Seguir la pantalla activa"))):
            self.mapeo.addItem(texto, clave)
        f.addRow(self.mapeo)
        self.texto_mapeo = QLabel(objectName="secundario", wordWrap=True)
        f.addRow(self.texto_mapeo)
        self.mapa = MapaPantallas()
        self.mapa.elegido.connect(self._elegir_monitor)
        f.addRow(self.mapa)
        self.casillas_monitores = QVBoxLayout()
        self.casillas_monitores.setSpacing(2)
        f.addRow(self.casillas_monitores)
        capa.addWidget(marco)

        # --- Tamaño de la mano ---
        marco, f = seccion(tr("Tamaño de la mano"),
                           tr("Lo que mide la mano dibujada, de la muñeca a la punta del dedo corazón, en "
                              "proporción al alto de la pantalla. No cambia al acercarte o alejarte de la cámara."))
        self.tamano_mano = Deslizador(0.04, 0.40, 0.01, "{:.0%}", nombre_accesible=tr("Tamaño de la mano"))
        f.addRow(tr("Tamaño"), self.tamano_mano)
        self.escalar = CasillaInterruptor(tr("Crecer un poco al acercar la mano"),
                                          tr("Como un objeto de verdad, pero mucho más suave."))
        f.addRow(self.escalar)
        capa.addWidget(marco)

        # --- Zona de la cámara ---
        marco, f = seccion(tr("Zona de la cámara"),
                           tr("La parte de la imagen que equivale a todas las pantallas: así no hace falta "
                              "llegar a los bordes. Arrastra el rectángulo o calibra con la mano (cuatro "
                              "esquinas cómodas). Doble clic: zona automática."))
        self.editor_zona = EditorZona()
        self.editor_zona.zona_cambiada.connect(self._poner_zona)
        f.addRow(self.editor_zona)
        botones = QHBoxLayout()
        self.boton_calibrar = Boton(tr("Calibrar con la mano"), "target")
        self.boton_calibrar.clicked.connect(self._pulsar_calibrar)
        self.boton_zona = Boton(tr("Zona automática"), "rotate-ccw", "boton_plano")
        self.boton_zona.clicked.connect(self._quitar_zona)
        botones.addWidget(self.boton_calibrar)
        botones.addWidget(self.boton_zona)
        botones.addStretch(1)
        f.addRow(botones)
        self.texto_zona = QLabel(objectName="secundario", wordWrap=True)
        f.addRow(self.texto_zona)
        self.espejo = CasillaInterruptor(tr("Como en un espejo"), tr("Si mueves la mano a la derecha, va a la derecha."))
        f.addRow(self.espejo)
        self.texto_perfil = QLabel(objectName="secundario", wordWrap=True)
        self.texto_perfil.hide()   # hasta que se abre la cámara
        f.addRow(self.texto_perfil)
        capa.addWidget(marco)

        # --- Distancia e imagen ---
        marco, f = seccion(tr("Distancia e imagen"),
                           tr("Funciona tanto con la mano cerca de la cámara como a la distancia normal. Si la "
                              "mano se sale de la imagen o se ve mal, no mueve el puntero ni hace clic."))
        self.medidor = MedidorDistancia()
        f.addRow(self.medidor)
        self.texto_distancia = QLabel(tr("Enseña la mano a la cámara para medir la distancia."),
                                      objectName="secundario", wordWrap=True)
        f.addRow(self.texto_distancia)
        self.texto_imagen = QLabel(objectName="secundario", wordWrap=True)
        self.texto_imagen.hide()   # hasta el primer análisis de la imagen
        f.addRow(self.texto_imagen)
        botones = QHBoxLayout()
        self.boton_ajustar = Boton(tr("Mejorar la imagen"), "sun")
        self.boton_ajustar.setToolTip(tr("Ajusta la exposición y el brillo de la cámara, si su controlador lo permite"))
        self.boton_ajustar.clicked.connect(self._pulsar_ajustar)
        self.boton_alejar = Boton(tr("Alejar el zoom"), "minimize-2", "boton_plano")
        self.boton_alejar.clicked.connect(lambda: self.ajustar_camara.emit({"zoom": -1}))
        self.boton_auto = Boton(tr("Automático"), "rotate-ccw", "boton_plano")
        self.boton_auto.clicked.connect(lambda: self.ajustar_camara.emit({"automatica": 1}))
        for b in (self.boton_ajustar, self.boton_alejar, self.boton_auto):
            botones.addWidget(b)
        botones.addStretch(1)
        f.addRow(botones)
        self.calidad_imagen = None
        capa.addWidget(marco)

        # --- Pellizco ---
        marco, f = seccion(tr("Pellizco"),
                           tr("Se mide en 3D entre las yemas del pulgar y el índice, según el tamaño de tu mano: "
                              "da igual lo cerca que estés de la cámara o cómo la gires. La fuerza va de 0 % "
                              "(dedos abiertos) a 100 % (yemas juntas)."))
        self.entrar = Deslizador(0.40, 0.95, 0.01, "{:.0%}", nombre_accesible=tr("Fuerza para hacer clic"))
        self.salir = Deslizador(0.10, 0.80, 0.01, "{:.0%}", nombre_accesible=tr("Fuerza para soltar"))
        self.confirmar = Deslizador(0.0, 0.20, 0.01, "{:.2f} s", nombre_accesible=tr("Tiempo para confirmar el clic"))
        f.addRow(tr("Clic a partir de"), self.entrar)
        f.addRow(tr("Soltar por debajo de"), self.salir)
        f.addRow(tr("Confirmar tras"), self.confirmar)
        f.addRow(QLabel(tr("Soltar tiene que ser menor que hacer clic: así el clic no rebota. Confirmar evita "
                           "clics por un roce; más tiempo = más seguro pero más lento."),
                        objectName="secundario", wordWrap=True))
        botones = QHBoxLayout()
        self.boton_pellizco = Boton(tr("Calibrar el pellizco"), "hand")
        self.boton_pellizco.clicked.connect(self._pulsar_calibrar_pellizco)
        boton_pellizco_defecto = Boton(tr("Valores recomendados"), "rotate-ccw", "boton_plano")
        boton_pellizco_defecto.clicked.connect(self._pellizco_recomendado)
        botones.addWidget(self.boton_pellizco)
        botones.addWidget(boton_pellizco_defecto)
        botones.addStretch(1)
        f.addRow(botones)
        self.texto_pellizco = QLabel(tr("Calibrar: abre la mano un segundo y luego pellizca tres veces. Se guarda "
                                        "para esta cámara."), objectName="secundario", wordWrap=True)
        f.addRow(self.texto_pellizco)
        capa.addWidget(marco)

        # --- Probar el pellizco ---
        marco, f = seccion(tr("Probar el pellizco"),
                           tr("La fuerza en directo, con los umbrales y cada clic. El test pide 20 pellizcos a "
                              "propósito y luego 30 segundos moviendo la mano sin pellizcar."))
        self.grafico = GraficoPellizco()
        f.addRow(self.grafico)
        botones = QHBoxLayout()
        self.boton_test = Boton(tr("Empezar el test"), "target")
        self.boton_test.clicked.connect(self._pulsar_test)
        botones.addWidget(self.boton_test)
        botones.addStretch(1)
        f.addRow(botones)
        self.texto_test = QLabel(objectName="secundario", wordWrap=True)
        self.texto_test.hide()
        f.addRow(self.texto_test)
        self.prueba = None
        self.motor_prueba = Pellizco("indice", opciones)
        capa.addWidget(marco)

        marco, f = seccion(tr("Ajustes"))
        self.suavizado = Deslizador(0.0, 1.0, 0.05, "{:.0%}", nombre_accesible=tr("Suavizado del puntero"))
        self.margen = Deslizador(0.0, 0.3, 0.01, "{:.0%}", nombre_accesible=tr("Margen de la cámara"))
        self.derecho = CasillaInterruptor(tr("Pulgar + corazón = clic derecho"))
        self.scroll = CasillaInterruptor(tr("Índice y corazón estirados = scroll"))
        f.addRow(tr("Suavizado del puntero"), self.suavizado)
        f.addRow(tr("Margen de la cámara"), self.margen)
        f.addRow(QLabel(tr("Más margen = llegas a las esquinas moviendo menos la mano (si no has calibrado el área)."),
                        objectName="secundario", wordWrap=True))
        for w in (self.derecho, self.scroll):
            f.addRow(w)
        capa.addWidget(marco)
        capa.addStretch()

        self.suavizado.poner(opciones["suavizado"])
        self.margen.poner(opciones["margen"])
        self.derecho.setChecked(opciones["clic_derecho"])
        self.scroll.setChecked(opciones["scroll"])
        for control, clave in ((self.suavizado, "suavizado"), (self.margen, "margen")):
            control.cambiado.connect(lambda v, c=clave: self._poner(c, v))
        for control, clave in ((self.derecho, "clic_derecho"), (self.scroll, "scroll")):
            control.toggled.connect(lambda v, c=clave: self._poner(c, v))
        self.mapeo.currentIndexChanged.connect(self._poner_mapeo)
        self.tamano_mano.poner(opciones.get("tamano_mano", 0.09))
        self.tamano_mano.cambiado.connect(lambda v: (self._poner("tamano_mano", v), self.mapa.update(),
                                                     self.opciones_cambiadas.emit()))
        self.escalar.setChecked(opciones.get("escalar_distancia", False))
        self.escalar.toggled.connect(lambda v: (self._poner("escalar_distancia", v), self.opciones_cambiadas.emit()))
        self.espejo.setChecked(opciones.get("espejo", True))
        self.espejo.toggled.connect(lambda v: (self._poner("espejo", v), self.opciones_cambiadas.emit()))
        for control, clave in ((self.entrar, "pellizco_entrar"), (self.salir, "pellizco_salir"),
                               (self.confirmar, "pellizco_confirmar")):
            control.poner(opciones[clave])
            control.cambiado.connect(lambda v, c=clave: (self._poner(c, v), self._umbrales_grafico()))
        self._umbrales_grafico()
        self.calibrando_pellizco = False
        self.calibrando = False
        self.mostrar_activo(False)
        self.listar_pantallas()
        self.mostrar_zona()

    def showEvent(self, e):
        super().showEvent(e)
        self.listar_pantallas()   # se puede haber conectado o quitado un monitor

    def listar_pantallas(self, actual=None):
        """Mapa y casillas de los monitores de ahora."""
        op = self.config["modo_pantalla"]
        self.monitores = pantallas.monitores()
        self.mapa.poner(self.monitores, op, actual)
        self.mapeo.blockSignals(True)
        self.mapeo.setCurrentIndex(max(0, self.mapeo.findData(op.get("mapeo", "escritorio"))))
        self.mapeo.blockSignals(False)
        self._texto_mapeo()
        while self.casillas_monitores.count():
            w = self.casillas_monitores.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        apagados = set(op.get("monitores_apagados", []))
        for i, m in enumerate(self.monitores):
            texto = tr("Pantalla {n} · {ancho} × {alto} · {escala} %", n=i + 1, ancho=m["ancho"], alto=m["alto"],
                       escala=round(m["escala"] * 100))
            if m["principal"]:
                texto += " · " + tr("principal")
            casilla = CasillaInterruptor(texto)
            casilla.setChecked(m["nombre"] not in apagados)
            casilla.setEnabled(len(self.monitores) > 1)
            casilla.toggled.connect(lambda v, nombre=m["nombre"]: self._poner_apagado(nombre, not v))
            self.casillas_monitores.addWidget(casilla)

    def _texto_mapeo(self):
        modo = self.config["modo_pantalla"].get("mapeo", "escritorio")
        atajo = legible(self.config["atajos"].get("pantalla_siguiente", "<ctrl>+<alt>+n"))
        textos = {"escritorio": tr("La zona de la cámara cubre todas las pantallas activas, cada una según su tamaño real. "
                                   "Los huecos entre monitores se saltan."),
                  "una": tr("La zona de la cámara equivale solo a la pantalla elegida (pulsa una en el mapa)."),
                  "seguir": tr("La zona de la cámara equivale a una pantalla; sal por el borde (o pulsa {atajo}) "
                               "para pasar a la de al lado.", atajo=atajo)}
        self.texto_mapeo.setText(textos.get(modo, ""))

    def _poner_mapeo(self, _indice):
        self._poner("mapeo", self.mapeo.currentData())
        self._texto_mapeo()
        self.mapa.update()
        self.opciones_cambiadas.emit()

    def _elegir_monitor(self, nombre):
        self._poner("monitor", nombre)
        self.mapa.update()
        self.opciones_cambiadas.emit()

    def _poner_apagado(self, nombre, apagado):
        op = self.config["modo_pantalla"]
        apagados = [n for n in op.get("monitores_apagados", []) if n != nombre]
        if apagado:
            apagados.append(nombre)
        if len(apagados) >= len(self.monitores):   # al menos uno encendido
            self.listar_pantallas()
            return
        self._poner("monitores_apagados", apagados)
        self.mapa.update()
        self.opciones_cambiadas.emit()

    # ---------- Datos en directo ----------

    def al_mano(self, datos):
        """Cada lectura del hilo de la cámara (aunque el modo pantalla no esté activo): distancia,
        y el punto de la mano en el mapa y en la zona. Solo mientras se ve la página."""
        if not self.isVisible():
            return
        lectura = datos["lectura"] if datos else None
        ahora = time.monotonic()
        eventos = self.motor_prueba.actualizar(lectura, ahora)
        self.grafico.anadir(ahora, self.motor_prueba.fuerza, self.motor_prueba.pellizcando, eventos)
        if self.prueba is not None:
            latencia = ahora - datos["capturado"] if datos and datos.get("capturado") else None
            self._mostrar_test(self.prueba.actualizar(self.motor_prueba.fuerza, eventos, ahora, latencia))
        if lectura is None:
            self.medidor.poner(None)
            self.editor_zona.poner_mano(None)
            self.mapa.poner_mano(None)
            return
        from motor.calidad_mano import evaluar
        calidad = evaluar(lectura)
        self.medidor.poner(calidad["palma"])
        textos = {"cerca": tr("Demasiado cerca: aleja un poco la mano (o aleja el zoom de la cámara)."),
                  "lejos": tr("Demasiado lejos: acerca la mano a la cámara."),
                  "bien": tr("Bien: a esta distancia se detecta con precisión.")}
        texto = textos[calidad["distancia"]]
        if calidad["cortada"]:
            texto = tr("La mano se sale de la imagen: apártala un poco del borde.")
        self.texto_distancia.setText(texto)
        x, y = lectura["puntos"][ANCLA][:2]
        self.editor_zona.poner_mano((x, y))
        x0, y0, x1, y1 = zona_activa(self.config["modo_pantalla"])
        self.mapa.poner_mano((min(1, max(0, (x - x0) / (x1 - x0))), min(1, max(0, (y - y0) / (y1 - y0)))))

    def al_fotograma(self, imagen):
        if self.isVisible():
            self.editor_zona.poner_imagen(imagen)

    def al_calidad_imagen(self, datos):
        """Avisos de luz, contraluz y nitidez (una vez por segundo)."""
        from motor.calidad_imagen import CONSEJOS
        self.calidad_imagen = datos
        avisos = [tr(CONSEJOS[a]) for a in datos.get("avisos", [])]
        self.texto_imagen.setText("  ".join(avisos) if avisos else tr("Imagen: buena luz y nitidez."))
        self.texto_imagen.show()

    def _pulsar_ajustar(self):
        from motor.calidad_imagen import ajustes_propuestos
        cambios = ajustes_propuestos(self.calidad_imagen) if self.calidad_imagen else {}
        self.ajustar_camara.emit(cambios or {"exposicion": +1})

    def camara_ajustada(self, resultado):
        self.texto_imagen.show()
        if resultado.get("automatica"):
            self.texto_imagen.setText(tr("Cámara en automático."))
            return
        hechos = [k for k, v in resultado.items() if v]
        nombres = {"exposicion": tr("exposición"), "brillo": tr("brillo"), "zoom": tr("zoom")}
        if hechos:
            self.texto_imagen.setText(tr("Ajustado: {lista}.", lista=", ".join(nombres[h] for h in hechos)))
        else:
            self.texto_imagen.setText(tr("El controlador de esta cámara no deja cambiarlo desde aquí. Prueba con "
                                         "más luz delante de ti."))

    def mostrar_perfil(self, texto):
        self.texto_perfil.setText(texto)
        self.texto_perfil.setVisible(bool(texto))

    def _poner_zona(self, zona):
        self._poner("zona", zona)
        self.mostrar_zona()
        self.opciones_cambiadas.emit()

    def _poner(self, clave, valor):
        self.config["modo_pantalla"][clave] = valor
        self.cambiado.emit()

    def _pulsar_calibrar(self):
        if self.calibrando:
            self.cancelar_calibracion.emit()
        else:
            self.calibrar.emit()

    def _pulsar_calibrar_pellizco(self):
        if self.calibrando_pellizco:
            self.cancelar_pellizco.emit()
        else:
            self.calibrar_pellizco.emit()

    def _pellizco_recomendado(self):
        from nucleo.config import POR_DEFECTO
        for clave in ("pellizco_abierto", "pellizco_cerrado"):
            self._poner(clave, POR_DEFECTO["modo_pantalla"][clave])
        for control, clave in ((self.entrar, "pellizco_entrar"), (self.salir, "pellizco_salir"),
                               (self.confirmar, "pellizco_confirmar")):
            control.poner(POR_DEFECTO["modo_pantalla"][clave])
            self._poner(clave, POR_DEFECTO["modo_pantalla"][clave])
        self._umbrales_grafico()

    def _umbrales_grafico(self):
        op = opciones_desde(self.config["modo_pantalla"])
        self.grafico.poner_umbrales(op["entrar"], op["salir"])

    # ---------- Probar el pellizco ----------

    def _pulsar_test(self):
        if self.prueba is not None:
            self.prueba = None
            self.boton_test.setText(tr("Empezar el test"))
            self.texto_test.setText(tr("Test cancelado."))
            return
        self.prueba = PruebaPellizco(time.monotonic())
        self.boton_test.setText(tr("Cancelar el test"))
        self.texto_test.show()
        self._mostrar_test(self.prueba.resumen(time.monotonic()))

    def _mostrar_test(self, r):
        latencia = tr("{ms} ms", ms=round(r["latencia"] * 1000)) if r["latencia"] is not None else "—"
        if r["fase"] == "pellizcos":
            texto = tr("Parte 1/2: pellizca 20 veces a propósito ({n}/{total}). Detectados {d}, perdidos {p}.",
                       n=r["intentos"], total=r["total"], d=r["detectados"], p=r["perdidos"])
        elif r["fase"] == "libre":
            texto = tr("Parte 2/2: mueve la mano por todas partes SIN pellizcar ({s} s). Falsos clics: {f}.",
                       s=round(r["restante"]), f=r["falsos"])
        else:
            texto = tr("Resultado: {d} de {total} pellizcos detectados, {p} perdidos y {f} falsos clics en 30 s. "
                       "Latencia (cámara → clic): {latencia}.", d=r["detectados"], total=r["total"], p=r["perdidos"],
                       f=r["falsos"], latencia=latencia)
            self.prueba = None
            self.boton_test.setText(tr("Repetir el test"))
        self.texto_test.setText(texto)

    def mostrar_pellizco(self, estado):
        """Lo que va pasando con la calibración del pellizco (lo avisa el modo pantalla)."""
        self.calibrando_pellizco = estado == "midiendo"
        self.boton_pellizco.setText(tr("Cancelar") if self.calibrando_pellizco else tr("Calibrar el pellizco"))
        op = self.config["modo_pantalla"]
        textos = {
            "midiendo": tr("Calibrando… sigue las indicaciones que aparecen en la pantalla."),
            "terminado": tr("Listo: con la mano abierta mides {a} y pellizcando {c} (guardado para esta cámara).",
                            a=f"{op['pellizco_abierto']:.2f}", c=f"{op['pellizco_cerrado']:.2f}"),
            "fallido": tr("No se notaba la diferencia entre los dedos separados y juntos. Prueba otra vez "
                          "separándolos más."),
            "cancelado": tr("Calibración cancelada: siguen los valores de antes."),
        }
        self.texto_pellizco.setText(textos.get(estado, ""))
        if estado == "terminado":
            self.cambiado.emit()

    def _quitar_zona(self):
        self._poner("zona", None)
        self.mostrar_zona()
        self.opciones_cambiadas.emit()

    def mostrar_calibracion(self, estado):
        """Lo que va pasando con la calibración (lo avisa el modo pantalla)."""
        self.calibrando = estado == "marcando"
        self.boton_calibrar.setText(tr("Cancelar la calibración") if self.calibrando else tr("Calibrar con la mano"))
        if estado == "terminado":
            self.cambiado.emit()
        self.mostrar_zona(tr("Calibración cancelada: sigue el área de antes.") if estado == "cancelado" else None)

    def mostrar_zona(self, aviso=None):
        zona = self.config["modo_pantalla"].get("zona")
        if self.calibrando:
            texto = tr("Calibrando… sigue las indicaciones que aparecen arriba en la pantalla.")
        elif aviso:
            texto = aviso
        elif zona:
            x0, y0, x1, y1 = (f"{v:.0%}" for v in zona)
            texto = tr("Área calibrada: del {x0} al {x1} de ancho y del {y0} al {y1} de alto de la cámara.",
                       x0=x0, x1=x1, y0=y0, y1=y1)
        else:
            texto = tr("Área automática (según el margen).")
        self.texto_zona.setText(texto)
        self.boton_zona.setEnabled(bool(zona) and not self.calibrando)
        self.editor_zona.poner_zona(zona_activa(self.config["modo_pantalla"]))

    def mostrar_activo(self, activo):
        self.boton.setText(tr("Salir del modo pantalla") if activo else tr("Activar el modo pantalla"))
        self.boton.setObjectName("boton_peligro" if activo else "boton_principal")
        self.boton.poner_icono("x" if activo else "mouse-pointer-2")
        self.boton.style().unpolish(self.boton)
        self.boton.style().polish(self.boton)
        atajos = self.config["atajos"]
        self.boton.poner_insignia(legible(atajos["modo_pantalla"]))
        self.boton.setAccessibleDescription(tr("Atajo: {atajo}", atajo=legible(atajos["modo_pantalla"])))
        self.ayuda_atajo.setText(tr("{mano} muestra u oculta la mano.", mano=legible(atajos["mostrar_mano"])))
