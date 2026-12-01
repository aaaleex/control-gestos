# control-gestos ✋

Programa para Windows que reconoce gestos de la mano con la webcam y ejecuta acciones en el PC.
Tiene una ventana para ver lo que detecta, vive en la bandeja del sistema y solo usa la cámara
cuando tú lo activas.

> **Versión 2 en desarrollo.** Ya funcionan la interfaz base (Inicio + bandeja), el catálogo de
> gestos y acciones y la página Gestos. El creador de gestos personalizados, la apariencia, los
> ajustes y exportar/importar llegan en las siguientes fases.

Viene con palma ↔ puño activado; el resto de gestos están **desactivados** hasta que los
actives en la página **Gestos** (así no se disparan cosas sin querer):

| Tipo | Gestos incluidos |
|---|---|
| **Secuencia** (dos poses seguidas) | Palma → puño (minimizar ventanas) · Puño → palma (restaurar) |
| **Pose mantenida** | Pulgar arriba/abajo, victoria, índice arriba, *I love you*, pellizco, OK, 1–5 dedos levantados |
| **Movimiento** | Deslizar a la izquierda, derecha, arriba o abajo |

Cada gesto se puede limitar a la **mano izquierda o derecha**, y tiene su propia **acción**,
**sensibilidad**, **tiempo mantenido** y **pausa**. Los cambios se aplican al momento.

**Acciones disponibles:** minimizar/restaurar ventanas, cambiar de ventana (Alt+Tab), cerrar
ventana (Alt+F4), subir/bajar volumen, silenciar, reproducir/pausar, canción siguiente/anterior,
captura de pantalla (se guarda en *Imágenes\control-gestos*), scroll arriba/abajo, pulsar un atajo
de teclado, abrir un programa, una carpeta o una web, bloquear el equipo y desactivar el reconocimiento.

**Acciones delicadas** (cerrar ventana, bloquear el equipo): hay que mantener el gesto 1 s más de
lo normal, y no se pueden asignar a un gesto de movimiento.

| Atajo / control | Qué hace |
|---|---|
| `Ctrl+Alt+G` o el botón **Activar** | Activa / desactiva el reconocimiento |
| `Ctrl+Alt+Q` o **Salir** en la bandeja | Cierra el programa |
| La ✕ de la ventana | La esconde en la bandeja (el programa sigue funcionando) |

**Privacidad:** todo se procesa en local y en memoria. No se guarda ni se envía ninguna imagen.
Con el reconocimiento desactivado, la cámara está liberada (luz apagada) y el consumo de CPU es prácticamente nulo.

---

## Requisitos

- Windows 10 u 11
- [Python 3.12](https://www.python.org/downloads/) (MediaPipe también admite 3.9–3.14, pero el proyecto está probado con 3.12)
- Una webcam

## Instalación paso a paso

Abre **PowerShell** y ejecuta:

**1. Descarga el proyecto**

```powershell
git clone https://github.com/aaaleex/control-gestos.git
cd control-gestos
```

(o descarga el ZIP desde GitHub y descomprímelo)

**2. Comprueba tu versión de Python**

```powershell
py -0p
```

Debe aparecer una línea con `3.12` (o 3.9–3.14).

**3. Crea el entorno virtual dentro de la carpeta**

```powershell
py -3.12 -m venv .venv
```

**4. Instala las dependencias**

```powershell
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

**5. Descarga el modelo de gestos** (desde el almacenamiento oficial de Google para MediaPipe)

```powershell
New-Item -ItemType Directory -Force models
Invoke-WebRequest https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/float16/latest/gesture_recognizer.task -OutFile models\gesture_recognizer.task
```

**6. (Opcional) Comprueba que todo está bien**

```powershell
.venv\Scripts\python.exe -m pytest
```

## Uso

- **Doble clic en `iniciar.bat`**: abre la ventana, sin consola.
- **`iniciar_consola.bat`**: lo mismo pero con consola, para ver mensajes y errores.

Pulsa **Activar** (o `Ctrl+Alt+G`): se enciende la cámara y en **Inicio** verás la imagen con el
esqueleto de la mano, el gesto detectado, si es la mano izquierda o derecha, la confianza y los
dedos levantados. Para que palma → puño cuente:

1. Muestra la **palma abierta** un instante.
2. Cierra el **puño** en menos de 1 segundo → las ventanas se minimizan.
3. Espera un momento, abre la **palma** → las ventanas vuelven.

En **Gestos** puedes buscar, activar cada gesto con su interruptor y ajustarlo:

- **Sensibilidad:** más alta = acepta gestos menos claros (y también más falsos positivos).
- **Tiempo mantenido:** cuánto hay que mantener la pose (en una secuencia, cada una de las dos).
- **Pausa después:** tiempo sin disparar nada tras este gesto.
- **Repetir** (poses): la acción se repite mientras mantienes la pose; útil para el volumen.
- **Probar la acción ahora:** ejecuta la acción sin hacer el gesto.

Reglas para que los gestos no choquen entre sí:

- Se dispara un gesto cada vez, con prioridad secuencia > movimiento > pose.
- Si una pose forma parte de una secuencia activa (p. ej. la palma), como pose suelta hay que
  mantenerla al menos 1 s, para dar tiempo a la secuencia.
- Después de un gesto, la pose que estabas haciendo no vuelve a contar hasta que la sueltes.

Cada acción queda apuntada en el **historial**. El icono de la bandeja se pone de color cuando está
activo y gris cuando no; con clic izquierdo abre la ventana y con clic derecho tiene un menú rápido.
Si ejecutas `iniciar.bat` estando ya abierto, simplemente se muestra la ventana.

Los mensajes de la última ejecución quedan en `datos\control-gestos.log`.

### Crear tus propios gestos

En **Crear gesto** hay un asistente de cuatro pasos:

1. **Datos:** nombre, tipo y mano. Tipos: *pose* (una forma de la mano), *movimiento* (una
   trayectoria, p. ej. un círculo) o *secuencia* de dos poses (predefinidas o tuyas).
2. **Grabar:** graba 5 muestras (mínimo 3) con cuenta atrás. En las poses, mueve un poco la mano
   entre muestras (más cerca, más lejos, algo girada); en los movimientos, empieza y termina con
   la mano quieta un instante.
3. **Probar:** haz el gesto y mira el parecido en directo; ajusta la sensibilidad. Si se parece
   demasiado a otro gesto (tuyo o predefinido), te avisa.
4. **Acción:** elige qué hace y guárdalo. Por seguridad viene desactivado salvo que marques
   *Activar el gesto al guardarlo*.

Mientras estás en esta página no se ejecuta ninguna acción. En **Gestos**, los creados por ti
(marcados con ★) se pueden renombrar, **regrabar**, **duplicar** y **borrar**.

Se reconocen comparando con tus muestras: los puntos de la mano normalizados (independientes de
la posición y la distancia a la cámara) en las poses, y la forma de la trayectoria en los
movimientos. Un movimiento cuenta cuando lo terminas (al pararse la mano).
**Solo se guardan coordenadas**, en `datos\gestos_personalizados.json`; nunca imágenes.

---

## Configuración

Se guarda en `datos\config.json` (se crea al arrancar y no se sube a git). Hasta que lleguen las
páginas de Apariencia y Ajustes, se puede editar a mano con el programa cerrado:

| Sección | Qué contiene |
|---|---|
| `atajos` | `activar_desactivar` y `salir`, p. ej. `"<ctrl>+<alt>+g"` (también `<shift>`, `<cmd>`, `<f1>`...) |
| `camara` | `indice` (0 = primera webcam) y `fps` |
| `deteccion` | `confianza_minima` (detectar la mano), `tiempo_estable`, `tiempo_max_cambio`, `tiempo_sin_mano`, `extra_delicadas` |
| `interfaz` | `tema`, `color`, `mostrar_camara`, `esqueleto`, `iniciar_minimizado` |
| `gestos` | lista de gestos: tipo, poses o dirección, mano, si está activo, acción, sensibilidad, tiempos (mejor desde la página Gestos) |

**Desde la versión 1:** al arrancar por primera vez, el `config.json` antiguo se convierte al formato
nuevo conservando tus atajos, cámara, tiempos y secuencias, y se guarda una copia intacta en
`datos\config_v1_copia_seguridad.json`.

---

## Cómo funciona

```
main.py                 arranca la app: ventana, bandeja, atajos e hilo de cámara
config.py               valores por defecto, carga/guardado y migración desde la v1
acciones.py             lo que se ejecuta en el PC (minimizar / restaurar ventanas...)
atajos.py               atajos globales de teclado (pynput)
motor/
  camara_hilo.py        hilo aparte con la cámara y el reconocimiento (la interfaz no se bloquea)
  reconocedor.py        cámara + MediaPipe Gesture Recognizer (API Tasks)
  caracteristicas.py    poses calculadas con los puntos: dedos levantados, pellizco, OK
  movimiento.py         deslizar a izquierda, derecha, arriba o abajo
  detector.py           decide qué gesto se ha hecho (pose, secuencia, movimiento) y sus prioridades
  personalizados.py     gestos grabados: normalizar, comparar poses y trayectorias (DTW), parecidos
interfaz/
  ventana.py            ventana principal con menú lateral
  pagina_inicio.py      estado, cámara, gesto detectado e historial
  pagina_gestos.py      lista de gestos con buscador y sus ajustes
  asistente_gesto.py    asistente para crear y regrabar gestos personalizados
  vista_camara.py       recuadro con la imagen de la cámara
  controles.py          interruptor y deslizador
  bandeja.py            icono de la bandeja del sistema
  estilos.py            tema oscuro/claro y color principal
tests/                  pruebas del detector, características, acciones, atajos y configuración
                        (no necesitan cámara: usan manos sintéticas)
```

- Las poses calculadas usan los puntos 3D "mundo" de MediaPipe (en metros, centrados en la mano)
  y comparan distancias con el tamaño de la propia mano: no dependen de dónde esté la mano en la
  imagen ni de lo lejos que esté. Si el modelo duda pero hay 5 dedos estirados, cuenta como palma
  abierta; con 0, como puño.
- Los deslizamientos miden cuánto se mueve el centro de la palma en medio segundo, en "tamaños de
  mano", y tienen que ser claramente horizontales o verticales.
- En una secuencia, fotogramas sueltos sin gesto claro entre las dos poses se toleran; otra pose
  distinta mantenida rompe la secuencia.
- Minimizar/restaurar usa `MinimizeAll` y `UndoMinimizeALL` de `Shell.Application` (no `Win+D`,
  que alterna y se puede desincronizar).
- La cámara y el reconocimiento van en su propio hilo. Las acciones se ejecutan en el hilo de la
  interfaz. Desactivado, el hilo de cámara duerme esperando un aviso: sin cámara y sin consumo.
- Solo puede haber una copia del programa abierta a la vez.

## Problemas frecuentes

| Problema | Solución |
|---|---|
| Aviso "No se pudo abrir la cámara" | Otra aplicación la está usando, o prueba otro `indice` en `camara` |
| Aviso "La cámara envía imagen negra" | Está tapada o desactivada (muchos portátiles tienen una tecla o tapa de cámara) |
| Un gesto no se reconoce bien | Sube su **sensibilidad** en Gestos, o mira en Inicio qué detecta y con qué confianza |
| Un gesto se dispara sin querer | Baja su sensibilidad o sube su tiempo mantenido |
| El atajo no hace nada | Puede que otra aplicación use la misma combinación: cámbiala en `datos\config.json` |
| No veo la ventana | Está en la bandeja del sistema (junto al reloj; puede estar en la flecha ^) |
| Ver qué está pasando | Arranca con `iniciar_consola.bat` o mira `datos\control-gestos.log` |

## Tecnología

Python · [MediaPipe Gesture Recognizer](https://ai.google.dev/edge/mediapipe/solutions/vision/gesture_recognizer) · OpenCV · PySide6 · pynput · pywin32
