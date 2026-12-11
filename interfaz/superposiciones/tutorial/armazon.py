"""El armazón del tutorial: cabecera con «Saltar», indicador de pasos, los pasos (uno por archivo
en este paquete) y el pie con «Atrás» y el botón principal.

- Mientras está abierto no se ejecuta ninguna acción (nucleo/aplicacion.py lo comprueba).
- La cámara se pide al llegar a «Cámara» y se suelta al pasar a «Dónde vive» o al cerrar. Lo que
  llega de ella solo se le pasa al paso que está a la vista.
- El progreso se guarda en cada paso: si se sale a medias, la próxima vez se puede seguir.
- Sin cámara se saltan los pasos que la necesitan; el tutorial se puede terminar igual.
- Teclado: Tab entre controles, Intro para seguir, Alt+← para volver y Esc para saltar.
"""
import time

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QAbstractButton, QApplication, QHBoxLayout, QLabel

from interfaz.componentes.controles import Boton
from interfaz.componentes.pasos import IndicadorPasos
from interfaz.componentes.pila_animada import PilaAnimada
from interfaz.componentes.superposicion import Superposicion
from interfaz.componentes.vista_guia import VistaGuia
from interfaz.idioma import tr
from interfaz.tema import tokens
from servicios import tutorial as logica
from servicios.presets import PRESETS

from interfaz.superposiciones.tutorial.bandeja import PasoBandeja
from interfaz.superposiciones.tutorial.bienvenida import PasoBienvenida
from interfaz.superposiciones.tutorial.camara import PasoCamara
from interfaz.superposiciones.tutorial.final import PasoFinal
from interfaz.superposiciones.tutorial.gestos import PasoGestos
from interfaz.superposiciones.tutorial.luz import PasoLuz
from interfaz.superposiciones.tutorial.perfil import PasoPerfil
from interfaz.superposiciones.tutorial.prueba import PasoPrueba

CLASES = [PasoBienvenida, PasoCamara, PasoLuz, PasoPerfil, PasoGestos, PasoPrueba, PasoBandeja, PasoFinal]
SOLO_LECCIONES = ("perfil", "gestos", "prueba", "final")


class Tutorial(Superposicion):
    pedir_camara = Signal(bool)
    cambiar_camara = Signal(int)     # índice de la cámara que probar
    preset_elegido = Signal(str)
    progreso_cambiado = Signal()     # guardar la configuración
    empezar_a_usar = Signal()        # terminar dejando el reconocimiento encendido
    ir_a = Signal(str)               # terminar y abrir esa pantalla
    terminado = Signal()

    def __init__(self, ventana):
        super().__init__(ventana, ancho=tokens.TUTORIAL["ancho"], alto=tokens.TUTORIAL["alto"], cerrable=False)
        self.config = ventana.config
        self.perfil = "ninguno"
        self.aprendidos = []
        self.sin_camara = False
        self.camara_funciona = False
        self.camara_probada = False      # ha llegado imagen alguna vez (aunque ahora esté apagada)
        self.encendio_camara = False
        self.perfil_aplicado = False
        self.solo_lecciones = False
        self.paso = 0
        self._turno = 0          # cambia en cada paso: cancela los avances solos pendientes
        self._sonido = None
        self._cerrando = False
        cabecera = QHBoxLayout()
        cabecera.addWidget(QLabel(tr("Bienvenido a control-gestos"), objectName="titulo_seccion"), stretch=1)
        self.boton_saltar = Boton(tr("Saltar el tutorial"), None, "boton_plano")
        self.boton_saltar.setToolTip(tr("Puedes volver a verlo en Ajustes → Ayuda (Esc)"))
        self.boton_saltar.clicked.connect(self._saltar)
        cabecera.addWidget(self.boton_saltar)
        self.capa.addLayout(cabecera)
        self.indicador = IndicadorPasos([tr(nombre) for _, nombre in logica.PASOS])
        self.capa.addWidget(self.indicador)
        self.pila = PilaAnimada()
        self.capa.addWidget(self.pila, stretch=1)
        self.camara = VistaGuia(tr("Sin imagen de la cámara"), minimo=(300, 220),
                                radio=tokens.RADIO["panel"])
        self.pasos = [clase(self) for clase in CLASES]
        for paso in self.pasos:
            self.pila.addWidget(paso)
        self.por_clave = {paso.clave: paso for paso in self.pasos}
        self.por_clave["bienvenida"].continuar.connect(self._reanudar)
        pie = QHBoxLayout()
        self.atras = Boton(tr("Atrás"), "arrow-left")
        self.atras.setToolTip("Alt+←")
        self.atras.clicked.connect(self._atras)
        self.siguiente = Boton(tr("Empezar"), "chevron-right", "boton_principal")
        self.siguiente.poner_icono_a_la_derecha()
        self.siguiente.clicked.connect(self._al_siguiente)
        pie.addWidget(self.atras)
        pie.addStretch(1)
        for paso in self.pasos:
            if paso.pie is not None:
                pie.addWidget(paso.pie)
                paso.pie.hide()
        pie.addSpacing(tokens.ESPACIO["s"])
        pie.addWidget(self.siguiente)
        self.capa.addLayout(pie)
        # Alt+← y Alt+→ como atajos (las flechas solas las usan los botones para moverse)
        for teclas, funcion in (("Alt+Left", self._atras), ("Alt+Right", self._al_siguiente)):
            atajo = QShortcut(QKeySequence(teclas), self, context=Qt.WidgetWithChildrenShortcut)
            atajo.activated.connect(funcion)
        QApplication.instance().focusChanged.connect(self._retener_foco)

    # ---------- Abrir ----------

    def abrir(self, solo_lecciones=False):
        self.solo_lecciones = solo_lecciones
        super().abrir()

    def practicar(self):
        """«Practicar gestos»: directo a la lección, con el perfil que hay ahora."""
        self.abrir(solo_lecciones=True)

    def al_abrir(self):
        self._cerrando = False
        interfaz = self.config["interfaz"]
        guardado = logica.progreso(interfaz)
        self.sin_camara = False
        self.camara_probada = False
        self.perfil_aplicado = False
        if self.solo_lecciones:
            self.perfil = logica.perfil_actual(self.config)
            self.perfil_aplicado = True
            self.aprendidos = []
            self.por_clave["gestos"].reiniciar()
            self._ir(self._indice("gestos"))
            return
        self.perfil = guardado["perfil"] or logica.perfil_actual(self.config)
        self.aprendidos = list(guardado["aprendidos"])
        self.por_clave["gestos"].reiniciar()
        self._ir(0)

    def _indice(self, clave):
        return logica.CLAVES.index(clave)

    # ---------- Qué pasos se ven ----------

    def _saltados(self):
        claves = set()
        if self.solo_lecciones:
            claves |= set(logica.CLAVES) - set(SOLO_LECCIONES)
        if self.sin_camara:
            claves |= logica.CON_CAMARA
        return claves

    def _vecino(self, desde, sentido):
        saltados = self._saltados()
        i = desde + sentido
        while 0 <= i < len(self.pasos) and self.pasos[i].clave in saltados:
            i += sentido
        return i if 0 <= i < len(self.pasos) else None

    # ---------- Navegación ----------

    def _ir(self, indice):
        indice = max(0, min(indice, len(self.pasos) - 1))
        anterior = self.pila.currentWidget()
        if anterior is not None and anterior is not self.pasos[indice] and self.isVisible():
            anterior.al_salir()
        self._turno += 1
        self.paso = indice
        paso = self.pasos[indice]
        if paso.usa_camara:
            paso.ranura.addWidget(self.camara)
            self.camara.show()
        self._camara_para(paso.clave)
        self.pila.mostrar(paso)
        for otro in self.pasos:
            if otro.pie is not None:
                otro.pie.setVisible(otro is paso and otro.pie_visible())
        saltados = [i for i, p in enumerate(self.pasos) if p.clave in self._saltados()]
        self.indicador.poner(indice, saltados)
        paso.al_entrar()
        self.actualizar_pie()
        self._guardar()
        self._enfocar(paso.foco() or self.siguiente, self._turno)

    def _enfocar(self, objetivo, turno, intentos=20):
        """El foco al control del paso cuando ya se ve (durante la transición aún no se ve)."""
        if turno != self._turno or self._cerrando:
            return
        if objetivo.isVisible():
            objetivo.setFocus(Qt.TabFocusReason)
        elif intentos:
            QTimer.singleShot(tokens.DURACION["rapida"] // 4 or 30, lambda: self._enfocar(objetivo, turno, intentos - 1))

    def _camara_para(self, clave):
        """La cámara va encendida desde «Cámara» hasta «Pruébalo» (también en «Para qué», que va
        en medio: así no se apaga y enciende otra vez)."""
        orden = logica.CLAVES
        necesita = (not self.sin_camara and orden.index("camara") <= orden.index(clave) <= orden.index("prueba"))
        if necesita and not self.encendio_camara:
            self.encendio_camara = True
            self.pedir_camara.emit(True)
        elif not necesita and self.encendio_camara:
            self._soltar_camara()

    def _soltar_camara(self):
        if self.encendio_camara:
            self.encendio_camara = False
            self.camara_funciona = False
            self.pedir_camara.emit(False)
            self.camara.apagar()

    def actualizar_pie(self):
        paso = self.pasos[self.paso]
        propio = paso.texto_siguiente()
        if propio is None:
            propio = (tr("Empezar"), "chevron-right") if paso.clave == "bienvenida" else (tr("Siguiente"),
                                                                                          "chevron-right")
        texto, icono = propio
        self.siguiente.setText(texto)
        self.siguiente.poner_icono(icono)
        self.atras.setVisible(self._vecino(self.paso, -1) is not None)

    def _al_siguiente(self):
        if self._cerrando or not self.isVisible():
            return
        paso = self.pasos[self.paso]
        if paso.clave == "bienvenida" and paso.paso_guardado:
            self._empezar_de_nuevo()
        if not paso.al_siguiente():
            return
        siguiente = self._vecino(self.paso, 1)
        if siguiente is not None:
            self._ir(siguiente)

    def _atras(self):
        if self._cerrando or not self.isVisible():
            return
        anterior = self._vecino(self.paso, -1)
        if anterior is not None:
            self._ir(anterior)

    def avanzar_solo(self, clave):
        """Un paso cumplido: se sigue solo tras un momento (si el usuario no se ha movido ya)."""
        turno = self._turno

        def seguir():
            if self.isVisible() and self._turno == turno and self.pasos[self.paso].clave == clave:
                self._al_siguiente()
        QTimer.singleShot(tokens.ESPERA["avance"], seguir)

    def _reanudar(self, clave):
        if clave in logica.CLAVES:
            self._ir(self._indice(clave))

    def _empezar_de_nuevo(self):
        logica.borrar_progreso(self.config["interfaz"])
        self.aprendidos = []
        self.perfil = logica.perfil_actual(self.config)
        self.por_clave["gestos"].reiniciar()

    # ---------- Lo que piden los pasos ----------

    def perfil_cambiado(self):
        self.por_clave["gestos"].reiniciar()
        self._guardar()

    def aprendido(self, gesto_id):
        if gesto_id not in self.aprendidos:
            self.aprendidos.append(gesto_id)
            self._guardar()

    def activar_perfil(self):
        if self.perfil in PRESETS and not self.perfil_aplicado:
            self.perfil_aplicado = True
            self.preset_elegido.emit(self.perfil)

    def reintentar_camara(self):
        self.encendio_camara = True
        self.pedir_camara.emit(True)

    def sonar(self):
        """El «tic» del proyecto al conseguir un gesto, solo si el sonido está activado."""
        puntero = self.config.get("modo_pantalla", {}).get("puntero", {})
        if not puntero.get("sonido"):
            return
        if self._sonido is None:
            from interfaz.sonido import crear_tic
            self._sonido = crear_tic(self) or False
        if self._sonido:
            self._sonido.play()

    def _guardar(self):
        if self.solo_lecciones:
            return
        clave = self.pasos[self.paso].clave
        logica.guardar_progreso(self.config["interfaz"], clave, self.perfil, self.aprendidos)
        self.progreso_cambiado.emit()

    # ---------- Terminar ----------

    def _saltar(self):
        """Saltar sin culpa: se guarda dónde iba para poder seguir otro día."""
        self.terminar(saltado=True)

    def terminar(self, empezar=False, destino=None, saltado=False):
        interfaz = self.config["interfaz"]
        if not saltado:
            if not self.solo_lecciones:
                self.activar_perfil()
            logica.borrar_progreso(interfaz)
        if not self.solo_lecciones:
            logica.mostrar_primeros_pasos(interfaz)
        if empezar:
            self.empezar_a_usar.emit()   # antes de soltar la cámara: así no se apaga
        self._soltar_camara()
        self.cerrar()
        self.progreso_cambiado.emit()
        self.terminado.emit()
        if destino:
            self.ir_a.emit(destino)

    def al_cerrar(self):
        self._cerrando = True
        self._turno += 1
        actual = self.pila.currentWidget()
        if actual is not None:
            actual.al_salir()

    # ---------- Teclado ----------

    def keyPressEvent(self, e):
        tecla = e.key()
        if tecla == Qt.Key_Escape:
            self._saltar()
        elif tecla in (Qt.Key_Return, Qt.Key_Enter):
            enfocado = self.focusWidget()
            if isinstance(enfocado, QAbstractButton) and enfocado.isCheckable():
                enfocado.click()   # Intro sobre una opción (p. ej. un perfil): la elige y sigue
                self._al_siguiente()
            elif isinstance(enfocado, QAbstractButton) and enfocado is not self.siguiente:
                enfocado.click()   # Intro sobre un botón lo pulsa (Qt solo lo hace en diálogos)
            else:
                self._al_siguiente()
        else:
            super().keyPressEvent(e)

    def _retener_foco(self, antes, ahora):
        """Mientras está abierto, Tab no sale del tutorial: del último control se vuelve al
        primero y al revés (la ventana de detrás no se puede usar)."""
        if self._cerrando or not self.isVisible() or ahora is None or ahora is self or self.isAncestorOf(ahora):
            return
        if ahora.window() is not self.window():
            return   # otra ventana (un menú desplegable, el sistema): no se toca
        hacia_atras = antes is self.boton_saltar
        destino = self.siguiente if hacia_atras else self.boton_saltar
        destino.setFocus(Qt.BacktabFocusReason if hacia_atras else Qt.TabFocusReason)

    # ---------- Lo que llega de la cámara (solo al paso a la vista) ----------

    def _actual_con_camara(self):
        if not self.isVisible():
            return None
        paso = self.pasos[self.paso]
        return paso if paso.usa_camara else None

    def al_fotograma(self, imagen):
        if not self.isVisible() or not self.encendio_camara:
            return
        self.camara.mostrar(imagen)
        self.camara_funciona = self.camara_probada = True
        paso = self._actual_con_camara()
        if paso is not None:
            paso.al_fotograma()

    def al_mano(self, datos):
        paso = self._actual_con_camara()
        if paso is not None:
            paso.al_mano(datos, time.monotonic())

    def al_calidad(self, calidad):
        paso = self._actual_con_camara()
        if paso is not None:
            paso.al_calidad(calidad)

    def poner_esqueletos(self, esqueletos):
        if self.isVisible() and self.encendio_camara:
            self.camara.poner_esqueletos(esqueletos)

    def al_cambiar_camara(self, encendida):
        if not self.isVisible():
            return
        if not encendida:
            self.camara_funciona = False
            self.camara.apagar()
        for paso in self.pasos:
            paso.al_cambiar_camara(encendida)

    def al_error(self, mensaje):
        if not self.isVisible() or not self.encendio_camara:
            return
        self.camara_funciona = False
        if self.pasos[self.paso].clave != "camara" and self.pasos[self.paso].usa_camara:
            self._ir(self._indice("camara"))
        self.por_clave["camara"].al_error(mensaje)

    # ---------- Capturas (herramientas/capturas.py --tutorial) ----------

    @property
    def ESTADOS_CAPTURA(self):
        def pista(t):
            leccion = t.por_clave["gestos"].curso.leccion
            if leccion is not None:
                leccion.inicio -= logica.SALTAR_TRAS + 1
        def fallo(t):
            t._soltar_camara()   # sin imagen: así se ve el aviso como cuando falla de verdad
            t.por_clave["camara"].mostrar_fallo("en_uso", ["Zoom"], 2)
        return [
            (0, "", None), (1, "", None),
            (1, "error", fallo),
            (2, "", None), (3, "", None), (4, "", None), (4, "pista", pista), (5, "", None),
            (5, "accion", lambda t: t.por_clave["prueba"].escenario.hacer({"tipo": "subir_volumen"})),
            (6, "", None), (7, "", None),
        ]
