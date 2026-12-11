# control-gestos ✋

Programa para Windows que reconoce gestos de la mano con la webcam y ejecuta acciones en el PC:
minimizar ventanas, cambiar de canción, subir el volumen, abrir una web… Tiene una ventana para
configurarlo todo, vive en la bandeja del sistema y solo usa la cámara cuando tú lo activas.
Puedes crear tus propios gestos grabándolos con la cámara.

**Privacidad:** todo se procesa en local y en memoria. Nunca se guarda ni se envía ninguna imagen
de la cámara; de los gestos personalizados solo se guardan coordenadas de los puntos de la mano.
Con el reconocimiento desactivado, la cámara está liberada (luz apagada) y el consumo de CPU es
prácticamente nulo.

![Inicio en modo claro](docs/capturas/inicio_claro.png)

Aspecto de aplicación de escritorio, con tres **estilos** a elegir en *Apariencia → Estilo*:
**Grafito** (por defecto: sobrio, superficies sólidas con borde fino y un solo color de acento),
**Cristal** (Liquid Glass translúcido sobre el acrílico o Mica de Windows 11) y **Claro editorial**
(claro y minimalista). Modo claro, oscuro o automático, color de acento personalizable,
animaciones discretas (respeta *reducir animaciones* de Windows), **transparencia reducida**,
contraste AA y navegación completa con teclado. La ventana se abre **maximizada** en la pantalla
donde la usaste por última vez. En castellano, catalán e inglés.

| | |
|---|---|
| ![Gestos](docs/capturas/gestos.png) | ![Crear gesto](docs/capturas/crear_gesto.png) |
| ![Práctica](docs/capturas/practica.png) | ![Estadísticas](docs/capturas/estadisticas.png) |
| ![Inicio en oscuro](docs/capturas/inicio_oscuro.png) | ![Paleta de comandos](docs/capturas/paleta_comandos.png) |

## Entrar y salir

**Para abrirlo:** doble clic en el acceso directo **control-gestos** del escritorio o del menú
Inicio (los crea el instalador; desde el código se crean solos la primera vez y también vale
`lanzadores\iniciar.bat`). Si ya estaba abierto, solo
muestra su ventana. Si estaba abierta una versión anterior (has actualizado el código) o se había
quedado colgado, se cierra solo y se abre el nuevo.

**Para cerrarlo del todo**, cualquiera de estas:

- **Salir** al pie de la barra lateral de la ventana.
- Clic derecho en el icono de la bandeja (junto al reloj) → **Salir**.
- El atajo `Ctrl+Alt+Q`.
- **Cerrar control-gestos** en el menú Inicio, o `lanzadores\cerrar.bat`: lo cierra aunque no responda o
  no veas la ventana.

**La ✕ de la ventana** te pregunta si quieres salir o dejarlo funcionando en la bandeja (puedes
marcar que no vuelva a preguntar; se cambia en Ajustes → Entrar y salir).

| Mientras está abierto | Qué hace |
|---|---|
| `Ctrl+Alt+G` o el interruptor de Inicio | Activa / desactiva el reconocimiento (la cámara) |
| `Ctrl+Alt+Z` | Deshace la última acción reversible |
| `Ctrl+Alt+H` | Chuleta con tus gestos activos |
| `Ctrl+Alt+M` | Entra / sale del modo pantalla |
| `Ctrl+Alt+O` | En el modo pantalla, muestra u oculta la mano proyectada |
| `Ctrl+K` (con la ventana delante) | Paleta de comandos: busca lo que sea |
| Clic en el icono de la bandeja | Muestra la ventana (clic derecho: menú) |

Los atajos se pueden cambiar en **Ajustes**.

---

## Instalación paso a paso

### Con el instalador (recomendado)

1. Descarga `control-gestos-setup-<versión>.exe` desde la web
   ([control-gestos.vercel.app](https://control-gestos.vercel.app/#instalar)) o desde
   [GitHub Releases](https://github.com/aaaleex/control-gestos/releases).
2. Ábrelo. Se instala **solo para tu usuario**, sin pedir permisos de administrador, en
   `%LOCALAPPDATA%\Programs\control-gestos`. Puedes elegir si quieres acceso directo en el
   escritorio y si quieres que se abra al iniciar Windows (arranca desactivado, sin cámara).
3. **Si Windows avisa** («Windows protegió tu PC»): es **SmartScreen**. Avisa de los programas
   que aún se han descargado poco o no llevan firma digital, no porque haya encontrado nada malo.
   control-gestos **todavía no está firmado** y cada versión nueva empieza sin «reputación», así
   que el aviso puede salir. Pulsa **Más información → Ejecutar de todas formas**. Antes, si
   quieres, comprueba que es el original:

   ```powershell
   # La huella tiene que coincidir con la de la web y con SHA256SUMS.txt de la release
   Get-FileHash "$env:USERPROFILE\Downloads\control-gestos-setup-<versión>.exe" -Algorithm SHA256
   # (con la herramienta gh de GitHub) se construyó aquí, desde el código público de esa versión
   gh attestation verify control-gestos-setup-<versión>.exe --repo aaaleex/control-gestos
   ```

   Cuando las versiones vayan firmadas, en Propiedades → Firmas digitales del instalador verás el
   editor. Cómo se firma y quién puede hacerlo: [CODE_SIGNING_POLICY.md](CODE_SIGNING_POLICY.md).

- **Actualizar:** descarga la versión nueva e instálala encima. Si el programa está abierto, el
  instalador lo cierra; tus gestos y ajustes se conservan.
- **Versión portable:** `control-gestos-<versión>-portable.zip`. Descomprímelo donde quieras y
  abre `control-gestos.exe`. Tus datos también van a `%APPDATA%\control-gestos`.
- **Desinstalar:** *Configuración → Aplicaciones → control-gestos → Desinstalar*. Te pregunta
  si quieres borrar también tus datos (por defecto, no).
- El instalador ya incluye los modelos de MediaPipe: no hace falta descargar nada más.

### Desde el código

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
Invoke-WebRequest https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/float16/1/gesture_recognizer.task -OutFile models\gesture_recognizer.task
(Get-FileHash models\gesture_recognizer.task).Hash   # debe salir 97952348CF6A6A4915C2EA1496B4B37EBABC50CBBF80571435643C455F2B0482
```

(O, más corto: `.venv\Scripts\python.exe packaging\construir.py --solo-modelos`, que lo descarga y comprueba
la huella por ti.)

**6. (Opcional) Comprueba que todo está bien**

```powershell
.venv\Scripts\python.exe -m pytest
```

**Pasar a otro PC:** repite estos pasos allí. Para llevarte tus gestos, usa **Gestos → Exportar…**
y luego **Importar…** en el otro PC (o copia la carpeta `datos\` entera, con el programa cerrado).

---

## Uso

- **Acceso directo «control-gestos»** (escritorio / menú Inicio) o **`lanzadores\iniciar.bat`**: abre el
  programa sin consola. Si algo falla al arrancar, aparece una ventana con el error.
- **`lanzadores\iniciar_consola.bat`**: lo mismo pero con consola, para ver mensajes y errores.
- **`lanzadores\cerrar.bat`** o **Cerrar control-gestos** (menú Inicio): lo cierra del todo.

### Primera vez: el tutorial

La primera vez se abre un tutorial corto que te deja usándolo de verdad. Son 8 pasos y la
mayoría avanza solo cuando lo has conseguido:

1. **Hola**: una mano animada enseña de qué va. Todo pasa en tu PC; nunca se guarda ni se envía
   ninguna imagen.
2. **Cámara**: si no funciona, te dice por qué (Windows la bloquea, Teams o Zoom la están usando,
   no hay ninguna…) y trae botones para arreglarlo. Si tienes varias, eliges cuál. Sin cámara
   puedes terminar igual y volver luego.
3. **Luz y distancia**: dos medidores y el contorno de una mano sobre la imagen.
4. **Para qué lo vas a usar**: *Música*, *Presentaciones*, *Ventanas* o *Dejarlo como está*.
5. **Gestos**: aprendes dos o tres gestos de ese perfil, uno quieto (mantén la pose hasta que el
   anillo se llene) y uno de movimiento (deslizar), con pistas si no sale.
6. **Pruébalo**: haz los gestos y mira lo que pasaría en tu PC (volumen, canciones, diapositivas o
   ventanas) sin que pase nada de verdad. «Activarlo de verdad» aplica el perfil.
7. **Dónde vive**: el icono junto al reloj (y cómo sacarlo de los iconos ocultos), los atajos
   `Ctrl+Alt+G` y `Ctrl+Alt+Q`, y que cerrar la ventana no la cierra.
8. **Listo**: lo conseguido y qué hacer después. «Empezar a usarlo» deja el reconocimiento
   encendido.

| ![Lección de gestos del tutorial](docs/capturas/tutorial_leccion.png) | ![Pruébalo, sin riesgo](docs/capturas/tutorial_pruebalo.png) |
|---|---|

Mientras está abierto no se ejecuta ninguna acción. Se puede saltar en cualquier momento (`Esc`)
y, si lo dejas a medias, la próxima vez puedes **seguir donde lo dejaste**. Se recorre entero con
el teclado (Intro sigue, `Alt+←` vuelve). Puedes volver a verlo desde Ajustes → Ayuda, Acerca de
o `Ctrl+K` («Ver el tutorial»), o repetir solo la lección con **Practicar gestos**. Al terminar,
Inicio muestra una lista de **Primeros pasos** que se marca sola.

### Inicio

El interruptor de la tarjeta **Reconocimiento** (o `Ctrl+Alt+G`) enciende la cámara; con ella
apagada, en su sitio verás un aviso con el botón **Encender cámara**. La imagen llena el recuadro,
con esquinas redondas y el **esqueleto de la mano en cristal**. El gesto aparece en una **cápsula**
flotante con su acción, y un **anillo** alrededor del icono se va llenando mientras mantienes una
pose hasta que se dispara. A la derecha: el reconocimiento, lo que se ve ahora (mano, confianza,
dedos, fps) y el **historial reciente** (la misma acción seguida se agrupa con un contador, ×2,
×3…), con el botón **Deshacer**. Debajo, tus gestos activos con lo que hace cada uno.

La barra de arriba dice siempre el estado real: **En vivo · 30 fps**, **Pausado** (la cámara está
encendida pero no se ejecutan acciones: creando un gesto, practicando, modo pantalla) o **Cámara
apagada**. El icono de la bandeja va a juego: el logo con un punto verde cuando detecta, gris en
pausa y sin punto cuando está apagado (el estado también sale al pasar el ratón).

![Inicio con la cámara apagada](docs/capturas/inicio_apagado.png)

### Gestos

Viene con palma ↔ puño activado; el resto de gestos están **desactivados** hasta que los actives
(así no se disparan cosas sin querer):

| Tipo | Gestos incluidos |
|---|---|
| **Secuencia** (dos poses seguidas) | Palma → puño (minimizar ventanas) · Puño → palma (restaurar) |
| **Pose mantenida** | Pulgar arriba/abajo, victoria, índice arriba, *I love you*, pellizco, OK, 1–5 dedos |
| **Movimiento** | Deslizar a la izquierda, derecha, arriba o abajo |

Cada gesto es una **tarjeta** con su icono, su nombre, su acción y un interruptor. Arriba hay
un **buscador** y **filtros** (activos, poses, movimientos, secuencias, tuyos, por revisar), y con
el asa ⠿ se **arrastran** para cambiar el orden (dentro de un mismo tipo, si dos gestos pudieran
dispararse a la vez, gana el que va antes). Al pinchar una tarjeta, a la derecha se ajusta todo:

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

Un asistente de cuatro pasos, con la barra de progreso arriba, la cámara en directo, una cuenta
atrás grande y un **medidor de parecido** en tiempo real (la marca del anillo es a partir de dónde
cuenta):

1. **Datos:** nombre, tipo y mano (*cualquiera*, *izquierda*, *derecha* o *las dos a la vez*;
   esta última, solo en poses y movimientos). Tipos: *pose* (una forma de la mano), *movimiento* (la mano
   con una forma concreta haciendo un recorrido, p. ej. un círculo con el índice) o *secuencia*
   de dos poses (predefinidas o tuyas).
2. **Grabar:** al menos **5 muestras**. Pulsa **Grabar las 5 seguidas** y ve haciendo el gesto
   tras cada cuenta atrás (o graba una a una). Ves en directo los puntos de la mano que se graban
   (y, en los movimientos, el recorrido como una línea). En las poses, mueve un poco la mano entre
   muestras (más cerca, más lejos, algo girada). En los movimientos **cuenta la forma de la mano y
   el recorrido**: pon la mano como la usarás y muévela; la grabación **empieza sola** al mover la
   mano y **termina sola** al pararla (lo de antes y después se recorta). Cada muestra sale como
   una **miniatura** (el esqueleto o el recorrido): clic en una para borrarla. Si una muestra se
   parece poco a las demás (otra forma de mano, otro recorrido), se marca en rojo y aparece
   **Descartar y regrabar**. Con todas grabadas, un **resumen de calidad**: cuántas son buenas y
   cuánto se parecen entre sí (forma y recorrido).
3. **Probar:** haz el gesto y mira el parecido en directo. En los movimientos se ven por separado
   la puntuación de **forma** y la de **recorrido**, cada una con su umbral (✔/✖), y qué dedos
   están al revés que en la grabación: así sabes por qué no se activa o se activa de más. Los
   **umbrales se calculan solos** con la variación entre tus muestras y se comprueban con tus
   otros movimientos (si se confunde con alguno, te avisa y lo separa). La **sensibilidad** sigue
   siendo editable: al 50 % deja los umbrales calculados; más alta los baja, más baja los sube.
   Si se parece demasiado a otro gesto (tuyo o predefinido), te avisa.
4. **Acción:** elige qué hace y guárdalo. Viene desactivado salvo que marques *Activar el gesto
   al guardarlo*.

Mientras estás en esta página **no se ejecuta ninguna acción**.

**Movimientos grabados con el método antiguo.** Antes, un movimiento personalizado solo seguía el
recorrido de la mano (como si fuera un punto), así que se activaba con cualquier postura: grabado
con el índice, también saltaba con el puño. Esos gestos **no se borran**: salen con *⚠ Método
antiguo · regrábalo*, quedan desactivados (no se pueden activar) y en su detalle está el botón
**Regrabar**. Al regrabarlos se guarda ya la forma de la mano.

#### Cómo se reconoce un gesto personalizado

- **Forma de la mano:** los 21 puntos 3D de MediaPipe con la muñeca en el origen y divididos por
  el tamaño de la mano (no importa dónde esté la mano ni lo cerca que esté de la cámara). Se
  perdona un giro pequeño (hasta 30°); uno mayor (p. ej. el índice hacia abajo en vez de hacia
  arriba) ya es otra forma.
- **Recorrido:** el centro de la palma, sin los ratos quieta, repartido en 32 puntos y escalado
  (no importa el tamaño del recorrido ni la velocidad).
- **Movimientos:** se guarda la forma en 12 instantes del movimiento y el recorrido, por separado.
  Las dos cosas se comparan con DTW (tolera que una parte se haga más deprisa) y **cada una tiene
  que superar su umbral**. La forma se compara en cada instante: si al grabar abrías la mano a
  mitad de camino, también tienes que abrirla al hacerlo.
- **Comprobación estricta de los dedos:** si en un momento clave de la grabación un dedo estaba
  claramente estirado (o doblado) y al hacer el gesto está claramente al revés, el gesto se
  descarta aunque el resto se parezca. También en las poses.
- **Espejo:** la imagen se voltea siempre antes de analizarla, al grabar y al reconocer. La forma
  de la mano izquierda se refleja para compararla con la derecha (un gesto de mano *cualquiera*
  vale con las dos); el recorrido se mira en pantalla: *a la derecha* es a la derecha con
  cualquier mano.

#### Dos manos

- Se detectan **hasta dos manos**. Cada una se identifica por la **lateralidad** que da MediaPipe
  (no por el orden en que aparece); como la imagen se voltea antes de analizarla, esa etiqueta ya
  es la mano real. En la cámara la mano derecha se pinta con el color principal y la izquierda en
  **naranja** (o turquesa si tu color principal ya es naranja).
- **Mano izquierda / derecha / cualquiera:** el gesto se reconoce igual haya una mano en pantalla
  o dos. Cada mano tiene su propio seguimiento, así que la otra mano puede estar a la vista sin
  estorbar.
- **Una segunda mano nunca repite el gesto:** cuando una mano dispara un gesto, la pausa vale
  para las dos, y mientras esa mano lo siga manteniendo la otra no puede volver a dispararlo.
- **Las dos a la vez:** las poses predefinidas cuentan si las dos manos las hacen. Al grabar uno
  tuyo con las dos manos se guarda la **forma de cada mano** (izquierda y derecha por separado:
  cambiarlas de mano no vale) y, en los movimientos, el recorrido de las dos y su **relación**:
  distancia entre muñecas, inclinación de la línea que las une y ángulo entre las manos (así se
  distingue *juntar* de *separar*, o mover las dos en paralelo). Siguen las mismas reglas: forma
  y movimiento tienen que superar su umbral, con la comprobación estricta de los dedos en cada
  mano. En la prueba se ven por separado *Forma*, *Recorrido* y *Relación entre las manos*.
- Si en un mismo instante dispararían a la vez un gesto de dos manos y uno de una, gana el de dos.
- Las secuencias y los deslizamientos son de una mano. Un gesto grabado con una mano no se puede
  pasar a «las dos» (ni al revés): hay que crear otro grabándolo.
- Si tu PC va justo, en **Ajustes → Detección** puedes desactivar **Detectar dos manos**:
  MediaPipe buscará solo una (los gestos de dos manos dejarán de funcionar).

### Acciones (tus acciones de varios pasos)

Crea acciones que hacen varias cosas seguidas, p. ej. *Modo música* = abrir Spotify → esperar 4 s
→ reproducir. **Nueva acción** (o una de las *ideas para empezar*), ponle nombre, añade pasos
(**＋ Paso** abre el selector de acciones; **＋ Esperar** añade una pausa), ordénalos con ↑ ↓ y
pruébala con **▶ Probar ahora**. Luego asígnala a un gesto: en *Gestos → Acción → Cambiar…* sale
arriba con ★. Si algún paso es delicado, la acción entera lo es. Al exportar un gesto, sus
acciones propias van con él.

### Modo pantalla (experimental)

![Página del modo pantalla](docs/capturas/modo_pantalla.png)

Controla el ordenador con la mano. Sobre el escritorio se ve **solo tu mano** (ni tu cuerpo ni el
fondo), en el sitio de la pantalla que corresponde a donde está delante de la cámara. Los clics la
atraviesan (no estorba), no roba el foco ni sale en la barra de tareas. Se activa a mano en la
página **Modo pantalla** o con `Ctrl+Alt+M`, que también sirve para salir en cualquier momento;
`Ctrl+Alt+O` oculta o muestra la mano (oculta, no se pinta nada: no gasta).

El aspecto se elige en **Apariencia → Mano en el modo pantalla**, con una vista previa:

| Estilo | Qué se ve |
|---|---|
| **Cristal** (por defecto) | Una sola pieza de cristal: modelo anatómico con huesos de largo constante, dedos que se estrechan hacia la punta, palma redondeada y unión suave entre dedos y palma. Translúcida, con borde fino de luz, reflejo que sigue los dedos y sombra suave. Ningún píxel de la cámara |
| **Contorno luminoso** | Solo el contorno de la mano, con un brillo suave |
| **Silueta sólida** | La forma de la mano, opaca y limpia (la más legible sobre cualquier fondo) |
| **Real** | Tu mano recortada: segmentación de persona de MediaPipe combinada con el contorno de los puntos de la mano (~13 ms más por fotograma de la cámara) |
| **Esqueleto** | El esqueleto, con el estilo elegido en *Esqueleto de la mano* |
| **Puntero** | Solo el anillo del pellizco |

El estilo **Real** necesita el modelo oficial `selfie_segmenter.tflite` (244 KB). Se descarga
desde Apariencia, de los servidores de Google, y se comprueba su huella SHA-256 antes de usarlo;
se guarda en `models/`. Mientras no esté, se ve la mano de cristal.

| Cristal | Contorno luminoso | Silueta sólida |
|---|---|---|
| ![Cristal](docs/capturas/galeria_mano_cristal.png) | ![Contorno](docs/capturas/galeria_mano_contorno.png) | ![Silueta](docs/capturas/galeria_mano_silueta.png) |

*(Imágenes de la galería de poses: `python -m herramientas.galeria_poses`, que dibuja las 6
poses —palma abierta, puño, índice, pellizco, victoria y pulgar arriba— con puntos fijos en cada
estilo de mano y de esqueleto, sin cámara.)*

**Tamaño.** La mano se dibuja pequeña: por defecto mide el **9 %** del alto de la pantalla (de la
muñeca a la punta del corazón; unos 94 px en un monitor 1920 × 1080 al 125 %), ajustable de 4 % a
40 % en **Modo pantalla → Tamaño de la mano**. No depende de lo cerca que estés de la cámara (se
normaliza por el tamaño de tu mano); si quieres, *Crecer un poco al acercar la mano* le da un
toque de profundidad.

**Distancia y calidad de imagen.** Un indicador dice si la mano está *demasiado cerca*, *bien* o
*demasiado lejos*, y avisa si hay poca luz, contraluz o desenfoque; *Ajustar la imagen* cambia la
exposición y el brillo si el controlador de la cámara lo permite. Funciona con la mano cerca de la
cámara (aunque esté algo cortada por el borde): una mano muy cortada o con poca confianza no
mueve el puntero ni hace clic. La resolución y la forma de la cámara (16:9, 4:3…) se detectan
solas y lo calibrado se guarda **por cámara** (la del portátil y una externa no se pisan).

**Zona de la cámara.** *Calibrar con la mano* te pide llevar la mano a las esquinas y los bordes
cómodos de tu alcance y calcula qué parte de la imagen equivale a toda la pantalla (o pantallas):
no hace falta llegar a los bordes de la imagen. También se ajusta a mano arrastrando el rectángulo
sobre la vista previa, o con *Zona automática*.

#### Varias pantallas

![Mapa de pantallas](docs/capturas/modo_pantalla_pantallas.png)

Hay una superposición transparente (sin clics) por monitor, cada una con su escalado; la mano y el
puntero se dibujan en el monitor donde están y, al cruzar un borde, se ven partidos entre los dos.
Tres formas de repartir la cámara, en **Modo pantalla → Pantallas**:

- **Escritorio completo** (por defecto): la zona de la cámara cubre todas las pantallas activas,
  cada una según su tamaño real; los huecos entre monitores se saltan.
- **Una pantalla**: la zona equivale a un monitor (pulsa uno en el mapa).
- **Seguir la pantalla activa**: la zona equivale a una pantalla y pasas a la contigua al salir
  por el borde o con `Ctrl+Alt+N`, con una pequeña animación.

El **mapa** dibuja tus monitores con su posición y proporción reales, con un punto en directo donde
está tu mano, y cada uno se puede activar o desactivar. Si conectas o desconectas un monitor, todo
se reconfigura solo, sin reiniciar; los ajustes se guardan **por distribución de pantallas**, así
que al volver a tus 3 monitores recuperas lo que tenías. Probado con distribuciones simuladas: 1
pantalla, 2 apiladas en vertical con distintas resoluciones, 3 en horizontal con la central como
principal, coordenadas negativas, escalados y orientaciones distintas.

| Gesto | Qué hace |
|---|---|
| Mover la mano | Mueve el puntero, que está **entre las puntas del pulgar y el índice**: justo donde pellizcas, y en el mismo sitio que en la mano proyectada |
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

**El puntero** es un anillo de cristal entre el pulgar y el índice: su tamaño indica cuánto
separas los dedos, se cierra y gana brillo al acercarlos y, al pellizcar, se convierte en un punto
lleno con una pequeña onda. En **Apariencia → Puntero** se elige la forma (anillo, punto o cruz
fina), el tamaño, el color, el brillo, un hilo de cristal entre las dos puntas y un «tic» opcional.

**El pellizco** se mide en **3D** con las coordenadas de la mano en metros que da MediaPipe
(*hand world landmarks*), dividido por el tamaño de la mano: no falla al girar la mano ni al
acercarte o alejarte (sin ellas, usa la medida 2D). Da una **fuerza de 0 a 1** entre tu valor «abierto»
y tu valor «cerrado», y pasa por estados claros: abierto → acercando → pellizco (confirmado tras
unos milisegundos) → mantenido (arrastre) → soltar (con histéresis y un pequeño retardo contra
rebotes). El puntero va en el punto medio estimado entre las **yemas**, se frena al ir cerrando
los dedos y se **congela** al confirmar el clic hasta que te mueves de verdad: cerrar los dedos no
desplaza el clic. No hay pellizco con el puño, con poca confianza, con la mano temblando o de canto;
si el pulgar tapa al índice unos fotogramas, se mantiene el estado con una predicción en vez de
soltar.

**Calibrar el pellizco** te pide abrir la mano y pellizcar varias veces, mide tus valores y
propone los umbrales (se guardan en tu perfil). **Probar el pellizco** muestra la fuerza en directo
con los umbrales y los eventos, y tiene un test: 20 pellizcos a propósito y 30 segundos moviendo
la mano sin pellizcar, con el resultado (detectados, perdidos y falsos disparos).

Fluidez sin gastar: la mano se interpola entre fotogramas de la cámara y se repinta a la
frecuencia del monitor, pero solo el recuadro donde está y solo mientras se mueve.

#### Esqueleto de la mano

En **Apariencia → Esqueleto de la mano**, con vista previa en directo (se usa en la imagen de la
cámara y en el modo pantalla):

- **Estilos:** *Huesos* (cápsulas que se estrechan hacia la punta), *Líneas finas*, *Neón con
  brillo*, *Puntos y conexiones*, *Malla* (palma triangulada) y *Mínimo* (solo yemas y
  articulaciones clave).
- **Color:** único, degradado, por dedo, según la profundidad o según la velocidad.
- Grosor, tamaño y forma de las articulaciones (círculo, anillo o rombo), yemas destacadas,
  opacidad, brillo y estela.
- **Presets** listos, guardar los tuyos, duplicar, **exportar e importar** en un archivo y
  restablecer.

Siempre con antialiasing, suavizado e interpolación entre fotogramas, los segmentos con poca
confianza atenuados, y aparición y desaparición con un fundido.

| Huesos | Neón | Puntos y conexiones |
|---|---|---|
| ![Huesos](docs/capturas/galeria_esqueleto_huesos.png) | ![Neón](docs/capturas/galeria_esqueleto_neon.png) | ![Red](docs/capturas/galeria_esqueleto_red.png) |

La refracción Liquid Glass con captura del escritorio (calidad media o alta, en **Ajustes →
Liquid Glass**) sigue disponible: captura solo el recuadro de detrás de la mano **del monitor donde
está**, excluye la propia superposición, se queda en memoria (nunca se guarda ni se envía) y la
barra de estado avisa con *Captura en memoria* mientras está activa.

### Práctica

Te propone uno de tus gestos activos y comprueba si lo haces a tiempo, sin ejecutar ninguna
acción: puntos, **racha** 🔥 y mejor racha, para aprenderlos jugando.

### Estadísticas

Qué gestos usas más, a qué horas, los últimos 14 días, el porcentaje de aciertos y cómo vas en la
práctica. Cuenta como **fallo** deshacer una acción en los 5 s siguientes (el gesto se disparó sin
querer). Todo se guarda **solo en tu PC** y se puede borrar.

### Atajos de la ventana

| Atajo | Qué hace |
|---|---|
| `Ctrl+K` (o **Buscar** arriba) | **Paleta de comandos**: busca cualquier pantalla, gesto, ajuste u orden (sin tildes, con iniciales: «mp» → Modo pantalla) |
| `Ctrl+Alt+H` (global) | **Chuleta**: todos tus gestos activos y lo que hacen; pincha uno para editarlo |
| `Ctrl+Alt+Z` (global) o `Ctrl+Z` | **Deshacer** la última acción reversible (volumen, canciones, pestañas, zoom, scroll, minimizar/maximizar…). Las repeticiones se deshacen juntas |
| `F11` | Pantalla completa (`Escape` sale). En **Ajustes → Al abrir la ventana**: *Maximizada* (por defecto), *Pantalla completa* o *Recordar tamaño* |
| `Ctrl+Alt+N` (global) | En el modo pantalla, pasar a la pantalla siguiente |
| `Ctrl+1` … `Ctrl+9` | Ir a cada página, en el orden de la barra lateral (el tooltip de cada entrada muestra su atajo) |

**Barra de estado** (arriba a la derecha): el estado de la cámara (**apagada**, **iniciando…**,
los **fps** reales o **problema con la cámara**), **Modo pantalla** cuando está activo y **Captura en
memoria** mientras la mano de cristal captura lo de detrás. Cada indicador lleva icono y texto, y
al pulsarlo lleva a donde se cambia. Mientras la cámara arranca, el recuadro de Inicio muestra un
estado de carga en lugar de quedarse en negro. La ventana, la barra de tareas, la bandeja, el `.exe`,
el instalador y la web usan el mismo logo. Sale de un único dibujo, `packaging/icono/logo.svg`:
`packaging/generar_icono.py` genera todos los tamaños (con los trazos engordados en los pequeños)
y `docs/icono_comparativa.png` para revisarlo sobre barras de tareas claras y oscuras.

### Apariencia

**Estilo** de la interfaz (*Grafito*, *Cristal* o *Claro editorial*), modo **automático** (sigue a Windows al momento), claro u oscuro; seis **paletas** (cambian el
color principal y las manchas del fondo) o un color tuyo; **fondo animado** (muy lento y en pausa
cuando no usas la ventana); **transparencia reducida**; **animaciones**; fondo de Windows
**acrílico** o **Mica** (Windows 11 22H2 o posterior); **efectos avanzados** (refracción real en
la cápsula del gesto, como una lente). Una **vista previa** en miniatura cambia al momento. Además:
mostrar la cámara y el esqueleto, la **vista flotante** (tamaño y esquina) y el **aviso flotante**
(cápsula de cristal con el icono del gesto; esquina y duración).

En **Windows 10** el cristal es el acrílico antiguo (se quita mientras mueves la ventana, que si no
va a tirones); sin soporte, o con la transparencia de Windows apagada, se usa un degradado opaco.

### Ajustes

![Ajustes con el editor Liquid Glass](docs/capturas/ajustes.png)

**Liquid Glass** (arriba del todo): el tema de la mano de cristal, el puntero y el color de la
interfaz, con una **vista previa en directo** (el mismo shader sobre un fondo de muestra).
- **Temas:** Cristal claro, Cristal oscuro, Ámbar, Aurora, Océano, Rosa y Monocromo. Con los
  botones de al lado: **guardar** el tuyo, **duplicar**, **exportar** a un archivo `.json` e
  **importar** uno (si no es un tema válido, se avisa y no se cambia nada).
- **Calidad** (automática, baja, media, alta) y **refracción con el escritorio** sí/no.
- **Color del cristal:** de la **paleta**, **libre** (cualquier color) o **adaptativo** (el de tu
  fondo de pantalla). **Colores de cada parte:** mano, puntero e interfaz por separado (o
  heredados). **Degradado lento del color**, **adaptar al modo claro u oscuro** y **transparencia
  reducida** (superficies opacas).
- **Material:** intensidad del tinte, saturación, brillo, contraste, desenfoque, refracción,
  dispersión, grosor del borde, brillo especular, escarcha, sombra, luz interior, retardo y
  estiramiento. **Restablecer el tema** vuelve a Cristal claro.

Todo sale de un único sistema de temas (`nucleo/tema_cristal.py`, en `config["cristal"]`): al
cambiar un valor aquí o un color en Apariencia, se ve al momento en la mano, el puntero y la
interfaz.

Atajos globales (clic y pulsa la combinación), cámara (**Buscar cámaras** sin congelar la
ventana), fotogramas por segundo y **resolución** (1280 × 720 o 640 × 480), detección (incluido **Detectar dos manos**), qué hace la ✕, **iniciar con Windows**, **iniciar
minimizado**, **idioma** (automático según Windows, castellano, catalán o inglés), **copias de
seguridad** y **restablecer** los valores por defecto (tus gestos se conservan).

**Seguimiento de la mano (avanzado):** los tres umbrales de MediaPipe (encontrar la mano, seguir
viéndola y no volver a buscarla), el suavizado One Euro del esqueleto (corte mínimo y respuesta),
cuánto se mantiene la mano al perderla, **descartar fotogramas imposibles** y **Restablecer
valores recomendados**. Debajo, el panel de **Diagnóstico**: fotogramas por segundo, latencia
(de la cámara a los gestos), confianza de la mano, pérdidas de seguimiento y resolución real.

**Versión:** la versión instalada, **Buscar actualizaciones** y la casilla **Avisarme cuando haya
una versión nueva** (apagada por defecto). Solo consultan `control-gestos.vercel.app/versiones.json`,
en segundo plano y sin enviar ningún dato tuyo; si hay una versión nueva, te avisa y ofrece abrir
la web. Nunca descarga ni instala nada por su cuenta. Con el aviso activado, comprueba como mucho
una vez al día al abrir el programa y solo avisa una vez por versión.

**Copias de seguridad:** al abrir el programa se hace una copia de la configuración y de tus gestos
(solo si algo ha cambiado; se guardan las 10 últimas). En Ajustes puedes hacer una ahora o
**restaurar** cualquiera con un clic (antes se guarda una copia de lo actual).

**Si hay un problema** (cámara ocupada, imagen negra, falta el modelo…), aparece un aviso arriba con
un botón para arreglarlo (reintentar, ir a los ajustes de cámara, abrir la carpeta…).

**Acerca de:** versión, sistema y fondo en uso, licencias de las librerías y botones para abrir el
registro de errores y la carpeta de datos.

---

## Dónde se guarda todo

Desde el código, en la carpeta `datos\` del proyecto (como siempre). **Con el instalador o la
versión portable, en `%APPDATA%\control-gestos\`** (los mismos archivos, sin el `datos\`
delante), nunca junto al programa: así se conservan al actualizar y al desinstalar.

**Pasar tus datos del código al programa instalado:** con los dos cerrados, copia el contenido de
`datos\` a `%APPDATA%\control-gestos\` (o usa **Gestos → Exportar…** e **Importar…**).

| Archivo | Contenido |
|---|---|
| `datos\config.json` | Ajustes, apariencia y gestos (se crea al arrancar; no se sube a git) |
| `datos\gestos_personalizados.json` | Muestras de tus gestos: solo coordenadas de la mano |
| `datos\config_v1_copia_seguridad.json` | Copia intacta del `config.json` de la versión 1, si existía |
| `datos\config_v4_copia_seguridad.json` | Copia intacta del `config.json` de antes del rediseño (versión 4) |
| `datos\copias\` | Copias de seguridad automáticas (las 10 últimas) |
| `datos\estadisticas.json` | Estadísticas de uso (solo en tu PC) |
| `datos\control-gestos.log` | Mensajes de la última ejecución |

**Desde versiones anteriores:** al arrancar, el `config.json` se pone al día solo y sin perder
nada. De la versión 1 se conservan atajos, cámara, tiempos y secuencias; de la 4 (antes del
rediseño), el tema pasa a modo claro/oscuro + transparencia y un color elegido a mano se conserva.

---

## Cómo funciona

```
main.py                 puerta de entrada: si ya está abierto solo muestra la ventana; si no, arranca
lanzadores/             iniciar.bat, iniciar_consola.bat (con consola) y cerrar.bat
nucleo/
  aplicacion.py         une las piezas: ventana, bandeja, atajos, hilo de cámara, servicios
  config.py             valores por defecto, gestos predefinidos, cargar/guardar, migraciones (v1, v5)
  acciones.py           catálogo de acciones (cuáles son delicadas o se revisan al importar)
  intercambio.py        exportar/importar gestos, validando todo lo que viene de fuera
sistema/                integración con Windows
  atajos.py             atajos globales de teclado (pynput)
  instancia.py          una sola copia abierta: mostrarla, sustituir versiones antiguas, cerrar
  inicio_windows.py     accesos directos: escritorio, menú Inicio e iniciar con Windows
  programas.py          juegos de Steam/Epic y programas del menú Inicio (para «Abrir un programa o juego»)
  cerrar.py             cierra el programa pase lo que pase (lo usa lanzadores/cerrar.bat)
  pantallas.py          monitores en píxeles reales (para el ratón con varios monitores y escalado)
motor/
  camara_hilo.py        hilo aparte con cámara y reconocimiento (la interfaz no se bloquea)
  reconocedor.py        cámara + MediaPipe Gesture Recognizer (API Tasks, modo VIDEO)
  seguimiento.py        esqueleto estable: saltos imposibles fuera, suavizado One Euro por punto,
                        la mano se mantiene un instante al perderla, interpolación y diagnóstico
  caracteristicas.py    poses calculadas con los puntos: dedos levantados, pellizco, OK
  movimiento.py         deslizar a izquierda, derecha, arriba o abajo
  manos.py              lateralidad de cada mano y Procesador: lo que se hace con cada fotograma
                        (un detector por mano + uno para las dos a la vez, pausa compartida)
  personalizados.py     gestos grabados: forma de la mano + recorrido (DTW), comprobación de los
                        dedos, calidad de las muestras, umbrales automáticos y método antiguo
  dos_manos.py          gestos grabados con las dos manos: forma de cada una, recorrido y relación
  suavizado.py          suaviza las poses entre fotogramas (un fotograma malo no rompe el gesto)
  detector.py           decide qué gesto se ha hecho (pose, secuencia, movimiento) y sus prioridades
  modo_pantalla.py      modo pantalla: puntero con la mano, pellizcos (clic, arrastrar, scroll)
  proyeccion.py         mano proyectada: de la cámara a la pantalla, calibración del área, estela
  segmentacion.py       mano real recortada: modelo de segmentación (descarga verificada) y máscara
interfaz/
  ventana.py            ventana de cristal con la barra lateral, las pantallas y las superposiciones
  idioma.py             tr("..."): traducciones (idiomas/es.json, ca.json, en.json)
  tema/                 sistema de diseño Liquid Glass
    tokens.py           TODOS los valores: colores, radios, sombras, tipografía, duraciones, paletas
    estado.py           tema actual (modo, color, transparencia, animaciones), sigue a Windows
    sistema.py          versión de Windows y qué cristal usar; modo, transparencia y animaciones de Windows
    ventana_cristal.py  ventana sin marco (PySideSix-Frameless-Window), snap layouts, acrílico/Mica
    fondo.py, qss.py, iconos.py (+ iconos/ de Lucide)
  componentes/          panel de cristal, controles (botón, interruptor, segmentado...), barra lateral,
                        pila animada, vista de cámara, esqueleto, tarjeta de gesto, historial,
                        gráficos, pasos, formularios, superposición, aviso de problemas, vista previa
  pantallas/            inicio, gestos, apariencia, ajustes, práctica, estadísticas, acerca
  superposiciones/      tutorial/ (un archivo por paso), chuleta, paleta de comandos
  flotantes/            aviso flotante y vista flotante de la cámara
  asistente_gesto.py    crear o regrabar un gesto
  pagina_acciones.py    tus acciones de varios pasos
  editor_accion.py      selector de acciones (con buscador), captura de teclas, lista de juegos
  modo_pantalla.py      superposición con la mano (deja pasar el ratón), calibración y su página
  mano_proyectada.py    dibujo de la mano proyectada: cristal, esqueleto, puntero, recorte, estela
  bandeja.py            icono de la bandeja (logo + insignia de estado) y menú de cristal
servicios/              lógica de la interfaz sin pantalla: progreso del gesto, lista de gestos,
                        deshacer, estadísticas, práctica, paleta de comandos, perfiles, copias,
                        tutorial (pasos, lecciones y primeros pasos)
herramientas/           demo_tema (sistema de diseño), medir_consumo (CPU y GPU), medir_procesado
                        (ms por fotograma sin cámara), capturas (README), extraer_textos y
                        envolver_textos (traducciones)
tests/                  pruebas sin cámara ni pantalla: detector, características, gestos
                        personalizados, acciones, atajos, configuración y migraciones, importar/
                        exportar, contraste del tema, deshacer, estadísticas, práctica, paleta,
                        perfiles, copias e idiomas (que no falte ninguna traducción)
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
- Los gestos personalizados se comparan con tus muestras por la **forma de la mano** (y, en los
  movimientos, también por el **recorrido**, con umbrales separados): ver *Crear gesto*. Un
  movimiento cuenta al terminarlo (al pararse la mano), y mientras la mano sigue quieta no se
  vuelve a calcular.
- Los deslizamientos miden cuánto se mueve el centro de la palma en medio segundo, en "tamaños de
  mano", y tienen que ser claramente horizontales o verticales.
- Minimizar/restaurar usa `MinimizeAll` y `UndoMinimizeALL` de `Shell.Application` (no `Win+D`, que
  alterna y se puede desincronizar). Restaurar solo actúa si antes minimizó el programa.
- Solo puede haber una copia del programa abierta a la vez.

### Shaders de la mano de cristal

Los shaders están en `interfaz/shaders` (`.frag` y `.vert`, GLSL 440) y se usan ya compilados
(`.qsb`, con versiones para Direct3D, OpenGL y Metal). Si cambias uno, vuelve a compilarlos con
`python -m herramientas.compilar_shaders` (usa la herramienta `qsb` que trae PySide6).

### Añadir una acción nueva

En `nucleo/acciones.py`, dentro de `ACCIONES`:

- Si es una combinación de teclas fija, basta una línea:
  `"mi_accion": _teclas("Nombre visible", "<ctrl>+<alt>+k", "Grupo"),`
- Si no, escribe una función que reciba el diccionario de la acción y devuelva un texto corto, y
  añádela con `_accion(...)` (con `delicada=True` si es peligrosa, `parametro=_param("texto", "…")`
  si necesita un valor y `revisar_al_importar=True` si abre o ejecuta cosas).

Aparecerá sola en los desplegables. (Sin programar, la acción *Pulsar una combinación de teclas*
ya permite cualquier atajo.)

---

## Rendimiento

La interfaz se dibuja en la CPU (Qt) y el cristal de la ventana lo compone Windows. Medido con
`python -m herramientas.medir_consumo` (Windows 11, % de un núcleo):

| Situación | CPU |
|---|---|
| Ventana a la vista y en uso (fondo animado) | ~3 % |
| Sin fondo animado | <1 % |
| Inicio con la cámara a 30 fps | ~30–45 % (la versión anterior: ~100 %) |
| Minimizada o en la bandeja | <1 % |

Medido de nuevo tras el rediseño (fase D, `medir_consumo --segundos 6`): ventana a la vista
**0,9 %** (0,2 % sin fondo animado), Inicio con la cámara simulada a 30 fps **~10 %**. La vista
previa del editor Liquid Glass solo se anima mientras se ve. Con el estilo Grafito (varias tomas): ventana a la vista
**0,2–0,4 %**, Inicio con la cámara simulada entre **1 % y 29 %** (varía mucho de una toma a otra) y
minimizada con la cámara activa **~13 %** (la cámara y el reconocimiento siguen trabajando).

Procesado de cada fotograma sin contar MediaPipe (`python -m herramientas.medir_procesado`, 4
movimientos y 2 poses personalizadas): ~0,35 ms de media con una mano y ~0,5 ms con dos
(referencia sin gestos personalizados: ~0,1 ms). MediaPipe gasta aparte unos 10–30 ms por
fotograma; para comparar con tu cámara 1 mano frente a 2: `python -m herramientas.medir_mediapipe`.

**Seguimiento de la mano** (`python -m herramientas.medir_seguimiento`, una mano quieta delante):
fotogramas por segundo, ms del modelo y latencia en 640 × 480 y 1280 × 720, y el **temblor** de los
puntos sin suavizar y con el suavizado One Euro. Con la webcam de referencia: 30 fps en las dos
resoluciones, MediaPipe ~15 ms por fotograma con la mano a la vista (~28 ms buscándola) y unos
30 ms de latencia; se usa 1280 × 720 por defecto (más precisión con la mano lejos, y su forma
16:9 coincide con la de la pantalla). Dibujar el esqueleto cuesta ~1,5 ms por mano, y solo se
repinta a la frecuencia de la pantalla mientras se mueve.

**Arranque:** `main.py` solo carga lo mínimo para saber si el programa ya está abierto (entonces
muestra su ventana al momento, ~0,3 s). Si no lo está, la ventana aparece en ~1 s; MediaPipe (más
de 1 s de carga) se carga al encender la cámara, no al abrir. Si haces doble clic en el acceso
directo mientras arranca, la segunda vez espera a la primera en vez de empezar de cero.

**Modo pantalla** (mano simulada moviéndose, dos monitores —1920 × 1080 al 125 % y 1920 × 1080 al
100 %—, Intel Core 7 150U con gráficos integrados; sin contar la cámara ni MediaPipe):

| Estilo de mano | Fotogramas por segundo (cada monitor) | CPU (de todo el equipo) |
|---|---|---|
| Cristal (por defecto) | ~62 | ~4,8 % |
| Contorno luminoso | ~62 | ~4,1 % |
| Silueta sólida | ~62 | ~4,7 % |
| Esqueleto | ~62 | ~3,5 % |
| Puntero | ~62 | ~2,7 % |
| Mano oculta | 0 (no se dibuja ni se captura nada) | ~0 % |

La mano de cristal se compone en la CPU en ~3 ms con el tamaño por defecto (hasta ~9 ms a
tamaños grandes) y se rehace como mucho 30 veces por segundo; entre medias se reutiliza. Con la
refracción Liquid Glass (calidad media o alta) se suma ~2,5 % de CPU por la captura y ~13 % de la
GPU integrada. Antes de este trabajo la mano medía el 49–82 % del alto de la pantalla y una mano
grande tardaba hasta 158 ms en dibujarse.

El fondo animado se mueve muy despacio (un fotograma cada 2 s) y se para cuando usas otra
aplicación; la imagen de la cámara se repinta como mucho 24 veces por segundo; los paneles de
cristal se pintan una vez y se reutilizan. Para equipos lentos: *Transparencia reducida* y sin
fondo animado.

## Problemas frecuentes

| Problema | Solución |
|---|---|
| Aviso "No se puede abrir la cámara" | Otra aplicación la está usando: pulsa **Reintentar** o elige otra en Ajustes → Cámara |
| Aviso "La cámara envía imagen negra" | Está tapada o desactivada (muchos portátiles tienen una tecla o tapa de cámara) |
| Aviso "Falta el modelo de reconocimiento" | Descarga `gesture_recognizer.task` en la carpeta `models` (ver la instalación) |
| El esqueleto tiembla, se pierde o se deforma | Ajustes → Seguimiento de la mano: baja el corte mínimo (temblor), baja «seguir viéndola» (se pierde), deja activado **Descartar fotogramas imposibles**; mira las cifras en **Diagnóstico** |
| Un gesto no se reconoce bien | Sube su **sensibilidad** en Gestos, practícalo en **Práctica** o mira en Inicio qué detecta |
| Un gesto se dispara sin querer | Baja su sensibilidad o sube su tiempo mantenido; deshazlo con `Ctrl+Alt+Z` |
| El atajo no hace nada | Puede que otra aplicación use la misma combinación: cámbiala en Ajustes |
| La ventana va lenta o se ve mal el cristal | Apariencia → *Transparencia reducida* y quita el fondo animado |
| No veo la ventana | Está en la bandeja del sistema (junto al reloj; puede estar en la flecha ^), o vuelve a abrir el acceso directo |
| Algo se ha desconfigurado | Ajustes → Copias de seguridad → **Restaurar** una copia anterior |
| No responde o algo raro | Ciérralo con **Cerrar control-gestos** (menú Inicio) o `lanzadores\cerrar.bat` y vuelve a abrirlo |
| Ver qué está pasando | Arranca con `lanzadores\iniciar_consola.bat` o Acerca de → *Abrir el registro de errores* |

## Construir el instalador y publicar versiones

### Construir en tu PC

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-build.txt   # PyInstaller
winget install --id JRSoftware.InnoSetup -e                          # Inno Setup 6
packaging\construir.bat
```

Deja en `dist\` la carpeta del programa, `control-gestos-setup-<versión>.exe`,
`control-gestos-<versión>-portable.zip` y `SHA256SUMS.txt`. Los modelos se descargan solos a
`models\` si faltan, y antes de empaquetar se comprueba el `.exe` con
`control-gestos.exe --comprobar` (carga el modelo con MediaPipe, sin cámara). Más detalles,
incluida la firma de código, en [`packaging/LEEME.md`](packaging/LEEME.md).

### Publicar una versión

La versión está en un solo sitio: `version.py`. Los cambios de cada versión se apuntan en
[`CHANGELOG.md`](CHANGELOG.md) (sección *[Sin publicar]*).

1. En `main`, con todo guardado en git:

   ```powershell
   .venv\Scripts\python.exe scripts\publicar.py
   ```

   Te pide la versión (p. ej. `2.1.0` o `2.1.0-beta.1`), comprueba que el árbol está limpio y
   que el CHANGELOG tiene su sección (si no, te ofrece convertir *[Sin publicar]*), pone la
   versión en `version.py`, hace el commit y el tag `vX.Y.Z`, y te enseña el `git push`
   (solo lo ejecuta si le dices que sí). Con `--simular` lo comprueba todo sin cambiar nada.
2. Al subir el tag, GitHub Actions (`.github/workflows/release.yml`) pasa las pruebas, construye
   el instalador, crea la **GitHub Release** con las notas del CHANGELOG (si la versión lleva
   `-beta` o `-rc`, como *prerelease*) y sube el instalador, el ZIP y `SHA256SUMS.txt`.
3. Después regenera `web/versiones.json` y lo sube a `main`; Vercel despliega la web y la sección
   *Instalar* ofrece la versión nueva (y las anteriores en «Otras versiones»).

Las pruebas (`.github/workflows/tests.yml`) se ejecutan en cada push y pull request, junto con
`ruff` (revisor de código y de seguridad, configurado en `pyproject.toml`), `pip-audit`
(vulnerabilidades conocidas en las dependencias), CodeQL y la revisión de dependencias.
GitHub Actions instala desde `requirements-build.lock`, con la huella SHA-256 de cada paquete.
Cada release lleva además una lista de componentes (SBOM, `.spdx.json`) y una atestación de
procedencia. Todo explicado en [`docs/ESTRUCTURA_Y_SEGURIDAD.md`](docs/ESTRUCTURA_Y_SEGURIDAD.md);
cómo colaborar, en [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Tecnología

Python · [MediaPipe Gesture Recognizer](https://ai.google.dev/edge/mediapipe/solutions/vision/gesture_recognizer) · OpenCV · PySide6 · [PySideSix-Frameless-Window](https://github.com/zhiyiYo/PyQt-Frameless-Window) · pynput · pywin32 · Pillow · iconos [Lucide](https://lucide.dev)

## Licencia

Código bajo licencia **MIT** (ver [`LICENSE`](LICENSE)). Las dependencias y recursos de terceros tienen sus propias licencias: consulta [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).

## Privacidad

La aplicación funciona en local: no envía imágenes ni datos a ningún servidor y no incluye telemetría. Solo se conecta a internet:

- Desde el código, una vez, para descargar el modelo de gestos (el instalador ya lo incluye).
- **Solo si tú lo pides**, para buscar actualizaciones (botón de Ajustes o la casilla «Avisarme…»,
  apagada por defecto): descarga `control-gestos.vercel.app/versiones.json` sin enviar ningún dato.
- Si eliges el estilo de mano «recorte» y su modelo no está, para descargarlo de Google
  (versión fija y huella comprobada).
- Cuando tú configuras una acción que abre una web.

Más detalles en la [política de privacidad](https://control-gestos.vercel.app/privacidad.html).

## Seguridad

- ¿Has encontrado un fallo de seguridad? **No abras un issue público**: usa el
  [aviso privado](https://github.com/aaaleex/control-gestos/security/advisories/new) (ver
  [`SECURITY.md`](SECURITY.md)).
- Firma de código: [`CODE_SIGNING_POLICY.md`](CODE_SIGNING_POLICY.md).
- Revisión completa de estructura y seguridad: [`docs/ESTRUCTURA_Y_SEGURIDAD.md`](docs/ESTRUCTURA_Y_SEGURIDAD.md).
