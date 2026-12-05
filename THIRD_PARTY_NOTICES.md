# Avisos de terceros

control-gestos usa software y recursos de terceros, cada uno con su propia licencia.
El código propio del proyecto es MIT (ver `LICENSE`). Revisa las licencias exactas de las
versiones que instales antes de redistribuir el programa.

## Aplicación (Python)

| Componente | Licencia | Notas |
|---|---|---|
| MediaPipe | Apache 2.0 | Reconocimiento de la mano |
| Modelo `gesture_recognizer.task` | Apache 2.0 (según su ficha de modelo de Google) | No se incluye en el repositorio: se descarga aparte (ver README) |
| OpenCV (`opencv-contrib-python`) | Apache 2.0 | Incluye FFmpeg (LGPL) en sus ruedas |
| NumPy | BSD-3-Clause y otras permisivas | |
| PySide6 / Qt for Python | LGPL v3 / GPL v3 / comercial | Si algún día distribuyes un instalador, enlaza Qt de forma dinámica (carpeta, no «un solo archivo»), incluye el texto de la LGPL y permite sustituir las bibliotecas de Qt |
| pynput | LGPL v3 | Mismas condiciones de redistribución que Qt |
| pywin32 | PSF / ZPL | |
| Pillow | MIT-CMU (HPND) | |
| pytest (solo desarrollo) | MIT | |

## Web (`web/vendor/`, autoalojado)

| Componente | Versión | Licencia |
|---|---|---|
| GSAP y ScrollTrigger | 3.12.5 | GSAP Standard «no charge» license (https://gsap.com/standard-license) |
| Lenis | 1.1.13 | MIT |
| three.js | 0.160.0 | MIT |
| MediaPipe Tasks Vision (JS y WASM) | 0.10.14 | Apache 2.0 |
| Geist y Geist Mono (fuentes) | 5.3.0 (@fontsource) | SIL Open Font License 1.1 |

Los textos de licencia de las fuentes, three.js y Lenis están en `web/vendor/`.

## Marcas

Windows, Spotify, Steam, Google, MediaPipe y otros nombres que aparezcan son marcas de sus
propietarios. control-gestos es un proyecto independiente y no está afiliado ni respaldado por ellos.
