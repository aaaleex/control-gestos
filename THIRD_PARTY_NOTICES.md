# Avisos de terceros

control-gestos usa software y recursos de terceros, cada uno con su propia licencia.
El código propio del proyecto es MIT (ver `LICENSE`). Revisa las licencias exactas de las
versiones que instales antes de redistribuir el programa.

## Aplicación (Python)

| Componente | Licencia | Notas |
|---|---|---|
| MediaPipe | Apache 2.0 | Reconocimiento de la mano |
| Modelo `gesture_recognizer.task` | Apache 2.0 (según su ficha de modelo de Google) | No está en el repositorio: se descarga aparte (ver README). El instalador y el ZIP portable sí lo incluyen |
| Modelo `selfie_segmenter.tflite` | Apache 2.0 (según su ficha de modelo de Google) | Recorte de la mano del modo pantalla. Incluido en el instalador; desde el código se descarga al elegir ese estilo |
| OpenCV (`opencv-contrib-python`) | Apache 2.0 | Incluye FFmpeg (LGPL) en sus ruedas |
| NumPy | BSD-3-Clause y otras permisivas | |
| PySide6 / Qt for Python | LGPL v3 / GPL v3 / comercial | El instalador usa PyInstaller en modo carpeta (no «un solo archivo»): las bibliotecas de Qt quedan sueltas en `_internal\PySide6` y se pueden sustituir. Los textos de licencia van en la carpeta `licencias\` del programa instalado |
| pynput | LGPL v3 | Mismas condiciones de redistribución que Qt |
| pywin32 | PSF / ZPL | |
| Pillow | MIT-CMU (HPND) | |
| matplotlib (dependencia de MediaPipe) | Licencia de matplotlib (basada en la PSF) | Se incluye en el instalador porque MediaPipe la importa |
| dxcam, comtypes | MIT | Captura del escritorio para la refracción del cristal |
| PySideSix-Frameless-Window | LGPL v3 | Mismas condiciones que Qt |
| pytest (solo desarrollo) | MIT | |
| PyInstaller (solo para construir) | GPL v2 con excepción para el cargador | La excepción permite distribuir el `.exe` resultante con cualquier licencia |
| Inno Setup (solo para construir) | Licencia de Inno Setup (permisiva) | Genera el instalador `control-gestos-setup-<versión>.exe` |

Con el programa instalado, `LICENSE`, este archivo, `CHANGELOG.md` y los textos de licencia de
cada componente (carpeta `licencias\`) están junto a `control-gestos.exe`.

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
