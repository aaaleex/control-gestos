# control-gestos ✋

Programa para Windows que reconoce gestos de la mano con la webcam y ejecuta acciones en el PC.
Se queda en segundo plano y solo usa la cámara cuando tú lo activas con un atajo de teclado.

| Gesto | Acción |
|---|---|
| ✋ Palma abierta → ✊ puño | Minimiza todas las ventanas |
| ✊ Puño → ✋ palma abierta | Vuelve a mostrar las ventanas (solo si las minimizó el programa) |

| Atajo | Qué hace |
|---|---|
| `Ctrl+Alt+G` | Activa / desactiva el reconocimiento |
| `Ctrl+Alt+Q` | Cierra el programa |
| `Esc` (en la vista previa) | Desactiva el reconocimiento |

**Privacidad:** todo se procesa en local y en memoria. No se guarda ni se envía ninguna imagen.
Con el reconocimiento desactivado, la cámara está liberada (luz apagada) y el programa no consume CPU.

---

## Requisitos

- Windows 10 u 11
- [Python 3.12](https://www.python.org/downloads/) (MediaPipe también admite 3.9–3.14, pero el proyecto está probado con 3.12)
- Una webcam

## Instalación paso a paso

Abre **PowerShell** en la carpeta del proyecto y ejecuta:

**1. Descarga el proyecto**

```powershell
git clone https://github.com/<tu-usuario>/control-gestos.git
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

- **Doble clic en `iniciar.bat`**: arranca el programa en segundo plano, sin ventana.
- **`iniciar_consola.bat`**: lo mismo pero con consola, para ver mensajes y errores.

Al arrancar no pasa nada visible: el programa espera. Pulsa `Ctrl+Alt+G`, oirás un pitido agudo,
se encenderá la cámara y aparecerá la vista previa. Para que un gesto cuente:

1. Muestra la **palma abierta** un instante (en la vista previa aparecerá *Pose confirmada: Palma abierta*).
2. Cierra el **puño** en menos de 1 segundo → las ventanas se minimizan.
3. Espera un momento, abre la **palma** → las ventanas vuelven.

Pulsa `Ctrl+Alt+G` otra vez (pitido grave) para apagar la cámara, y `Ctrl+Alt+Q` para cerrar el programa.
Los mensajes de la última ejecución quedan en `control-gestos.log`.

**Arrancar con Windows (opcional):** pulsa `Win+R`, escribe `shell:startup` y crea ahí un acceso directo a `iniciar.bat`.

### La vista previa

- Arriba: el gesto que ve ahora mismo con su confianza (punto verde = gesto reconocido,
  amarillo = mano sin gesto claro, gris = sin mano) y la última pose confirmada.
- Abajo: aviso en verde cuando se ejecuta una acción, y los atajos.

---

## Configuración (`config.json`)

```jsonc
{
  "atajos": {
    "activar_desactivar": "<ctrl>+<alt>+g",   // también <shift>, <cmd> (tecla Windows), <f1>...
    "salir": "<ctrl>+<alt>+q"
  },
  "camara": 0,               // 0 = primera webcam, 1 = segunda...
  "vista_previa": true,      // false = sin ventana (solo la luz de la cámara)
  "sonidos": true,           // pitido al activar / desactivar
  "confianza_minima": 0.6,   // 0–1: más alto = menos falsos positivos, pero más exigente

  "tiempos": {                    // en segundos
    "tiempo_estable": 0.1,        // cuánto hay que mantener una pose para que cuente
    "tiempo_max_cambio": 1.0,     // tiempo máximo para pasar de una pose a la otra
    "pausa_tras_accion": 1.0,     // pausa sin disparos tras ejecutar una acción
    "tiempo_sin_mano": 0.3        // si la mano desaparece más que esto, se reinicia la secuencia
  },

  "secuencias": [
    { "desde": "Open_Palm", "hasta": "Closed_Fist", "accion": "minimizar_ventanas" },
    { "desde": "Closed_Fist", "hasta": "Open_Palm", "accion": "restaurar_ventanas" }
  ]
}
```

> `config.json` es JSON normal: no admite los comentarios `//` que aparecen arriba.

Si los gestos se disparan sin querer, sube `tiempo_estable` (p. ej. a `0.2`) o `confianza_minima`.
Si te cuesta que se disparen, bájalos o sube `tiempo_max_cambio`.

### Añadir un gesto nuevo

Añade una línea en `"secuencias"` usando los nombres de gesto del modelo:

`Open_Palm`, `Closed_Fist`, `Pointing_Up`, `Thumb_Up`, `Thumb_Down`, `Victory`, `ILoveYou`

```json
{ "desde": "Thumb_Up", "hasta": "Thumb_Down", "accion": "minimizar_ventanas" }
```

### Añadir una acción nueva

En `acciones.py`, escribe una función sin argumentos que devuelva un texto corto (lo que se muestra
en la vista previa) y regístrala en `ACCIONES`:

```python
def bloquear_pc():
    ctypes.windll.user32.LockWorkStation()
    return "PC bloqueado"

ACCIONES = {
    ...
    "bloquear_pc": bloquear_pc,
}
```

Después úsala en `config.json` con `"accion": "bloquear_pc"`.

---

## Cómo funciona

```
main.py          bucle principal: atajos, activar/desactivar, une todas las piezas
atajos.py        atajos globales de teclado (pynput)
reconocedor.py   cámara (en un hilo aparte) + MediaPipe Gesture Recognizer (API Tasks)
secuencias.py    detecta transiciones entre poses (palma → puño...). Sin cámara: se puede probar
acciones.py      lo que se ejecuta en el PC (minimizar / restaurar ventanas...)
vista_previa.py  ventana con la mano, el gesto y los avisos
tests/           pruebas de secuencias y atajos (no necesitan cámara)
```

- Los gestos son **transiciones**: cada pose debe mantenerse `tiempo_estable` segundos y el cambio
  completarse en `tiempo_max_cambio`. Fotogramas sueltos sin gesto claro entre medias se toleran;
  otra pose distinta rompe la secuencia.
- Minimizar/restaurar usa `MinimizeAll` y `UndoMinimizeALL` de `Shell.Application` (no `Win+D`,
  que alterna y se puede desincronizar).
- Desactivado, el hilo principal queda bloqueado esperando un atajo: sin cámara y sin consumo de CPU.
- Solo puede haber una copia del programa abierta a la vez.

## Problemas frecuentes

| Problema | Solución |
|---|---|
| "No se pudo abrir la cámara" en el log | Otra aplicación la está usando, o prueba `"camara": 1` |
| La imagen es de otra cámara | Cambia `"camara"` en `config.json` |
| "control-gestos ya se está ejecutando" | Ya hay una copia en segundo plano: usa `Ctrl+Alt+Q` para cerrarla |
| El atajo no hace nada | Puede que otra aplicación use la misma combinación: cámbiala en `config.json` |
| Ver qué está pasando | Arranca con `iniciar_consola.bat` o mira `control-gestos.log` |

## Tecnología

Python · [MediaPipe Gesture Recognizer](https://ai.google.dev/edge/mediapipe/solutions/vision/gesture_recognizer) · OpenCV · pynput · pywin32 · Pillow
