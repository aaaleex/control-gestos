# Empaquetado de control-gestos

| Archivo | Para qué |
|---|---|
| `construir.bat` | Construye en tu PC: programa, ZIP portable e instalador en `dist\` |
| `construir.py` | Lo que hace de verdad la construcción (lo usan `construir.bat` y la release de GitHub) |
| `control-gestos.spec` | Configuración de PyInstaller (modo carpeta, sin consola, recursos y modelo) |
| `instalador.iss` | Instalador de Inno Setup (por usuario, sin administrador) |
| `generar_icono.py` | Dibuja `icono.ico` a partir del logo de la web |

Pasos de `construir.py`: modelos → PyInstaller → licencias → autocomprobación del `.exe`
(`control-gestos.exe --comprobar`, carga el modelo con MediaPipe sin cámara) → instalador →
ZIP → `SHA256SUMS.txt`.

## Firma de código (todavía NO está firmado)

El instalador y `control-gestos.exe` **no llevan firma digital**. Por eso Windows SmartScreen
muestra «Windows protegió tu PC» y la web explica cómo seguir («Más información → Ejecutar de
todas formas») y cómo comprobar el SHA-256. No digas en ningún sitio que está firmado hasta
que lo esté.

Opciones reales para firmarlo:

### 1. SignPath Foundation (gratis para código abierto)

[SignPath Foundation](https://signpath.org/) firma gratis proyectos de código abierto con su
propio certificado. Requisitos principales (revísalos en su web, pueden cambiar):

- Licencia de código abierto aprobada por la OSI (MIT lo es) y **repositorio público**
  (ahora mismo `aaaleex/control-gestos` es privado).
- Que el binario se construya en un sistema de integración continua a partir del código del
  repositorio (GitHub Actions ya lo hace) y que lo que se firma sea exactamente lo construido.
- Solicitud aprobada por ellos y políticas de firma (quién aprueba cada firma, etc.).

Se integra con la acción oficial `signpath/github-action-submit-signing-request`: el workflow
sube el artefacto sin firmar, SignPath lo firma y el workflow descarga el firmado.

### 2. Certificado de firma de código de pago

- **OV (validación de organización o individual)**: de una CA (Sectigo, DigiCert, SSL.com,
  Certum…). Desde junio de 2023 la clave privada debe estar en hardware (token USB o HSM en la
  nube), así que para firmar en GitHub Actions hace falta un servicio de firma en la nube
  (p. ej. DigiCert KeyLocker, SSL.com eSigner, Azure Key Vault). Certum tiene una opción más
  barata para desarrolladores de código abierto.
- **Microsoft Artifact Signing** (antes «Trusted Signing»): servicio de Microsoft por
  suscripción mensual, con acción de GitHub oficial. Comprueba si está disponible para
  particulares en España antes de contar con él.
- Ojo: ni siquiera un certificado EV quita el aviso de SmartScreen desde el primer día; la
  reputación se gana con descargas. Firmar sí evita el «Editor desconocido» y permite
  comprobar que nadie ha modificado el archivo.

### Dónde se añadiría la firma

En `.github/workflows/release.yml`, dentro de la construcción y **antes** de calcular
`SHA256SUMS.txt` (si no, las huellas no coincidirían con lo publicado):

1. Firmar `dist\control-gestos\control-gestos.exe` justo después de PyInstaller (paso
   `pyinstaller()` de `construir.py`), para que el instalador y el ZIP lleven el `.exe` firmado.
2. Firmar el instalador y su desinstalador: en `instalador.iss`, directiva `SignTool=` (Inno
   Setup firma también el desinstalador) o firmar `control-gestos-setup-<versión>.exe` justo
   después de `instalador()`.
3. Después, `zip_portable()` y `sumas()` como ahora.

La forma más limpia es partir `construir.py` en dos llamadas en el workflow
(`--sin-instalador` y luego el instalador) con los pasos de firma entre medias, o añadir una
opción `--firmar` que llame a `signtool` con las credenciales de los *secrets* del repositorio.
Nunca subas certificados ni contraseñas al repositorio.
