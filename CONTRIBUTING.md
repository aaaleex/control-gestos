# Cómo contribuir

¡Gracias por querer ayudar! control-gestos lo mantiene una sola persona, así que lo que más
ayuda es:

- **Avisar de fallos** con la plantilla de [issues](https://github.com/aaaleex/control-gestos/issues/new/choose):
  qué hiciste, qué esperabas y qué pasó, tu versión de Windows y la del programa.
  Si adjuntas el registro (Acerca de → *Abrir el registro de errores*), échale un vistazo
  antes: no guarda imágenes ni lo que escribes, pero sí nombres de gestos.
- **Sugerir mejoras** con la plantilla de sugerencias.
- **Traducir** (catalán, inglés y los idiomas de la web).
- **Código**: mejor abre antes un issue para hablarlo, sobre todo si es un cambio grande.

Los fallos de seguridad **no** van en un issue público: mira [SECURITY.md](SECURITY.md).

## Preparar el entorno

Sigue «Instalación paso a paso» del [README](README.md) (Windows 10/11 y Python 3.12). Después:

```powershell
.venv\Scripts\python.exe -m pytest          # pruebas (no necesitan cámara)
.venv\Scripts\python.exe -m ruff check .    # estilo, errores y avisos de seguridad
```

Las dos cosas las pasa también GitHub Actions en cada pull request, junto con CodeQL y la
revisión de dependencias.

## Normas del código

- **En castellano**: nombres de variables, funciones, comentarios y mensajes de commit.
- **Textos de la app** siempre con `tr("...")` y traducidos en `interfaz/idiomas/` (ca y en):
  `python -m herramientas.extraer_textos` dice cuáles faltan.
- **Textos de la web**: edita `web/index.html` y ejecuta `scripts/generar_idiomas.py`.
- **Nada de red ni telemetría nuevas** en la app, y ninguna imagen de la cámara fuera de la memoria.
- **Colores y tamaños** de la interfaz desde `interfaz/tema/tokens.py`.
- **Icono**: se cambia en `packaging/icono/logo.svg` y se regenera con `packaging/generar_icono.py`.
- **Dependencias**: versión fija en `requirements.txt` y regenera `requirements-build.lock`
  (instrucciones en `tests/test_dependencias.py`).
- Commits pequeños y con un mensaje que diga **qué** cambia y **por qué**.

## Pull requests

1. Haz un fork y una rama desde `main`.
2. Añade o actualiza pruebas si cambias lógica.
3. Apunta el cambio en `CHANGELOG.md`, sección *[Sin publicar]*, pensando en quien usa el programa.
4. Abre el PR y rellena la plantilla.

Al contribuir aceptas que tu código se publique con la licencia del proyecto (MIT) y que sigas
el [código de conducta](CODE_OF_CONDUCT.md).
