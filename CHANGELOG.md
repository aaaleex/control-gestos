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
