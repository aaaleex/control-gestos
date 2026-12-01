# control-gestos ✋

Programa para Windows que reconoce gestos de la mano con la webcam y ejecuta acciones en el PC.
Tiene una ventana para ver lo que detecta, vive en la bandeja del sistema y solo usa la cámara
cuando tú lo activas.

> **Versión 2 en desarrollo.** Ya funciona la interfaz base (Inicio + bandeja) con palma ↔ puño.
> Los gestos nuevos, el creador de gestos personalizados, la apariencia y los ajustes llegan en
> las siguientes fases.

| Gesto | Acción |
|---|---|
| ✋ Palma abierta → ✊ puño | Minimiza todas las ventanas |
| ✊ Puño → ✋ palma abierta | Vuelve a mostrar las ventanas (solo si las minimizó el programa) |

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
esqueleto de la mano, el gesto detectado, si es la mano izquierda o derecha y la confianza.
Para que un gesto cuente:

1. Muestra la **palma abierta** un instante (aparece *Pose confirmada: Palma abierta*).
2. Cierra el **puño** en menos de 1 segundo → las ventanas se minimizan.
3. Espera un momento, abre la **palma** → las ventanas vuelven.

Cada acción queda apuntada en el **historial**. El icono de la bandeja se pone de color cuando está
activo y gris cuando no; con clic izquierdo abre la ventana y con clic derecho tiene un menú rápido.
Si ejecutas `iniciar.bat` estando ya abierto, simplemente se muestra la ventana.

Los mensajes de la última ejecución quedan en `datos\control-gestos.log`.

---

## Configuración

Se guarda en `datos\config.json` (se crea al arrancar y no se sube a git). Hasta que lleguen las
páginas de Apariencia y Ajustes, se puede editar a mano con el programa cerrado:

| Sección | Qué contiene |
|---|---|
| `atajos` | `activar_desactivar` y `salir`, p. ej. `"<ctrl>+<alt>+g"` (también `<shift>`, `<cmd>`, `<f1>`...) |
| `camara` | `indice` (0 = primera webcam) y `fps` |
| `deteccion` | `confianza_minima`, `tiempo_estable`, `tiempo_max_cambio`, `pausa_tras_accion`, `tiempo_sin_mano` |
| `interfaz` | `tema`, `color`, `mostrar_camara`, `esqueleto`, `iniciar_minimizado` |
| `gestos` | lista de gestos: tipo, poses, mano, si está activo y la acción |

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
  secuencias.py         detecta transiciones entre poses (palma → puño...). Sin cámara: se puede probar
interfaz/
  ventana.py            ventana principal con menú lateral
  pagina_inicio.py      estado, cámara, gesto detectado e historial
  bandeja.py            icono de la bandeja del sistema
  estilos.py            tema oscuro/claro y color principal
tests/                  pruebas de secuencias, atajos y configuración (no necesitan cámara)
```

- Los gestos son **transiciones**: cada pose debe mantenerse `tiempo_estable` segundos y el cambio
  completarse en `tiempo_max_cambio`. Fotogramas sueltos sin gesto claro entre medias se toleran;
  otra pose distinta rompe la secuencia.
- Minimizar/restaurar usa `MinimizeAll` y `UndoMinimizeALL` de `Shell.Application` (no `Win+D`,
  que alterna y se puede desincronizar).
- La cámara y el reconocimiento van en su propio hilo. Las acciones se ejecutan en el hilo de la
  interfaz. Desactivado, el hilo de cámara duerme esperando un aviso: sin cámara y sin consumo.
- Solo puede haber una copia del programa abierta a la vez.

## Problemas frecuentes

| Problema | Solución |
|---|---|
| Aviso "No se pudo abrir la cámara" | Otra aplicación la está usando, o prueba otro `indice` en `camara` |
| El atajo no hace nada | Puede que otra aplicación use la misma combinación: cámbiala en `datos\config.json` |
| No veo la ventana | Está en la bandeja del sistema (junto al reloj; puede estar en la flecha ^) |
| Ver qué está pasando | Arranca con `iniciar_consola.bat` o mira `datos\control-gestos.log` |

## Tecnología

Python · [MediaPipe Gesture Recognizer](https://ai.google.dev/edge/mediapipe/solutions/vision/gesture_recognizer) · OpenCV · PySide6 · pynput · pywin32
