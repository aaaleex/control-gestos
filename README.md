# control-gestos ✋

Programa para Windows que reconoce gestos de la mano con la webcam y ejecuta acciones en el PC:
minimizar ventanas, cambiar de canción, subir el volumen, abrir una web… Tiene una ventana para
configurarlo todo, vive en la bandeja del sistema y solo usa la cámara cuando tú lo activas.
Puedes crear tus propios gestos grabándolos con la cámara.

**Privacidad:** todo se procesa en local y en memoria. Nunca se guarda ni se envía ninguna imagen
de la cámara; de los gestos personalizados solo se guardan coordenadas de los puntos de la mano.
Con el reconocimiento desactivado, la cámara está liberada (luz apagada) y el consumo de CPU es
prácticamente nulo.

## Entrar y salir

**Para abrirlo:** doble clic en el acceso directo **control-gestos** del escritorio o del menú
Inicio (se crean solos la primera vez; también vale `iniciar.bat`). Si ya estaba abierto, solo
muestra su ventana. Si estaba abierta una versión anterior (has actualizado el código) o se había
quedado colgado, se cierra solo y se abre el nuevo.

**Para cerrarlo del todo**, cualquiera de estas:

- El botón **⏻ Salir del programa** (abajo a la izquierda en la ventana).
- Clic derecho en el icono de la bandeja (junto al reloj) → **Salir**.
- El atajo `Ctrl+Alt+Q`.
- **Cerrar control-gestos** en el menú Inicio, o `cerrar.bat`: lo cierra aunque no responda o
  no veas la ventana.

**La ✕ de la ventana** te pregunta si quieres salir o dejarlo funcionando en la bandeja (puedes
marcar que no vuelva a preguntar; se cambia en Ajustes → Entrar y salir).

| Mientras está abierto | Qué hace |
|---|---|
| `Ctrl+Alt+G` o el botón **Activar** | Activa / desactiva el reconocimiento (la cámara) |
| Clic en el icono de la bandeja | Muestra la ventana |

Los atajos se pueden cambiar en **Ajustes**.

---

## Instalación paso a paso

Necesitas Windows 10 u 11, una webcam y [Python 3.12](https://www.python.org/downloads/)
(MediaPipe también admite 3.9–3.14, pero el proyecto está probado con 3.12). Abre **PowerShell**:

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

**Pasar a otro PC:** repite estos pasos allí. Para llevarte tus gestos, usa **Gestos → Exportar…**
y luego **Importar…** en el otro PC (o copia la carpeta `datos\` entera, con el programa cerrado).

---

## Uso

- **Acceso directo «control-gestos»** (escritorio / menú Inicio) o **`iniciar.bat`**: abre el
  programa sin consola. Si algo falla al arrancar, aparece una ventana con el error.
- **`iniciar_consola.bat`**: lo mismo pero con consola, para ver mensajes y errores.
- **`cerrar.bat`** o **Cerrar control-gestos** (menú Inicio): lo cierra del todo.

### Inicio

Pulsa **Activar**: se enciende la cámara y verás la imagen con el esqueleto de la mano, el gesto
detectado, si es la mano izquierda o derecha, la confianza, los dedos levantados y el **historial**
de acciones. El icono de la bandeja se pone de color cuando está activo y gris cuando no.

### Gestos

Viene con palma ↔ puño activado; el resto de gestos están **desactivados** hasta que los actives
(así no se disparan cosas sin querer):

| Tipo | Gestos incluidos |
|---|---|
| **Secuencia** (dos poses seguidas) | Palma → puño (minimizar ventanas) · Puño → palma (restaurar) |
| **Pose mantenida** | Pulgar arriba/abajo, victoria, índice arriba, *I love you*, pellizco, OK, 1–5 dedos |
| **Movimiento** | Deslizar a la izquierda, derecha, arriba o abajo |

Cada gesto tiene un interruptor y se ajusta al momento:

- **Mano:** cualquiera, solo la izquierda o solo la derecha.
- **Acción** (y su valor si lo necesita, p. ej. la dirección web).
- **Sensibilidad:** más alta = acepta gestos menos claros (y más falsos positivos).
- **Tiempo mantenido:** cuánto hay que mantener la pose (en una secuencia, cada una de las dos).
- **Pausa después:** tiempo sin disparar nada tras este gesto.
- **Repetir** (poses): repite la acción mientras mantienes la pose; útil para el volumen.
- **Probar la acción ahora**, **Duplicar**, y en los tuyos (★) **renombrar**, **Regrabar** y **Borrar**.
- **Importar… / Exportar…** tus gestos a un archivo `.json`.

**Acción del gesto:** pulsa **Cambiar…** y se abre un selector con buscador (escribe «volumen»,
«pestaña», «abrir»…), todas las acciones agrupadas con su descripción y, arriba del todo, tus
acciones propias (★). Si la acción necesita algo (las teclas, el juego, la web…), se pide debajo.

**Acciones** (más de 50):

| Grupo | Acciones |
|---|---|
| **Personalizadas** | **Pulsar la combinación de teclas que quieras** (pulsas «Pulsar teclas…» y la grabas, o la escribes: `<ctrl>+<shift>+t`), **escribir un texto**, **abrir un programa o juego** (elígelo de la lista de juegos de Steam/Epic y programas del menú Inicio, o con «Examinar…»), abrir una web, abrir una carpeta, ejecutar un comando |
| Ventanas | Minimizar/restaurar todas, minimizar o maximizar la actual, cambiar de ventana, vista de tareas, ajustar a izquierda/derecha, escritorio virtual siguiente/anterior, pantalla completa, cerrar la ventana |
| Sonido y música | Subir/bajar volumen, silenciar, reproducir/pausar, siguiente/anterior, detener |
| Navegador y documentos | Pestaña siguiente/anterior/nueva/reabrir/cerrar, atrás, adelante, recargar, zoom, página arriba/abajo, copiar, pegar, deshacer, rehacer, guardar |
| Ratón | Clic, doble clic, clic derecho, scroll arriba/abajo |
| Pantalla | Captura (en *Imágenes\control-gestos*), recortar parte de la pantalla, apagar la pantalla |
| Windows | Explorador, Configuración, buscar, emojis, Administrador de tareas, bloquear, suspender |
| control-gestos | Desactivar el reconocimiento |

Reglas para que los gestos no choquen:

- Se dispara un gesto cada vez, con prioridad secuencia > movimiento > pose.
- Si una pose forma parte de una secuencia activa (p. ej. la palma), como pose suelta hay que
  mantenerla al menos 1 s, para dar tiempo a la secuencia.
- Después de un gesto, la pose que estabas haciendo no vuelve a contar hasta que la sueltes.
- **Acciones delicadas** (⚠: cerrar ventana, bloquear, suspender, ejecutar un comando): hay que
  mantener el gesto 1 s más (configurable), y no se pueden asignar a un movimiento.
- **Al importar**, todo llega desactivado, y lo que abre programas, carpetas o webs, pulsa teclas,
  escribe texto o ejecuta comandos llega marcado con ⚠ hasta que lo revises (filtro *Por revisar*).

### Crear gesto

Un asistente de cuatro pasos:

1. **Datos:** nombre, tipo y mano. Tipos: *pose* (una forma de la mano), *movimiento* (una
   trayectoria, p. ej. un círculo) o *secuencia* de dos poses (predefinidas o tuyas).
2. **Grabar:** pulsa **Grabar las 5 seguidas** y ve haciendo el gesto tras cada cuenta atrás (o
   graba una a una). En las poses, mueve un poco la mano entre muestras (más cerca, más lejos, algo
   girada); en los movimientos, empieza y termina con la mano quieta un instante. Arriba ves si se
   detecta la mano. Cada muestra sale como una **miniatura** (el esqueleto o la trayectoria): clic
   en una para borrarla. Si una muestra es muy distinta de las demás, se marca en rojo.
3. **Probar:** haz el gesto y mira el parecido en directo. La **sensibilidad recomendada** se pone
   sola según lo parecidas que son tus muestras y lo cerca que está de otros gestos. Si se parece
   demasiado a otro gesto (tuyo o predefinido), te avisa.
4. **Acción:** elige qué hace y guárdalo. Viene desactivado salvo que marques *Activar el gesto
   al guardarlo*.

Mientras estás en esta página **no se ejecuta ninguna acción**.

### Acciones (tus acciones de varios pasos)

Crea acciones que hacen varias cosas seguidas, p. ej. *Modo música* = abrir Spotify → esperar 4 s
→ reproducir. **Nueva acción** (o una de las *ideas para empezar*), ponle nombre, añade pasos
(**＋ Paso** abre el selector de acciones; **＋ Esperar** añade una pausa), ordénalos con ↑ ↓ y
pruébala con **▶ Probar ahora**. Luego asígnala a un gesto: en *Gestos → Acción → Cambiar…* sale
arriba con ★. Si algún paso es delicado, la acción entera lo es. Al exportar un gesto, sus
acciones propias van con él.

### Modo pantalla (experimental)

Controla el ordenador con la mano: tu imagen ocupa toda la pantalla, semitransparente y siempre
visible, pero los clics la atraviesan (no estorba). Se activa a mano en la página **Modo pantalla**
o con `Ctrl+Alt+M`, que también sirve para salir en cualquier momento.

| Gesto | Qué hace |
|---|---|
| Mover la mano | Mueve el puntero. Sigue al **nudillo del índice**, que no se mueve al pellizcar |
| 👌 Pulgar + índice | Clic. El aro del puntero se va cerrando al juntar los dedos y se congela justo antes, para que el clic no se desvíe. Mantén pellizcado y mueve para **arrastrar** (p. ej. una ventana por su barra). Dos pellizcos rápidos = doble clic |
| Pulgar + corazón | Clic derecho |
| ✌ Índice y corazón estirados | Scroll tipo joystick: sube o baja la mano desde donde empezaste (más lejos = más rápido) |
| ✊ Puño | Pausa: el puntero se queda quieto; abre la mano para seguir |

Detalles tomados de otros proyectos de "ratón con la mano" que funcionan bien: filtro 1€ (muy
suave con la mano quieta y sin retraso al moverla rápido), pellizco con histéresis y tiempos
mínimos (no hay clics por un fotograma suelto), zona muerta al pulsar (un clic no se convierte en
un pequeño arrastre), puntero quieto un instante tras soltar (doble clic) y medio segundo de
margen si se pierde la mano (no se suelta un arrastre). La zona de la cámara que se usa está algo
desplazada hacia arriba para que la muñeca no se salga al apuntar abajo, y es la misma que ves en
pantalla. Mientras está activo, los gestos normales no ejecutan acciones.

### Apariencia

Tema **Liquid Glass** (el principal, claro e inspirado en iOS: en Windows 11 la ventana es de
cristal esmerilado y deja ver, desenfocado, lo que hay detrás; en Windows 10 usa un degradado),
Liquid Glass oscuro, oscuro o claro, color principal (los de iOS), mostrar la cámara y el
esqueleto de la mano, una **vista
flotante** de la cámara (tamaño y esquina) y un **aviso flotante** al ejecutar una acción
(activable, con esquina y duración). Las ventanas flotantes no te quitan el foco.

### Ajustes

Atajos globales (clic y pulsa la combinación), cámara (con **Buscar cámaras**), fotogramas por
segundo, ajustes de detección, **iniciar con Windows** (crea un acceso directo en la carpeta
*Inicio*), **iniciar minimizado** y **restablecer** los valores por defecto (tus gestos se conservan).

---

## Dónde se guarda todo

| Archivo | Contenido |
|---|---|
| `datos\config.json` | Ajustes, apariencia y gestos (se crea al arrancar; no se sube a git) |
| `datos\gestos_personalizados.json` | Muestras de tus gestos: solo coordenadas de la mano |
| `datos\config_v1_copia_seguridad.json` | Copia intacta del `config.json` de la versión 1, si existía |
| `datos\control-gestos.log` | Mensajes de la última ejecución |

**Desde la versión 1:** al arrancar por primera vez, el `config.json` antiguo se convierte al
formato nuevo conservando atajos, cámara, tiempos y secuencias.

---

## Cómo funciona

```
main.py                 arranca la app y une las piezas: ventana, bandeja, atajos, hilo de cámara
config.py               valores por defecto, gestos predefinidos, cargar/guardar, migración v1
acciones.py             catálogo de acciones (cuáles son delicadas o se revisan al importar)
atajos.py               atajos globales de teclado (pynput)
intercambio.py          exportar/importar gestos, validando todo lo que viene de fuera
inicio_windows.py       accesos directos: escritorio, menú Inicio e iniciar con Windows
instancia.py            una sola copia abierta: mostrarla, sustituir versiones antiguas, cerrar
programas.py            juegos de Steam/Epic y programas del menú Inicio (para «Abrir un programa o juego»)
cerrar.py               cierra el programa pase lo que pase (lo usa cerrar.bat)
motor/
  camara_hilo.py        hilo aparte con cámara y reconocimiento (la interfaz no se bloquea)
  reconocedor.py        cámara + MediaPipe Gesture Recognizer (API Tasks)
  caracteristicas.py    poses calculadas con los puntos: dedos levantados, pellizco, OK
  movimiento.py         deslizar a izquierda, derecha, arriba o abajo
  personalizados.py     gestos grabados: normalizar, comparar poses y trayectorias (DTW), parecidos,
                        consistencia de las muestras y sensibilidad recomendada
  suavizado.py          suaviza las poses entre fotogramas (un fotograma malo no rompe el gesto)
  detector.py           decide qué gesto se ha hecho (pose, secuencia, movimiento) y sus prioridades
  modo_pantalla.py      modo pantalla: puntero con la mano, pellizcos (clic, arrastrar, scroll)
interfaz/
  ventana.py            ventana principal con menú lateral
  pagina_inicio.py, pagina_gestos.py, asistente_gesto.py, pagina_acciones.py,
  pagina_apariencia.py, pagina_ajustes.py
  modo_pantalla.py      la imagen a pantalla completa (deja pasar el ratón) y su página
  editor_accion.py      editor y selector de acciones (con buscador), captura de teclas, lista de juegos
  cristal.py            efecto cristal de Windows 11 para el tema Liquid Glass
  estilos_cristal.py    tema Liquid Glass (claro y oscuro)
  panel_cristal.py      paneles de cristal pintados a mano: reflejo, borde de luz y sombra
  flotantes.py          aviso flotante y vista flotante de la cámara
  bandeja.py            icono de la bandeja del sistema
  controles.py          interruptor, deslizador y captura de atajos
  vista_camara.py       recuadro con la imagen de la cámara
  estilos.py            tema oscuro/claro y color principal
tests/                  pruebas sin cámara (manos sintéticas): detector, características,
                        gestos personalizados, acciones, atajos, configuración, importar/exportar
```

- La cámara y el reconocimiento van en su propio hilo; las acciones se ejecutan en el de la
  interfaz. Desactivado, el hilo de cámara duerme esperando un aviso: sin cámara y sin consumo.
- Las poses calculadas usan los puntos 3D "mundo" de MediaPipe (en metros, centrados en la mano).
  Como en el reconocedor de Google, el estado de cada dedo sale de **sumar los ángulos de sus tres
  articulaciones**: estirado, cerrado o *a medias* (que no cuenta ni como una cosa ni como otra, y
  evita confusiones). No depende de dónde esté la mano, de lo lejos que esté ni de si está girada.
- Con esos estados, la **geometría confirma o corrige al modelo**: palma, puño, pulgar arriba/abajo
  (según hacia dónde apunte), victoria, índice arriba e *I love you* se reconocen aunque el modelo
  dude. El pellizco exige que el índice no esté cerrado (un puño ya no se toma por pellizco).
- Las puntuaciones de cada pose se **suavizan** entre fotogramas y tienen **histéresis** (una pose
  que ya se mantiene aguanta un poco por debajo del umbral): menos parpadeos y gestos perdidos.
- Los gestos personalizados se comparan con tus muestras: los puntos normalizados (muñeca en el
  origen, divididos por el tamaño de la mano, y la izquierda reflejada) en las poses, y la forma de
  la trayectoria con DTW en los movimientos. Un movimiento cuenta al terminarlo (al pararse la mano).
- Los deslizamientos miden cuánto se mueve el centro de la palma en medio segundo, en "tamaños de
  mano", y tienen que ser claramente horizontales o verticales.
- Minimizar/restaurar usa `MinimizeAll` y `UndoMinimizeALL` de `Shell.Application` (no `Win+D`, que
  alterna y se puede desincronizar). Restaurar solo actúa si antes minimizó el programa.
- Solo puede haber una copia del programa abierta a la vez.

### Añadir una acción nueva

En `acciones.py`, dentro de `ACCIONES`:

- Si es una combinación de teclas fija, basta una línea:
  `"mi_accion": _teclas("Nombre visible", "<ctrl>+<alt>+k", "Grupo"),`
- Si no, escribe una función que reciba el diccionario de la acción y devuelva un texto corto, y
  añádela con `_accion(...)` (con `delicada=True` si es peligrosa, `parametro=_param("texto", "…")`
  si necesita un valor y `revisar_al_importar=True` si abre o ejecuta cosas).

Aparecerá sola en los desplegables. (Sin programar, la acción *Pulsar una combinación de teclas*
ya permite cualquier atajo.)

---

## Problemas frecuentes

| Problema | Solución |
|---|---|
| Aviso "No se pudo abrir la cámara" | Otra aplicación la está usando, o elige otra en Ajustes → Cámara |
| Aviso "La cámara envía imagen negra" | Está tapada o desactivada (muchos portátiles tienen una tecla o tapa de cámara) |
| Un gesto no se reconoce bien | Sube su **sensibilidad** en Gestos, o mira en Inicio qué detecta y con qué confianza |
| Un gesto se dispara sin querer | Baja su sensibilidad o sube su tiempo mantenido |
| El atajo no hace nada | Puede que otra aplicación use la misma combinación: cámbiala en Ajustes |
| No veo la ventana | Está en la bandeja del sistema (junto al reloj; puede estar en la flecha ^), o vuelve a abrir el acceso directo |
| No responde o algo raro | Ciérralo con **Cerrar control-gestos** (menú Inicio) o `cerrar.bat` y vuelve a abrirlo |
| Ver qué está pasando | Arranca con `iniciar_consola.bat` o mira `datos\control-gestos.log` |

## Tecnología

Python · [MediaPipe Gesture Recognizer](https://ai.google.dev/edge/mediapipe/solutions/vision/gesture_recognizer) · OpenCV · PySide6 · pynput · pywin32 · Pillow

## Licencia

Código bajo licencia **MIT** (ver [`LICENSE`](LICENSE)). Las dependencias y recursos de terceros tienen sus propias licencias: consulta [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).

## Privacidad

La aplicación funciona en local: no envía imágenes ni datos a ningún servidor y no incluye telemetría. Solo se conecta a internet, una vez, para descargar el modelo de gestos al instalarla.
