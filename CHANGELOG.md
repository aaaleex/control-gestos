# Registro de cambios

Todos los cambios importantes de control-gestos se apuntan aquí.

El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y las versiones
siguen [Versionado Semántico](https://semver.org/lang/es/) (`MAYOR.MENOR.PARCHE`, y
`-beta.N` o `-rc.N` para las versiones de prueba).

Cómo se usa:

- Mientras trabajas, apunta los cambios en **[Sin publicar]**.
- Al publicar, `scripts/publicar.py` convierte «[Sin publicar]» en la sección de la versión
  nueva (con la fecha de hoy) si aún no la has creado tú. Las notas de esa sección son las que
  aparecen en GitHub Releases y en la web.
- Apartados: **Añadido** (funciones nuevas), **Cambiado** (cambios en lo que ya había),
  **Corregido** (errores arreglados). Escribe para quien usa el programa, no para quien lo programa.

## [Sin publicar]

### Añadido

- Inicio: con la cámara apagada, un aviso claro con el botón «Encender cámara» en lugar de un
  recuadro negro.
- Un anillo alrededor del icono del gesto se llena mientras mantienes una pose, con el mismo
  tiempo con el que se dispara.
- Estadísticas: al pasar el ratón por las barras de «A qué horas» y «Últimas dos semanas» se ve la
  hora o el día y el total exacto. La tarjeta «Práctica» tiene un botón «Practicar ahora».
- Ajustes: los parámetros técnicos del seguimiento están en «Ajustes expertos de seguimiento»,
  cerrado por defecto (recuerda si lo dejas abierto). Los valores buenos del diagnóstico salen en
  verde.
- Apariencia: miniaturas de cada estilo de mano, un monitor con sus cuatro esquinas para elegir
  dónde sale el aviso (también con las flechas) y un cuentagotas en el círculo del color propio.

- Tutorial nuevo de primera vez, en 8 pasos cortos: una mano animada que enseña de qué va; la
  cámara con ayuda de verdad (te dice la causa si falla y trae botones para abrir la privacidad de
  Windows, reintentar o probar otra cámara, y deja elegir si tienes varias); luz y distancia con
  dos medidores y el contorno de una mano sobre la imagen, que sigue solo cuando todo está bien;
  elegir para qué lo vas a usar *antes* de practicar; una lección con los gestos de ese perfil
  (uno quieto y uno deslizando) con su animación, el anillo, pistas si no sale y «Saltar este
  gesto»; «Pruébalo», que enseña lo que pasaría en tu PC sin tocar nada y termina con «Activarlo de
  verdad»; dónde vive la app (icono de la bandeja, iconos ocultos y atajos); y un final con lo
  conseguido, sugerencias y «Empezar a usarlo».
- Si cierras o saltas el tutorial a medias, la próxima vez puedes seguir donde lo dejaste.
- Inicio: lista de «Primeros pasos» que se marca sola (probar un gesto, crear uno, mirar las
  estadísticas). Se oculta al completarla o al cerrarla.
- «Practicar gestos» en Ajustes → Ayuda y en `Ctrl+K`: la lección del tutorial sin el resto.
- El tutorial se recorre entero con el teclado: Intro sigue, `Alt+←` vuelve y `Esc` lo salta.

- Cada versión publicada lleva la lista de lo que incluye (SBOM) y una prueba firmada por GitHub
  de que se construyó aquí a partir del código público (`gh attestation verify`). La web y el
  README explican qué es el aviso de SmartScreen y cómo comprobar que la descarga es la original.
- Política de firma de código, guía para avisar de fallos de seguridad en privado, guía para
  colaborar y código de conducta.

### Cambiado

- Un solo icono en todas partes, el mismo que la web (cinco dedos con las yemas cian sobre azul
  marino): el `.exe`, el instalador y sus accesos, la ventana, la barra de tareas, la bandeja,
  «Acerca de» y la imagen al compartir la web. En la bandeja, el estado es un punto pequeño en la
  esquina (verde = reconociendo, gris = en pausa, sin punto = apagado). Se ve nítido a 16 px y
  sobre barras de tareas claras y oscuras.
- La barra de arriba dice el estado real: «En vivo · 30 fps», «Pausado» o «Cámara apagada».
- Inicio: sin el botón «Pausar» (el interruptor de «Reconocimiento» hace lo mismo y ahora se
  resalta cuando está activo). «Gestos activos» en una sola columna con la acción a la derecha, y
  la misma acción repetida en «Reciente» se agrupa en una fila con contador (×2, ×3…).
- Las cámaras de Inicio, Crear gesto y Práctica ya no dejan franjas negras: Inicio llena el
  recuadro y en Crear gesto y Práctica se ve la imagen entera.
- Gestos: las tarjetas solo llevan icono, nombre, acción e interruptor (la sensibilidad está en el
  panel de la derecha, con una ayuda bajo cada tiempo).
- Crear gesto: «Borrar todas» solo se puede pulsar si hay muestras, y el progreso se ve en cinco
  barritas.
- Modo pantalla: el botón principal lleva su atajo y «Cómo se usa» son cuatro tarjetas cortas.
- Paleta de comandos: lo que se ve (nombre y acción) cuenta más que las palabras ocultas; con «vol»
  salen primero los gestos de volumen.
- Barras de desplazamiento finas, cursor de mano en todo lo que se pulsa y foco visible con el
  teclado. En Grafito claro, el fondo es un poco más gris y las tarjetas tienen una sombra suave.

- Al activar un gesto importado que abre o ejecuta algo, se muestra qué hará exactamente y hay
  que confirmarlo. Un gesto pendiente de revisar no se ejecuta aunque esté activado.
- «Abrir programa» ya no abre enlaces especiales de Windows (`ms-settings:`, `search-ms:`,
  `file:`…) que podían colarse en un gesto importado.
- El registro de errores ya no guarda el texto que escribe la acción «Escribir texto» ni los
  comandos: solo el nombre del gesto, el tipo de acción y si funcionó.
- Otros programas de otros usuarios del PC no pueden comunicarse con control-gestos.
- Los temas importados tienen un tamaño máximo, y la descarga del modelo del recorte de la
  mano se detiene si llega algo más grande de lo esperado.

### Corregido

- Tutorial: «Dejarlo como está» no se traducía al catalán ni al inglés.
- «1 dedo» (y no «1 dedos»), también en catalán e inglés.
- La chuleta ya no repite el nombre del gesto («Pulgar arriba · Pose mantenida»).
- Práctica: el «¡Bien!» salía dos veces.
- Apariencia: en la vista previa, el título se cortaba contra el interruptor.
- Ajustes: un bloque que se abría dentro de una tarjeta no la hacía crecer.
- Un archivo de versiones mal formado ya no da error al buscar actualizaciones.

## [2.0.0-beta.1] - 2026-12-07
### Añadido

- Instalador para Windows (`control-gestos-setup-<versión>.exe`): se instala para tu usuario,
  sin pedir permisos de administrador, con accesos directos en el menú Inicio y, si quieres,
  en el escritorio y al iniciar Windows. Instalar una versión nueva actualiza la anterior.
- Versión portable en ZIP (`control-gestos-<versión>-portable.zip`), sin instalar nada.
- Ajustes muestra la versión instalada.
- Ajustes → «Buscar actualizaciones»: comprueba si hay una versión nueva en la web del
  proyecto. Opcional y apagado por defecto: el programa no se conecta a internet si no lo
  pides tú.
- Gestos de la mano para controlar Windows: más de 50 acciones, gestos propios con un
  asistente, gestos de las dos manos, modo pantalla (la mano mueve el puntero), práctica,
  estadísticas, chuleta, paleta de comandos, idiomas (castellano, català, English) y copias de
  seguridad de la configuración.

### Cambiado

- Con el instalador o la versión portable, tu configuración, tus gestos y el registro se guardan
  en `%APPDATA%\control-gestos`. Desde el código se siguen guardando en la carpeta `datos\`
  del proyecto, como siempre.
- La numeración de versiones pasa a ser `2.0.0` en todas partes (la barra lateral decía «3.0»).
