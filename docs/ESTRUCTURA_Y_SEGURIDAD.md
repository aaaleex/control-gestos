# Estructura, seguridad y firma de control-gestos

Revisión completa del repositorio (diciembre de 2026). Está escrita para quien no ha hecho
nunca una auditoría: cada término se explica la primera vez que sale.

**Cómo leerlo:** el [resumen](#0-resumen-en-un-minuto) dice lo importante; la
[lista de tareas manuales](#9-lo-que-tienes-que-hacer-tú-a-mano-en-orden) es lo único que
tienes que hacer tú. El resto es la explicación, por si quieres entender el porqué.

---

## 0. Resumen en un minuto

- **El programa ya era bastante seguro**: todo en local, sin telemetría, importaciones
  validadas, escrituras atómicas. Se han cerrado **5 huecos reales** (ver §2), el más
  importante: se podía activar un gesto importado que ejecuta algo sin ver qué ejecutaba.
- **No hay secretos en el historial de git** (ni claves, ni tokens, ni rutas con tu usuario).
  Los correos de los commits son los anónimos de GitHub (`…@users.noreply.github.com`).
- **La cadena de construcción ahora es comprobable**: dependencias con huella fija, acciones de
  GitHub fijadas por SHA, permisos mínimos, CodeQL, revisión de dependencias, Dependabot,
  SBOM y atestación de procedencia en cada versión.
- **La firma está preparada pero apagada.** En cuanto SignPath apruebe el proyecto y pongas
  dos valores en GitHub, se firma sola. Hasta entonces nada cambia para quien descarga.
- **Riesgos altos que quedan** (los tienes que resolver tú, §9): la cuenta de GitHub es la
  llave de todo (activa 2FA y protege `main` y los tags), y el programa sigue sin firmar.

---

## 1. Estructura del repositorio

### 1.1 Qué hay en cada carpeta

| Carpeta / archivo | Qué contiene | ¿Va dentro del programa? |
|---|---|---|
| `main.py` | Punto de entrada: arranca la app | Sí |
| `version.py` | La versión, en un solo sitio | Sí |
| `nucleo/` | Configuración, rutas, acciones, arranque de la app | Sí |
| `motor/` | Cámara, MediaPipe, reconocimiento de gestos y manos | Sí |
| `servicios/` | Lógica sin interfaz: estadísticas, copias, actualizaciones, tutorial… | Sí |
| `sistema/` | Todo lo que habla con Windows: atajos, inicio, instancia única, pantallas | Sí |
| `interfaz/` | Ventanas, pantallas, componentes, QML, shaders, tema, idiomas, logo | Sí |
| `lanzadores/` | `.bat` para arrancar desde el código | No |
| `herramientas/` | Scripts de desarrollo: capturas, medidas, galerías | No |
| `scripts/` | Publicar versiones, generar la web en idiomas y `versiones.json` | No |
| `packaging/` | PyInstaller (`.spec`), Inno Setup (`.iss`), icono, construir | No (lo fabrica) |
| `tests/` | Pruebas automáticas (`pytest`) | No |
| `web/` | La web de Vercel (7 idiomas) | No |
| `docs/` | Capturas y documentos como este | No |
| `.github/` | Workflows de GitHub Actions, plantillas, Dependabot | No |
| `.signpath/` | Qué archivos firma SignPath y con qué condiciones | No |

### 1.2 Archivos de configuración (qué es cada uno)

| Archivo | Para qué sirve |
|---|---|
| `requirements.txt` | Paquetes para ejecutar y desarrollar, con versión exacta (`==`) |
| `requirements-build.txt` | Lo que además hace falta para construir (PyInstaller) |
| `requirements-build.lock` | **Nuevo.** Todo lo anterior + dependencias indirectas, cada una con su **huella** SHA-256. GitHub Actions instala con `--require-hashes`: si alguien sustituyera un paquete en PyPI, la instalación falla en vez de meterlo en tu instalador |
| `pyproject.toml` | **Nuevo.** Configuración de `pytest` y de `ruff` (no instala nada) |
| `.editorconfig` | **Nuevo.** Que cualquier editor use UTF-8, 4 espacios y el final de línea correcto |
| `.gitignore` | Lo que git no debe subir: `datos/`, `models/`, `build/`, `dist/`, `.venv/`… Correcto |
| `.gitattributes` | Los `.bat` con fin de línea de Windows (si no, fallan). Correcto |
| `packaging/control-gestos.spec` | Receta de PyInstaller. Sin UPX (bien: UPX dispara antivirus) y con metadatos completos de versión |
| `packaging/instalador.iss` | Receta de Inno Setup. **El `AppId` no se toca nunca** (si cambia, Windows lo trata como otro programa y no actualiza encima) |
| `web/vercel.json` | Cabeceras de seguridad de la web |
| `.github/dependabot.yml` | **Nuevo.** Dependabot propone (con un PR) actualizar paquetes y acciones cada semana |

### 1.3 Documentos estándar de un repositorio

| Documento | Estado |
|---|---|
| `README.md` | Ya estaba, muy completo. Añadido: explicación de SmartScreen y cómo comprobar la descarga |
| `LICENSE` | MIT. Correcto |
| `THIRD_PARTY_NOTICES.md` | **Completado**: faltaban shiboken6, Python, el runtime de Microsoft, dependencias de MediaPipe y Lucide (iconos). Nueva sección «Cómo se cumple la LGPL» (ver abajo) |
| `SECURITY.md` | **Nuevo.** Cómo avisar en privado y qué versiones se arreglan |
| `CONTRIBUTING.md` | **Nuevo.** Cómo preparar el entorno, normas y cómo hacer un PR |
| `CODE_OF_CONDUCT.md` | **Nuevo.** Basado en el Contributor Covenant 2.1 |
| `CODE_SIGNING_POLICY.md` | **Nuevo.** Lo exige SignPath (§3) |
| Plantillas de issues | Ya estaban bien. Añadido: aviso de no publicar fallos de seguridad y enlace al aviso privado |
| Plantilla de PR | **Nueva** (`.github/pull_request_template.md`) |

**LGPL (Qt/PySide6), explicado:** la LGPL permite usar Qt en un programa con otra licencia si
quien lo usa **puede sustituir Qt por otra versión**. Se cumple porque: (1) el programa se
distribuye en carpeta («onedir»), con las DLL de Qt como archivos sueltos que se pueden
cambiar; (2) se incluye el texto de la licencia; (3) el código de control-gestos es público,
así que cualquiera puede reconstruirlo. No hace falta nada más mientras no se use «onefile»
ni se modifique Qt.

### 1.4 Capas: quién depende de quién

La idea de las capas es que las de abajo no sepan nada de las de arriba. Así puedes cambiar
la interfaz sin romper el reconocimiento, y probar cada parte por separado.

```
         interfaz/        (ventanas, lo que ves)
            │
   servicios/   sistema/  (lógica y Windows)
            │
         motor/           (cámara y gestos)
            │
         nucleo/          (configuración, rutas, acciones)
```

Lo que dice el código (contado con un script que lee los `import`):

| Importación | Cuántas | ¿Está bien? |
|---|---|---|
| `interfaz → motor, nucleo, servicios, sistema` | 90 | Sí, la interfaz está arriba |
| `servicios → motor, nucleo` | 9 | Sí |
| `motor → nucleo` | 4 | Sí (`config`, `rutas`, `acciones`) |
| `nucleo → motor` | 3 | Ciclo suave: `nucleo/config.py` y `nucleo/intercambio.py` usan `motor` |
| **`nucleo → interfaz`** | **13** | **No**: `nucleo/aplicacion.py` monta las ventanas, la bandeja y el tema; `nucleo/comprobar.py` comprueba QML e iconos |
| `nucleo → servicios, sistema` | 10 | Solo `nucleo/aplicacion.py` (mismo motivo) |
| `sistema → interfaz` | 1 → **0** | **Arreglado**: `inicio_windows.py` importaba el logo; ahora copia el `.ico` por su ruta |

**Diagnóstico:** el problema es uno solo y tiene nombre: `nucleo/aplicacion.py` no es «núcleo»,
es **el director de orquesta** que conecta todo (ventanas, cámara, bandeja, atajos). Es normal
que importe de todas partes; lo raro es que viva en `nucleo/`.

**Propuesta (no aplicada; es un cambio grande):**

```
control_gestos/          ← un único paquete con nombre propio
  app.py                 ← lo que hoy es nucleo/aplicacion.py y nucleo/comprobar.py
  nucleo/                ← config, rutas, acciones, intercambio (sin Qt de ventanas)
  motor/  servicios/  sistema/  interfaz/
main.py                  ← solo «from control_gestos.app import main»
```

| | |
|---|---|
| **Pros** | Capas limpias y comprobables con una prueba automática; nombres de módulo que no chocan con otros paquetes (`nucleo`, `motor` son genéricos) |
| **Contras** | Cambia cientos de `import`, el `.spec` de PyInstaller, las herramientas y las pruebas; riesgo de romper el instalador; todos los PR abiertos quedan en conflicto |
| **Esfuerzo** | Paso 1 (mover `aplicacion.py` y `comprobar.py` a `app/`): ~2 h. Paso 2 (paquete `control_gestos/`): 1–2 días con pruebas |
| **Recomendación** | Hacer solo el **paso 1** cuando toques esos archivos; el 2, nunca a menos que publiques en PyPI |

### 1.5 Pruebas

515 pruebas, todas en verde, sin cámara. Nuevas en esta revisión:

- `tests/test_logo.py`: el logo genera todos los tamaños, la bandeja tiene sus variantes y el
  acceso directo lleva el AppUserModelID correcto.
- `tests/test_seguridad.py`: esquemas bloqueados, confirmación de gestos importados, límites
  de tamaño, registro sin texto escrito, instancia única solo para tu usuario.
- `tests/test_dependencias.py`: el *lock* coincide con los `requirements` y todo tiene huella.

Partes críticas que ya tenían pruebas: validación de importaciones (`test_intercambio`),
acciones, configuración y migraciones, copias de seguridad, actualizaciones.

### 1.6 Estilo y avisos: `ruff`

`ruff` es un revisor automático de código (muy rápido). Está configurado para avisar de
errores (`F`), estilo básico (`E`, `W`), fallos típicos (`B`) y **problemas de seguridad** (`S`,
las reglas de Bandit). Los avisos que eran falsos positivos llevan un comentario `# noqa:`
con el **motivo**. Se ejecuta en GitHub Actions en cada push y PR:

```powershell
.venv\Scripts\python.exe -m ruff check .
```

### 1.7 ¿Huellas de dependencias con pip-compile o con uv?

| | pip-compile (pip-tools) — **elegido** | uv |
|---|---|---|
| Qué cambia | Un archivo `.lock` más; el resto igual | Otra herramienta nueva, otro flujo |
| Instalación con huellas | `pip install --require-hashes -r requirements-build.lock` | `uv pip sync` |
| Para ti | Lo mismo que ya usas (`pip`) | Más rápido, pero hay que aprenderlo |

Para regenerar el *lock* después de cambiar un `requirements*.txt`:

```powershell
.venv\Scripts\python.exe -m pip install pip-tools
.venv\Scripts\python.exe -m piptools compile --generate-hashes --allow-unsafe --strip-extras -o requirements-build.lock requirements.txt requirements-build.txt
```

---

## 2. Seguridad del programa

### 2.1 Qué se ha revisado y qué se ha encontrado

| # | Qué | Resultado |
|---|---|---|
| 1 | **Acciones** (abrir programas, webs, comandos) | `abrir_web` solo deja `http`/`https` (bien). **Arreglado:** `abrir_programa` aceptaba enlaces tipo `ms-settings:`, `search-ms:` o `file:`, que pueden abrir cosas inesperadas; ahora se bloquean los esquemas peligrosos. `ejecutar_comando` usa `shell=True` **a propósito** (es la función: el usuario escribe un comando); por eso los gestos importados que lo usan exigen revisión |
| 2 | **Importar gestos** | Ya había lista blanca de tipos, límites, «llega apagado» y marca de «revisar». **Arreglado:** el interruptor permitía activar un gesto «por revisar» sin ver qué hacía, y el nombre del gesto podía disimularlo. Ahora sale un diálogo con **los valores reales** de cada paso (por defecto «Cancelar»), y un gesto por revisar no se ejecuta aunque esté activado |
| 3 | **Importar temas** (cristal, esqueleto) | **Arreglado:** sin límite de tamaño; ahora 256 KB |
| 4 | **Descarga de modelos** | El del recorte de la mano: HTTPS, huella SHA-256 fija, escritura atómica (bien). **Arreglado:** sin límite de tamaño (ahora 4× el esperado). En `construir.py` el modelo de gestos se descargaba de «latest» sin huella: ahora versión fija `float16/1` con huella comprobada |
| 5 | **Buscar actualizaciones** | Apagado por defecto, HTTPS, tiempo límite, tamaño máximo, enlace fijo a la web (no ejecuta nada descargado). **Arreglado:** un `versiones.json` malformado podía dar un error |
| 6 | **Instancia única** | Se aceptaban solo mensajes conocidos (bien). **Arreglado:** cualquier usuario del PC podía conectarse al canal; ahora solo el tuyo (`UserAccessOption`) y con tamaño máximo |
| 7 | **Archivos y registro** | Escrituras atómicas (temporal + reemplazo), bien. **Arreglado:** el registro (`control-gestos.log`) guardaba **el texto de «escribir texto» y los comandos**; ahora solo el nombre del gesto, el tipo de acción y si funcionó |
| 8 | **Teclado global (pynput)** | Solo compara códigos de tecla con tus atajos; no guarda ni envía nada. Correcto |
| 9 | **Dependencias** | `pip-audit`: **sin vulnerabilidades conocidas**. Licencias revisadas: todas compatibles con MIT (ver THIRD_PARTY_NOTICES) |

### 2.2 Todas las conexiones a Internet del programa

| Cuándo | A dónde | Qué se envía |
|---|---|---|
| Solo si activas «Avisar de actualizaciones» o pulsas «Buscar ahora» | `https://control-gestos.vercel.app/versiones.json` | Nada más que la petición (como abrir una web) |
| Solo si eliges el estilo «recorte de la mano» y el modelo no está | `https://storage.googleapis.com/mediapipe-models/image_segmenter/…` (versión fija) | Nada más que la petición |
| Cuando pulsas un enlace (web, GitHub, donar) | Lo abre tu navegador | Lo que tu navegador envíe |

No hay más. Ninguna imagen de la cámara sale de la memoria del programa.

### 2.3 Riesgos que se aceptan (bajos)

- `urllib` sigue redirecciones HTTPS: el servidor de origen ya es de confianza y se comprueba
  la huella (modelo) o el formato (versiones).
- El nombre del canal de instancia única es igual para todos los usuarios del PC: si dos
  personas usan el programa a la vez en el mismo PC, la segunda no puede abrirlo. Muy raro.
- `ejecutar_comando` hace exactamente lo que escribe el usuario. Es la función.

---

## 3. Firma de código y SmartScreen

### 3.1 La realidad, sin adornos

- **SmartScreen** es la parte de Windows que avisa con «Windows protegió tu PC». Decide por
  **reputación**: cuántas personas han descargado ese archivo (o archivos de ese mismo editor)
  sin problemas. No significa que haya encontrado un virus.
- **Ningún método quita el aviso al instante.** Ni siquiera un certificado EV, desde 2024.
- **Firmar** hace dos cosas: muestra un editor en vez de «Editor desconocido» y permite que la
  reputación se **acumule entre versiones** (va ligada al certificado, no solo al archivo).
  Sin firma, cada versión nueva empieza de cero.
- **Smart App Control** (Windows 11, activo en algunas instalaciones nuevas) es más estricto:
  bloquea programas sin firma **sin opción de ejecutarlos**. Firmar es la única solución.

### 3.2 Opciones

| Opción | Coste | Editor que verá la gente | Para ti |
|---|---|---|---|
| **SignPath Foundation** — **recomendada** | Gratis | «SignPath Foundation» | Requisitos: licencia OSI (MIT ✓), repo público (✓), compilado en CI (✓), 2FA, esta política publicada (✓). Solo código abierto: una futura versión **Pro** de pago necesitaría otro instalador y otra firma |
| **Microsoft Store** (MSIX) | Gratis para particulares | Microsoft (la Store lo firma) | Sin aviso de SmartScreen. Requiere empaquetar en MSIX (§3.6) |
| **Azure Artifact Signing** | ~10 $/mes | Tu nombre | **Solo particulares de EE. UU. y Canadá**: no te sirve desde España ahora mismo |
| **Certificado OV** (Certum, Sectigo…) | 150–300 $/año (Certum para código abierto, menos) | Tu nombre | Clave en token USB o en la nube; trámite de identidad. EV **no** compensa (ya no da reputación inmediata) |

### 3.3 Qué está preparado en el repositorio

- `release.yml` tiene los pasos de firma marcados con **[firma]**. Solo se ejecutan si existe la
  variable `SIGNPATH_ORGANIZATION_ID`; si no, todo funciona como hasta ahora.
- Se firman: `control-gestos.exe`, el **desinstalador** y el **instalador**. El desinstalador
  es especial: Inno Setup lo genera durante la compilación, así que se hace en dos pasadas
  (la primera lo deja sin firmar en `build/firma/`, SignPath lo firma, y la segunda lo mete
  firmado en el instalador con `SignedUninstallerDir`).
- Qué puede firmar SignPath está acotado en `.signpath/artifact-configurations/`: solo esos
  archivos, y solo si su metadato «nombre de producto» es `control-gestos`.
- Tras cada firma, `packaging/firma/comprobar_firma.ps1` comprueba con
  `Get-AuthenticodeSignature` que la firma es válida **y** lleva sello de tiempo.
- Revisado: sin UPX, metadatos de versión completos en el `.exe`, instalación por usuario sin
  administrador, nada que descargue o ejecute código tras instalar. Correcto.

**Regla de oro:** nada se toca después de firmarlo. Por eso el orden es
programa → firma → instalador → firma → `SHA256SUMS.txt` → SBOM → atestación.
Los nombres de archivo no cambian entre versiones.

### 3.4 ¿Compilar el «bootloader» de PyInstaller?

El *bootloader* es el pequeño `.exe` que PyInstaller pone delante de tu programa. El que trae
PyInstaller ya compilado lo usan miles de programas (también malware), y por eso algunos
antivirus marcan cualquier cosa hecha con él. Compilarlo tú en GitHub Actions lo hace único.

| | |
|---|---|
| Cómo | En `release.yml`, antes de instalar: `set PYINSTALLER_COMPILE_BOOTLOADER=1` y `pip install --no-binary pyinstaller pyinstaller==<versión>` (el runner de Windows ya trae Visual Studio) |
| Pros | Menos falsos positivos de antivirus |
| Contras | +3–5 min por versión; el *lock* tiene que incluir la huella del código fuente de PyInstaller (pip-compile ya la incluye); si falla la compilación, falla la release |
| Recomendación | **Solo si VirusTotal empieza a marcar versiones** (no lo hace ahora). Firmar tiene mucho más efecto |

### 3.5 Cómo se gana reputación (proceso)

1. Publica siempre la versión oficial con los **mismos nombres** de archivo.
2. Cada vez que publiques, sube el instalador a
   [Microsoft Security Intelligence](https://www.microsoft.com/wdsi/filesubmission)
   («Software developer» → «Incorrectly detected as malware/malicious» → describe que es tu
   programa de código abierto). Microsoft puede limpiar la marca en días.
3. Pásalo por [VirusTotal](https://www.virustotal.com/). Si algún antivirus lo marca, cada uno
   tiene su formulario de falso positivo (VirusTotal los enlaza).
4. A la gente le dices lo que ya pone la web: que es SmartScreen, por qué sale, «Más
   información → Ejecutar de todas formas», y cómo comprobar la huella o la atestación.

### 3.6 ¿Microsoft Store (MSIX)? Estudio de viabilidad

MSIX es el formato de paquete de la Store. Un programa de PyInstaller puede ir dentro como
«aplicación de escritorio de plena confianza» (`runFullTrust`).

| Tema | Qué pasa en MSIX | Cambio necesario |
|---|---|---|
| Datos (`%APPDATA%\control-gestos`) | Windows los redirige a una carpeta privada del paquete; el programa no se entera | Ninguno. Ojo: las copias no se ven en la ruta «de siempre» |
| Abrir al iniciar Windows | No se puede crear un acceso en la carpeta Inicio | Usar la extensión `windows.startupTask` del manifiesto y, en el programa, `StartupTask` de WinRT (paquete `winrt-Windows.ApplicationModel`) en vez de `sistema/inicio_windows.py` |
| Instancia única, bandeja, atajos globales (pynput) | Funcionan igual en plena confianza | Ninguno |
| Cámara | Hay que declarar la capacidad `webcam` | Una línea en el manifiesto |
| Actualizaciones | Las hace la Store | Ocultar «Buscar actualizaciones» si se ejecuta como paquete |
| Accesos «Cerrar control-gestos» | No existen en MSIX | Quitar o sustituir por la bandeja |
| PyInstaller | Sin problema en «onedir» | El paquete se crea con `MakeAppx.exe` a partir de `dist\control-gestos` |

**Plan concreto (sin romper el instalador actual):** (1) registrarse gratis en Partner
Center como particular; (2) reservar el nombre; (3) añadir `packaging/msix/AppxManifest.xml`
y un paso opcional `construir.py --msix` que use `MakeAppx`; (4) detectar en el programa si
corre como paquete (`GetCurrentPackageFullName`) para cambiar el inicio automático y las
actualizaciones; (5) subirlo a la Store (ella lo firma). El instalador Inno sigue igual.
**Esfuerzo:** 1–2 días. **Recomendación:** hacerlo **después** de SignPath, como segundo canal.

---

## 4. La web

- **Cabeceras de seguridad** (`web/vercel.json`): ya había CSP, `nosniff`, `Referrer-Policy`,
  `X-Frame-Options` y `Permissions-Policy`. Añadidas: **HSTS** (obliga a HTTPS),
  **COOP** (aísla la ventana de otras webs), `X-Permitted-Cross-Domain-Policies`, y en la CSP
  `object-src 'none'`, `frame-src 'none'` y `upgrade-insecure-requests`. Más permisos denegados
  (USB, serie, Bluetooth, captura de pantalla…).
- **Cámara: se permite solo a la propia web** (`camera=(self)`), no se puede prohibir: la demo
  de la portada usa la webcam en el navegador (MediaPipe JS, todo local).
- La CSP sigue permitiendo `'unsafe-inline'` porque la página tiene scripts dentro del HTML.
  Quitarlo exigiría mover esos scripts a archivos o usar *hashes*: **mejora media**, no urgente
  (la web no tiene formularios ni datos de usuarios).
- El modelo de la demo se cargaba de `…/latest/`; ahora `…/1/` (versión fija).
- Textos nuevos en los 7 idiomas (vía `scripts/generar_idiomas.py`): explicación de
  SmartScreen, comprobación con `gh attestation verify` y enlace a la política de firma.
- La sección de opiniones solo **enlaza** a GitHub: no hay formulario que recoja datos.

---

## 5. GitHub Actions y cadena de suministro

«Cadena de suministro» es todo lo que interviene entre tu código y el `.exe` que descarga la
gente: paquetes de PyPI, acciones de GitHub, la máquina que compila. Si alguien compromete un
eslabón, puede meter algo en tu instalador sin tocar tu código.

| Medida | Qué protege |
|---|---|
| `permissions: {}` arriba y solo lo necesario en cada trabajo | Un paso comprometido no puede hacer más de lo imprescindible |
| Acciones fijadas por **SHA** (con la versión en un comentario) | Si alguien mueve la etiqueta `v4` de una acción a código malicioso, no te afecta |
| `persist-credentials: false` en `checkout` | El token no se queda en disco para otros pasos |
| Instalación con `--require-hashes` | Un paquete sustituido en PyPI no entra |
| Sin `pull_request_target` | Un PR de un desconocido no puede ejecutar código con permisos |
| Release solo con tags `v*` | Nada se publica por un push normal |
| **CodeQL** (`codeql.yml`) | Análisis de seguridad del código Python y de los workflows, semanal y en cada PR |
| **Dependency review** (`dependencias.yml`) | Un PR que añade una dependencia vulnerable o con licencia AGPL/SSPL falla |
| **Dependabot** | Te propone actualizaciones de paquetes y acciones cada semana |
| `pip-audit` en `tests.yml` | Avisa si una dependencia fijada tiene una vulnerabilidad conocida |
| **SBOM** (`.spdx.json` en cada release) | Lista de todo lo que va dentro, para comprobarlo |
| **Atestación de procedencia** | Prueba firmada por GitHub de que el archivo salió de este repo y este workflow. Se comprueba con `gh attestation verify <archivo> --repo aaaleex/control-gestos` |

**No validado aquí:** no he podido ejecutar `actionlint` (validador de workflows) en esta
sesión. Los YAML se leen bien y todas las acciones están fijadas por SHA, pero la primera
ejecución real en GitHub es la prueba definitiva: mira la pestaña **Actions** tras el push.

**Ojo con la protección de ramas:** el trabajo `actualizar-web` de `release.yml` hace `git push`
a `main` con el token de Actions. Si en `main` exiges PR o comprobaciones, ese paso fallará.
Por eso la recomendación de §6 protege `main` sin exigir PR.

---

## 6. Ajustes de GitHub que solo puedes hacer tú

1. **Autenticación en dos pasos (2FA)** — Foto de perfil → *Settings* → *Password and
   authentication* → *Enable two-factor authentication*. Usa una app (Microsoft
   Authenticator, Google Authenticator…) o una llave. **Guarda los códigos de recuperación**.
   SignPath lo exige.
2. **Proteger `main`** — Repositorio → *Settings* → *Rules* → *Rulesets* → *New branch
   ruleset*. Nombre «main», *Enforcement: Active*, *Target branches → Include default branch*.
   Marca **Restrict deletions** y **Block force pushes**. (No marques «Require a pull request»
   mientras el trabajo `actualizar-web` empuje a `main`.)
3. **Proteger los tags de versión** — *New tag ruleset*, nombre «versiones», *Include by
   pattern* `v*`. Marca **Restrict deletions**, **Restrict updates** y **Block force pushes**.
   Así nadie puede mover una versión publicada a otro código.
4. **Escaneo de secretos** — *Settings* → *Security* → *Advanced Security* → activa
   **Secret Protection** (gratis en repos públicos) y **Push protection** (bloquea un push
   que contenga una clave).
5. **Avisos privados de vulnerabilidades** — **ya activado** en esta revisión. Compruébalo en
   *Settings* → *Advanced Security* → *Private vulnerability reporting*.
6. **Dependabot** — en la misma página, activa **Dependabot alerts** y **Dependabot security
   updates**.
7. **Permisos por defecto de Actions** — *Settings* → *Actions* → *General* → *Workflow
   permissions*: **Read repository contents** (los workflows ya piden lo que necesitan).

---

## 7. Historial de git

Revisados los 87 commits de todas las ramas, buscando: tokens de GitHub, claves de AWS,
Google y OpenAI, claves privadas, contraseñas en el código, rutas con nombres de usuario y
correos.

- **Nada encontrado.** Los únicos correos son los anónimos de GitHub y los de autores de
  bibliotecas (dentro de archivos de terceros).
- En los primeros commits se subió un `config.json`: es la configuración **por defecto** de la
  versión 1, sin datos personales. No hace falta reescribir el historial.

---

## 8. Recomendaciones, por prioridad

| Prioridad | Qué | Riesgo si no se hace |
|---|---|---|
| **Alto** | Activar 2FA en GitHub | Quien robe tu contraseña puede publicar un instalador malicioso con tu nombre |
| **Alto** | Proteger `main` y los tags `v*` (§6) | Un error o un acceso robado puede borrar o reescribir versiones publicadas |
| **Alto** | Pedir SignPath y firmar | Smart App Control bloquea el programa sin opción, y cada versión empieza sin reputación |
| Medio | Activar secret scanning + push protection | Un token subido por error quedaría público |
| Medio | Enviar cada versión a Microsoft Security Intelligence | El aviso de SmartScreen dura más |
| Medio | Mover `nucleo/aplicacion.py` a `app/` (§1.4, paso 1) | Las capas siguen mezcladas y cuesta más probar el núcleo |
| Medio | Quitar `'unsafe-inline'` de la CSP de la web | Si algún día la web carga contenido externo, sería más fácil inyectar scripts |
| Bajo | Microsoft Store (MSIX) | Ninguno: es un canal más |
| Bajo | Compilar el bootloader de PyInstaller | Algún antivirus puede marcarlo por parecido con otros programas |
| Bajo | Nombre del canal de instancia única por usuario | Dos usuarios a la vez en el mismo PC: el segundo no puede abrirlo |

---

## 9. Lo que tienes que hacer tú a mano (en orden)

1. **Activa 2FA** en GitHub — <https://github.com/settings/security>
2. **Protege `main` y los tags `v*`** (§6, pasos 2 y 3) —
   <https://github.com/aaaleex/control-gestos/settings/rules>
3. **Activa secret scanning, push protection y Dependabot** (§6, pasos 4 y 6) —
   <https://github.com/aaaleex/control-gestos/settings/security_analysis>
4. **Pon los permisos de Actions en «solo lectura»** (§6, paso 7) —
   <https://github.com/aaaleex/control-gestos/settings/actions>
5. **Sube los commits** (`git push`) y mira que **Tests**, **CodeQL** y **Revisión de
   dependencias** salgan en verde en la pestaña *Actions*.
6. **Pide SignPath Foundation** — <https://signpath.org/apply>. Te pedirán el repositorio y
   la página de política: `https://github.com/aaaleex/control-gestos/blob/main/CODE_SIGNING_POLICY.md`.
7. Cuando te aprueben, en SignPath: crea el proyecto con *slug* `control-gestos`, las dos
   configuraciones de artefacto `programa` e `instalador` (copia el contenido de
   `.signpath/artifact-configurations/`), la política de firma `release-signing` (con
   aprobación manual) y el conector de GitHub. Instrucciones:
   <https://docs.signpath.io/trusted-build-systems/github>
8. En GitHub → *Settings* → *Secrets and variables* → *Actions*:
   - **Secreto** `SIGNPATH_API_TOKEN` (el token de SignPath; nunca en el código).
   - **Variable** `SIGNPATH_ORGANIZATION_ID` (el ID de tu organización en SignPath).
   Si en SignPath usaste otros nombres (*slugs*) para el proyecto o la política, añade
   también las variables `SIGNPATH_PROJECT_SLUG` y `SIGNPATH_POLICY_SLUG`.
9. **Publica una versión de prueba** (por ejemplo `2.0.0-beta.2`) y comprueba en la release
   que el instalador tiene firma: clic derecho → *Propiedades* → *Firmas digitales*.
10. Quita el aviso «Estado: solicitud pendiente» de `CODE_SIGNING_POLICY.md` y cambia los
    textos de «todavía no está firmado» en la web y el README.
11. **Con cada versión**: súbela a <https://www.microsoft.com/wdsi/filesubmission> y a
    <https://www.virustotal.com/>.
12. (Opcional, más adelante) Microsoft Store: registro gratuito en
    <https://storedeveloper.microsoft.com/> y plan de §3.6.
