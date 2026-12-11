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

El instalador y `control-gestos.exe` **no llevan firma digital** todavía. No digas en ningún
sitio que está firmado hasta que lo esté. La decisión, las alternativas y los pasos manuales
están en [`docs/ESTRUCTURA_Y_SEGURIDAD.md`](../docs/ESTRUCTURA_Y_SEGURIDAD.md#3-firma-de-código-y-smartscreen);
las reglas, en [`CODE_SIGNING_POLICY.md`](../CODE_SIGNING_POLICY.md).

### Qué está ya preparado

`release.yml` firma con **SignPath** solo si existe la variable de repositorio
`SIGNPATH_ORGANIZATION_ID` (y el secreto `SIGNPATH_API_TOKEN`). Sin ellas, construye como
siempre, sin firmar. Con ellas, `construir.py` trabaja por etapas:

| Etapa | Orden | Qué hace |
|---|---|---|
| 1 | `--solo-programa` | PyInstaller y `--comprobar`. Deja `dist\control-gestos\` |
| 2 | `--preparar-desinstalador build\firma` | Inno Setup deja el desinstalador sin firmar (`uninst-*.e32`) |
| 3 | *(SignPath)* | Firma `control-gestos.exe` y el desinstalador (`.signpath/artifact-configurations/programa.xml`) |
| 4 | `--empaquetar --desinstalador-firmado build\firma` | Instalador (con el desinstalador firmado dentro) y ZIP portable |
| 5 | *(SignPath)* | Firma el instalador (`instalador.xml`) |
| 6 | `--solo-sumas` | `SHA256SUMS.txt`, **siempre lo último** |

`packaging\firma\comprobar_firma.ps1 <archivos>` comprueba que cada archivo tenga firma válida
y sello de tiempo (el workflow la usa tras cada firma).

Si algún día firmas en tu PC con un certificado propio (`signtool` en el PATH):

```powershell
.venv\Scripts\python.exe packaging\construir.py --signtool "signtool sign /fd sha256 /tr http://timestamp.digicert.com /td sha256 /a $f"
```

Inno Setup firma entonces el instalador y el desinstalador; el `.exe` del programa fírmalo antes
(entre `--solo-programa` y `--empaquetar`).

**Regla de oro:** nada se modifica después de firmarlo. Las sumas, el ZIP, el SBOM y las
atestaciones se hacen con los archivos ya firmados. Nunca subas certificados ni contraseñas
al repositorio.
