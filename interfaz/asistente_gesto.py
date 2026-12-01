"""Asistente para crear (o regrabar) un gesto personalizado, en cuatro pasos:

  1. Datos:  nombre, tipo (pose, movimiento o secuencia de dos poses) y mano.
  2. Grabar: varias muestras con cuenta atrás (las secuencias se saltan este paso).
  3. Probar: parecido en directo con lo grabado y avisos si se parece a otro gesto.
  4. Acción: qué hace el gesto, y guardar.

Mientras esta página está abierta la aplicación no ejecuta ninguna acción.
Solo se guardan coordenadas de la mano, nunca imágenes.
"""
import copy
import time

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QFrame, QHBoxLayout, QLabel,
                               QLineEdit, QProgressBar, QPushButton, QStackedWidget, QVBoxLayout,
                               QWidget)

import acciones
import config as configuracion
from motor import personalizados as pers
from motor.caracteristicas import etiqueta_principal
from motor.detector import umbral_pose
from interfaz.controles import Deslizador
from interfaz.pagina_gestos import MANOS
from interfaz.vista_camara import VistaCamara

PASOS = ["Datos", "Grabar", "Probar", "Acción"]
TIPOS = {"pose": "Pose (mantener la mano en una forma)",
         "movimiento": "Movimiento (dibujar una trayectoria con la mano)",
         "secuencia": "Secuencia de dos poses (una y luego otra)"}
MUESTRAS_RECOMENDADAS = 5
MUESTRAS_MINIMAS = 3
SEGUNDOS_POSE = 0.6        # cuánto se graba de cada muestra de pose
SEGUNDOS_MOVIMIENTO = 2.5  # tiempo para hacer el movimiento


def tarjeta():
    marco = QFrame(objectName="tarjeta")
    capa = QVBoxLayout(marco)
    capa.setContentsMargins(20, 18, 20, 18)
    capa.setSpacing(10)
    return marco, capa


class AsistenteGesto(QWidget):
    pedir_camara = Signal(bool)   # encender/apagar la cámara para grabar y probar
    guardado = Signal(str)        # id del gesto guardado

    def __init__(self, config):
        super().__init__()
        self.config = config
        self.editando = None       # gesto que se está regrabando (o None si es nuevo)
        self.muestras = []
        self.etiquetas = []        # pose que veía el reconocedor en cada muestra (para avisos)
        self.duraciones = []
        self.grabando = None       # None, "pose" o "movimiento"
        self.inicio_grabacion = 0.0
        self.recogido = []
        self.cuenta = 0
        self.seguidor = pers.Seguidor()
        self.reconocido_hasta = 0.0
        self.temporizador = QTimer(interval=1000)
        self.temporizador.timeout.connect(self._tic_cuenta_atras)

        capa = QVBoxLayout(self)
        capa.setContentsMargins(28, 24, 28, 24)
        capa.setSpacing(14)
        self.titulo = QLabel("Crear gesto", objectName="titulo_pagina")
        capa.addWidget(self.titulo)

        self.indicador = QHBoxLayout()
        self.etiquetas_pasos = []
        for i, nombre in enumerate(PASOS):
            etiqueta = QLabel(f"{i + 1}  {nombre}", objectName="paso")
            self.etiquetas_pasos.append(etiqueta)
            self.indicador.addWidget(etiqueta)
            if i < len(PASOS) - 1:
                self.indicador.addWidget(QLabel("—", objectName="secundario"))
        self.indicador.addStretch()
        capa.addLayout(self.indicador)
        capa.addWidget(QLabel("Mientras estás en esta página no se ejecuta ninguna acción.",
                              objectName="secundario"))

        self.paginas = QStackedWidget()
        self.paginas.addWidget(self._paso_datos())
        self.paginas.addWidget(self._paso_grabar())
        self.paginas.addWidget(self._paso_probar())
        self.paginas.addWidget(self._paso_accion())
        capa.addWidget(self.paginas, stretch=1)

        pie = QHBoxLayout()
        self.boton_atras = QPushButton("← Atrás")
        self.boton_siguiente = QPushButton("Siguiente →", objectName="boton_principal")
        self.boton_siguiente.setMinimumWidth(180)
        pie.addWidget(self.boton_atras)
        pie.addStretch()
        pie.addWidget(self.boton_siguiente)
        capa.addLayout(pie)
        self.boton_atras.clicked.connect(lambda: self._ir(self._anterior()))
        self.boton_siguiente.clicked.connect(self._al_siguiente)

        self.nuevo()

    # ---------- Construcción de cada paso ----------

    def _paso_datos(self):
        marco, capa = tarjeta()
        formulario = QFormLayout()
        formulario.setVerticalSpacing(14)
        self.nombre = QLineEdit(placeholderText="Por ejemplo: Saludo, Círculo, Rock…")
        self.nombre.setMaxLength(40)
        formulario.addRow("Nombre", self.nombre)
        self.tipo = QComboBox()
        for clave, texto in TIPOS.items():
            self.tipo.addItem(texto, clave)
        formulario.addRow("Tipo", self.tipo)
        self.mano = QComboBox()
        for clave, texto in MANOS.items():
            self.mano.addItem(texto, clave)
        formulario.addRow("Mano", self.mano)
        self.desde = QComboBox()
        self.hasta = QComboBox()
        self.etiqueta_desde, self.etiqueta_hasta = QLabel("Primera pose"), QLabel("Segunda pose")
        formulario.addRow(self.etiqueta_desde, self.desde)
        formulario.addRow(self.etiqueta_hasta, self.hasta)
        capa.addLayout(formulario)
        self.error_datos = QLabel(objectName="aviso")
        self.error_datos.hide()
        capa.addWidget(self.error_datos)
        capa.addStretch()
        self.tipo.currentIndexChanged.connect(self._mostrar_campos_secuencia)
        return marco

    def _paso_grabar(self):
        contenedor = QWidget()
        capa = QHBoxLayout(contenedor)
        capa.setContentsMargins(0, 0, 0, 0)
        capa.setSpacing(16)
        self.camara_grabar = VistaCamara("Encendiendo la cámara…")
        capa.addWidget(self.camara_grabar, stretch=3)
        marco, c = tarjeta()
        self.instrucciones = QLabel(wordWrap=True)
        self.contador = QLabel(objectName="gesto_grande")
        self.puntos_muestras = QLabel(objectName="puntos_muestras")
        self.estado_grabacion = QLabel(objectName="secundario", wordWrap=True)
        self.boton_grabar = QPushButton("Grabar muestra", objectName="boton_principal")
        self.boton_repetir = QPushButton("Repetir la última")
        self.boton_borrar = QPushButton("Borrar todas")
        for w in (self.instrucciones, self.contador, self.puntos_muestras, self.estado_grabacion):
            c.addWidget(w)
        c.addStretch()
        for w in (self.boton_grabar, self.boton_repetir, self.boton_borrar):
            c.addWidget(w)
        capa.addWidget(marco, stretch=2)
        self.boton_grabar.clicked.connect(self._empezar_cuenta_atras)
        self.boton_repetir.clicked.connect(self._repetir_ultima)
        self.boton_borrar.clicked.connect(self._borrar_muestras)
        return contenedor

    def _paso_probar(self):
        contenedor = QWidget()
        capa = QHBoxLayout(contenedor)
        capa.setContentsMargins(0, 0, 0, 0)
        capa.setSpacing(16)
        self.camara_probar = VistaCamara("Encendiendo la cámara…")
        capa.addWidget(self.camara_probar, stretch=3)
        marco, c = tarjeta()
        c.addWidget(QLabel("Haz el gesto para comprobar que se reconoce.", wordWrap=True))
        c.addWidget(QLabel("Parecido", objectName="titulo_tarjeta"))
        self.barra_parecido = QProgressBar(maximum=100, textVisible=False)
        self.texto_parecido = QLabel("—", objectName="secundario")
        self.reconocido = QLabel(objectName="gesto_grande")
        c.addWidget(self.barra_parecido)
        c.addWidget(self.texto_parecido)
        c.addWidget(self.reconocido)
        c.addWidget(QLabel("Sensibilidad", objectName="titulo_tarjeta"))
        self.sensibilidad = Deslizador(0.1, 0.9, 0.05, "{:.0%}")
        self.sensibilidad.cambiado.connect(self._actualizar_umbral)
        c.addWidget(self.sensibilidad)
        self.texto_umbral = QLabel(objectName="secundario")
        c.addWidget(self.texto_umbral)
        self.avisos = QLabel(objectName="aviso", wordWrap=True)
        c.addWidget(self.avisos)
        c.addStretch()
        capa.addWidget(marco, stretch=2)
        return contenedor

    def _paso_accion(self):
        marco, capa = tarjeta()
        formulario = QFormLayout()
        formulario.setVerticalSpacing(14)
        self.accion = QComboBox()
        formulario.addRow("Acción", self.accion)
        self.valor = QLineEdit()
        self.etiqueta_valor = QLabel("Valor")
        formulario.addRow(self.etiqueta_valor, self.valor)
        self.activar = QCheckBox("Activar el gesto al guardarlo")
        formulario.addRow("", self.activar)
        capa.addLayout(formulario)
        self.resumen = QLabel(objectName="secundario", wordWrap=True)
        capa.addWidget(self.resumen)
        self.avisos_final = QLabel(objectName="aviso", wordWrap=True)
        capa.addWidget(self.avisos_final)
        capa.addStretch()
        self.accion.currentIndexChanged.connect(self._mostrar_valor)
        return marco

    # ---------- Empezar ----------

    def nuevo(self):
        """Prepara el asistente para crear un gesto desde cero."""
        self.editando = None
        self.titulo.setText("Crear gesto")
        self.nombre.setText("")
        self.nombre.setEnabled(True)
        self.tipo.setEnabled(True)
        self.tipo.setCurrentIndex(0)
        self.mano.setCurrentIndex(0)
        self.sensibilidad.poner(0.5)
        self._borrar_muestras()
        self._rellenar_poses()
        self._ir(0)

    def regrabar(self, gesto):
        """Vuelve a grabar las muestras de un gesto personalizado existente."""
        self.nuevo()
        self.editando = gesto
        self.titulo.setText(f"Regrabar «{gesto['nombre']}»")
        self.nombre.setText(gesto["nombre"])
        self.tipo.setCurrentIndex(self.tipo.findData(gesto["tipo"]))
        self.tipo.setEnabled(False)  # cambiar el tipo sería otro gesto
        self.mano.setCurrentIndex(self.mano.findData(gesto["mano"]))
        self.sensibilidad.poner(gesto["sensibilidad"])
        self._ir(1)

    def al_salir(self):
        """La página deja de verse: se para la grabación y se apaga la cámara."""
        self.temporizador.stop()
        self.grabando = None
        self.pedir_camara.emit(False)

    def al_entrar(self):
        if self.paginas.currentIndex() in (1, 2):
            self.pedir_camara.emit(True)

    # ---------- Navegación ----------

    def _tipo(self):
        return self.tipo.currentData()

    def _anterior(self):
        actual = self.paginas.currentIndex()
        if self._tipo() == "secuencia" and actual == 3:
            return 0
        return max(0, actual - 1)

    def _ir(self, paso):
        self.temporizador.stop()
        self.grabando = None
        self.paginas.setCurrentIndex(paso)
        for i, etiqueta in enumerate(self.etiquetas_pasos):
            etiqueta.setProperty("actual", i == paso)
            etiqueta.style().unpolish(etiqueta)
            etiqueta.style().polish(etiqueta)
        self.boton_atras.setVisible(paso > 0 and not (self.editando and paso == 1))
        self.boton_siguiente.setText("Guardar gesto" if paso == 3 else "Siguiente →")
        self.pedir_camara.emit(paso in (1, 2))
        if paso == 1:
            self._preparar_grabar()
        elif paso == 2:
            self._preparar_probar()
        elif paso == 3:
            self._preparar_accion()
        self._actualizar_botones()

    def _al_siguiente(self):
        paso = self.paginas.currentIndex()
        if paso == 0:
            error = self._validar_datos()
            self.error_datos.setText(error or "")
            self.error_datos.setVisible(bool(error))
            if not error:
                self._ir(3 if self._tipo() == "secuencia" else 1)
        elif paso < 3:
            self._ir(paso + 1)
        else:
            self._guardar()

    def _validar_datos(self):
        nombre = self.nombre.text().strip()
        if not nombre:
            return "Escribe un nombre para el gesto."
        repetido = any(g["nombre"].lower() == nombre.lower() and g is not self.editando
                       for g in self.config["gestos"])
        if repetido:
            return "Ya hay un gesto con ese nombre."
        if self._tipo() == "secuencia" and self.desde.currentData() == self.hasta.currentData():
            return "Las dos poses de la secuencia tienen que ser distintas."
        return None

    def _actualizar_botones(self):
        paso = self.paginas.currentIndex()
        if paso == 1:
            self.boton_siguiente.setEnabled(len(self.muestras) >= MUESTRAS_MINIMAS and not self.grabando)
        else:
            self.boton_siguiente.setEnabled(True)
        n = len(self.muestras)
        self.boton_grabar.setEnabled(not self.grabando and not self.temporizador.isActive())
        self.boton_repetir.setEnabled(n > 0 and not self.grabando)
        self.boton_borrar.setEnabled(n > 0 and not self.grabando)

    # ---------- Paso 1: datos ----------

    def _rellenar_poses(self):
        for combo in (self.desde, self.hasta):
            combo.clear()
            for pose in configuracion.poses_disponibles(self.config):
                combo.addItem(configuracion.nombre_gesto(pose), pose)
        self.hasta.setCurrentIndex(1)
        self._mostrar_campos_secuencia()

    def _mostrar_campos_secuencia(self):
        es_secuencia = self._tipo() == "secuencia"
        for w in (self.desde, self.hasta, self.etiqueta_desde, self.etiqueta_hasta):
            w.setVisible(es_secuencia)
        if not self.editando:
            self._borrar_muestras()  # las muestras de otro tipo no sirven

    # ---------- Paso 2: grabar ----------

    def _preparar_grabar(self):
        if self._tipo() == "pose":
            self.instrucciones.setText(
                "Pon la mano en la forma que quieras y mantenla quieta. Tras la cuenta atrás "
                f"se graba {SEGUNDOS_POSE:.1f} s. Graba {MUESTRAS_RECOMENDADAS} muestras moviendo "
                "un poco la mano entre una y otra (más cerca, más lejos, algo girada).")
        else:
            self.instrucciones.setText(
                "Tras la cuenta atrás, haz el movimiento completo (tienes "
                f"{SEGUNDOS_MOVIMIENTO:.1f} s). Empieza y termina con la mano quieta un instante. "
                f"Graba {MUESTRAS_RECOMENDADAS} muestras.")
        self._mostrar_progreso()

    def _mostrar_progreso(self):
        n = len(self.muestras)
        self.contador.setText(f"Muestra {min(n + 1, MUESTRAS_RECOMENDADAS)} de {MUESTRAS_RECOMENDADAS}"
                              if n < MUESTRAS_RECOMENDADAS else f"{n} muestras grabadas")
        # Mismo carácter para hechas y pendientes (solo cambia el color), así miden lo mismo
        hechas = "●" * n
        pendientes = "●" * max(0, MUESTRAS_RECOMENDADAS - n)
        self.puntos_muestras.setText(f"{hechas}<span style='color:#5b616b'>{pendientes}</span>")
        self._actualizar_botones()

    def _empezar_cuenta_atras(self):
        self.cuenta = 3
        self.camara_grabar.superponer("3")
        self.estado_grabacion.setText("Prepárate…")
        self.temporizador.start()
        self._actualizar_botones()

    def _tic_cuenta_atras(self):
        self.cuenta -= 1
        if self.cuenta > 0:
            self.camara_grabar.superponer(str(self.cuenta))
            return
        self.temporizador.stop()
        self.grabando = self._tipo()
        self.inicio_grabacion = time.monotonic()
        self.recogido = []
        self.seguidor.vaciar()
        self.camara_grabar.superponer("● Grabando" if self.grabando == "pose" else "¡Ahora!")
        self.estado_grabacion.setText("Grabando…")
        self._actualizar_botones()

    def _recoger(self, datos, ahora):
        """Durante la grabación, guarda lo que llega de cada fotograma."""
        if self.grabando == "pose":
            if datos:
                lectura = datos["lectura"]
                self.recogido.append((pers.normalizar_pose(lectura["mundo"], lectura["mano"]),
                                      etiqueta_principal(datos["poses"])))
            if ahora - self.inicio_grabacion >= SEGUNDOS_POSE:
                self._terminar_pose()
        elif self.grabando == "movimiento":
            if datos:
                self.seguidor.anadir(ahora, datos["lectura"])
            if ahora - self.inicio_grabacion >= SEGUNDOS_MOVIMIENTO:
                self._terminar_movimiento(ahora)

    def _terminar_pose(self):
        self.grabando = None
        self.camara_grabar.superponer("")
        if len(self.recogido) < 5:
            self.estado_grabacion.setText("✖ No se veía bien la mano. Vuelve a intentarlo.")
        else:
            self.muestras.append(pers.media_poses([p for p, _ in self.recogido]))
            etiquetas = [e for _, e in self.recogido]
            self.etiquetas.append(max(set(etiquetas), key=etiquetas.count))
            self.estado_grabacion.setText("✔ Muestra grabada.")
        self._mostrar_progreso()

    def _terminar_movimiento(self, ahora):
        self.grabando = None
        self.camara_grabar.superponer("")
        puntos, tiempos = self.seguidor.ultimos(SEGUNDOS_MOVIMIENTO + 1, ahora, con_tiempos=True)
        trayectoria = pers.normalizar_trayectoria(puntos)
        if trayectoria is None:
            self.estado_grabacion.setText("✖ No se ha detectado movimiento suficiente "
                                          "(¿se veía la mano?). Vuelve a intentarlo.")
        else:
            inicio, fin = pers.tramo_en_movimiento(puntos)
            self.duraciones.append(tiempos[fin - 1] - tiempos[inicio])
            self.muestras.append(trayectoria)
            self.estado_grabacion.setText("✔ Muestra grabada.")
        self.seguidor.vaciar()
        self._mostrar_progreso()

    def _repetir_ultima(self):
        if self.muestras:
            self.muestras.pop()
            if self.etiquetas and self._tipo() == "pose":
                self.etiquetas.pop()
            if self.duraciones and self._tipo() == "movimiento":
                self.duraciones.pop()
        self.estado_grabacion.setText("Última muestra borrada.")
        self._mostrar_progreso()

    def _borrar_muestras(self):
        self.muestras, self.etiquetas, self.duraciones = [], [], []
        if hasattr(self, "estado_grabacion"):
            self.estado_grabacion.setText("")
            self._mostrar_progreso()

    # ---------- Paso 3: probar ----------

    def _gesto_provisional(self):
        """El gesto tal como quedaría, para probarlo y compararlo con los demás."""
        gesto = {"id": self.editando["id"] if self.editando else "__nuevo__",
                 "nombre": self.nombre.text().strip(), "tipo": self._tipo(),
                 "mano": self.mano.currentData(), "personalizado": True,
                 "muestras": self.muestras,
                 "duracion": sum(self.duraciones) / len(self.duraciones) if self.duraciones else 1.0}
        if self.editando and not self.muestras:
            gesto["muestras"] = self.editando["muestras"]
        return gesto

    def _preparar_probar(self):
        self.seguidor.vaciar()
        self.barra_parecido.setValue(0)
        self.texto_parecido.setText("—")
        self.reconocido.setText("")
        self._actualizar_umbral(self.sensibilidad.valor())
        avisos = pers.parecidos(self._gesto_provisional(), self.config["gestos"], self.etiquetas,
                                configuracion.NOMBRES_GESTOS)
        self.textos_avisos = [f"⚠ Se parece mucho a «{nombre}» ({p:.0%})." for nombre, p in avisos]
        self.avisos.setText("\n".join(self.textos_avisos))
        self.avisos.setVisible(bool(avisos))

    def _actualizar_umbral(self, sensibilidad):
        self.texto_umbral.setText(f"Se reconoce a partir de {umbral_pose(sensibilidad):.0%} de parecido")

    def _probar(self, datos, ahora):
        gesto = self._gesto_provisional()
        if datos is None:
            self.seguidor.vaciar()
            parecido = 0.0
        elif gesto["tipo"] == "pose":
            lectura = datos["lectura"]
            parecido = pers.parecido_pose(pers.normalizar_pose(lectura["mundo"], lectura["mano"]),
                                          gesto["muestras"])
        else:
            self.seguidor.anadir(ahora, datos["lectura"])
            parecido = pers.puntuar(datos["lectura"], [gesto], self.seguidor, ahora).get(
                pers.clave(gesto["id"]), 0.0)
        if datos and gesto["mano"] not in ("cualquiera", datos["lectura"]["mano"]):
            parecido = 0.0  # se ha hecho con la otra mano
        self.barra_parecido.setValue(int(parecido * 100))
        self.texto_parecido.setText(f"{parecido:.0%}")
        if parecido >= umbral_pose(self.sensibilidad.valor()):
            self.reconocido.setText("✔ Reconocido")
            self.reconocido_hasta = ahora + 1.0
            if gesto["tipo"] == "movimiento":
                self.seguidor.vaciar()  # como en el uso real: tras reconocerlo se empieza de cero
        elif ahora > self.reconocido_hasta:
            self.reconocido.setText("")

    # ---------- Paso 4: acción ----------

    def _preparar_accion(self):
        tipo = self._tipo()
        anterior = self.accion.currentData()
        self.accion.blockSignals(True)
        self.accion.clear()
        for clave, datos in acciones.ACCIONES.items():
            if tipo == "movimiento" and datos["delicada"]:
                continue  # un movimiento no se puede "mantener"
            self.accion.addItem(datos["nombre"], clave)
        actual = self.editando["accion"]["tipo"] if self.editando else anterior
        self.accion.setCurrentIndex(max(0, self.accion.findData(actual)))
        self.accion.blockSignals(False)
        if self.editando:
            self.valor.setText(str(self.editando["accion"].get("valor", "")))
            self.activar.setChecked(self.editando["activo"])
        self._mostrar_valor()
        if tipo == "secuencia":
            texto = (f"Secuencia: {configuracion.nombre_gesto(self.desde.currentData())} → "
                     f"{configuracion.nombre_gesto(self.hasta.currentData())}")
            self.avisos_final.hide()
        else:
            texto = f"{len(self.muestras) or len(self.editando['muestras'])} muestras grabadas."
            self.avisos_final.setText("\n".join(getattr(self, "textos_avisos", [])))
            self.avisos_final.setVisible(bool(getattr(self, "textos_avisos", [])))
        self.resumen.setText(f"«{self.nombre.text().strip()}» · {texto}")

    def _mostrar_valor(self):
        datos = acciones.ACCIONES.get(self.accion.currentData(), {})
        parametro = datos.get("parametro")
        self.valor.setVisible(bool(parametro))
        self.etiqueta_valor.setVisible(bool(parametro))
        self.valor.setPlaceholderText(parametro or "")
        if not self.editando:
            self.valor.clear()

    def _guardar(self):
        accion = {"tipo": self.accion.currentData()}
        if acciones.ACCIONES[accion["tipo"]]["parametro"] and self.valor.text().strip():
            accion["valor"] = self.valor.text().strip()
        tipo = self._tipo()

        if self.editando:  # regrabar: se cambian las muestras y lo editado, se conserva el resto
            gesto = self.editando
            gesto.update(nombre=self.nombre.text().strip(), mano=self.mano.currentData(),
                         sensibilidad=self.sensibilidad.valor(), accion=accion,
                         activo=self.activar.isChecked(), revisar=False)
            if self.muestras:
                gesto["muestras"] = copy.deepcopy(self.muestras)
                if tipo == "movimiento" and self.duraciones:
                    gesto["duracion"] = sum(self.duraciones) / len(self.duraciones)
        else:
            nombre = self.nombre.text().strip()
            gesto = {"id": configuracion.nuevo_id(self.config, nombre), "nombre": nombre,
                     "tipo": tipo, "mano": self.mano.currentData(), "accion": accion,
                     "sensibilidad": self.sensibilidad.valor(), "activo": self.activar.isChecked()}
            if tipo == "secuencia":
                gesto.update(desde=self.desde.currentData(), hasta=self.hasta.currentData())
            else:
                gesto.update(personalizado=True, muestras=copy.deepcopy(self.muestras))
                if tipo == "pose":
                    gesto["pose"] = pers.clave(gesto["id"])
                else:
                    gesto["duracion"] = sum(self.duraciones) / len(self.duraciones)
            configuracion.completar_gesto(gesto)
            self.config["gestos"].append(gesto)

        configuracion.registrar_nombres(self.config)
        self.guardado.emit(gesto["id"])
        self.nuevo()

    # ---------- Datos que llegan del hilo de cámara ----------

    def al_fotograma(self, imagen):
        paso = self.paginas.currentIndex()
        if paso == 1:
            self.camara_grabar.mostrar(imagen)
        elif paso == 2:
            self.camara_probar.mostrar(imagen)

    def al_mano(self, datos):
        ahora = time.monotonic()
        paso = self.paginas.currentIndex()
        if paso == 1 and self.grabando:
            self._recoger(datos, ahora)
        elif paso == 2:
            self._probar(datos, ahora)

    def al_cambiar_camara(self, encendida):
        if not encendida:
            for vista in (self.camara_grabar, self.camara_probar):
                vista.apagar()
