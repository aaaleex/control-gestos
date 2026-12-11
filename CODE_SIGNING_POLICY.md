# Code signing policy · Política de firma de código

> **Estado (diciembre de 2026): solicitud a SignPath Foundation pendiente.** Hasta que se
> apruebe, las versiones se publican **sin firmar** y las notas de cada release lo dicen. El
> repositorio ya está preparado: en cuanto existan la configuración y el secreto de SignPath,
> el mismo workflow firma sin más cambios.

Free code signing provided by [SignPath.io](https://about.signpath.io/), certificate by
[SignPath Foundation](https://signpath.org/).
*(Firma de código gratuita de SignPath.io, con certificado de SignPath Foundation; se aplicará
cuando la solicitud se apruebe).*

## Qué se firma

Solo los binarios de este proyecto, construidos a partir de este repositorio:

| Archivo | Qué es |
|---|---|
| `control-gestos.exe` | El programa |
| `control-gestos-setup-<versión>.exe` | El instalador (Inno Setup) |
| `unins000.exe` | El desinstalador (lo genera Inno Setup y va firmado dentro del instalador) |

Las bibliotecas de terceros que acompañan al programa (Python, Qt, MediaPipe, OpenCV…) se
distribuyen tal cual las publican sus autores, sin volver a firmarlas.
El editor que verás en Windows al firmar será **SignPath Foundation**.

## De dónde salen los binarios

- Se construyen **solo** en GitHub Actions, en máquinas de GitHub, con
  [`.github/workflows/release.yml`](.github/workflows/release.yml), al subir un tag `vX.Y.Z`
  a este repositorio. Nunca se firma nada construido en un PC personal.
- Las dependencias se instalan con huellas fijas (`requirements-build.lock`, `--require-hashes`)
  y las acciones de GitHub están fijadas por el SHA de su commit.
- Cada release lleva `SHA256SUMS.txt`, una **atestación de procedencia** (comprobable con
  `gh attestation verify <archivo> --repo aaaleex/control-gestos`) y la lista de componentes (SBOM).
- Configuración de lo que se firma: [`.signpath/artifact-configurations/`](.signpath/artifact-configurations/).

## Quién hace qué

| Papel | Quién |
|---|---|
| Autores (escriben código y lo suben) | [Colaboradores con permiso de escritura](https://github.com/aaaleex/control-gestos/graphs/contributors) |
| Revisores (revisan cada cambio de otras personas antes de mezclarlo) | [@aaaleex](https://github.com/aaaleex) (propietario del repositorio) |
| Aprobadores (aprueban cada solicitud de firma en SignPath) | [@aaaleex](https://github.com/aaaleex) |

Todas las cuentas con permiso de escritura o de aprobación usan **autenticación en dos pasos**
en GitHub y en SignPath. Cada solicitud de firma se aprueba a mano, después de comprobar que
sale de un tag de este repositorio.

## Privacidad

Este programa no transfiere ninguna información a otros sistemas en red salvo que lo pida
expresamente quien lo usa o lo instala.
*(This program will not transfer any information to other networked systems unless
specifically requested by the user or the person installing or operating it.)*

En concreto, solo se conecta si tú lo pides: para **buscar actualizaciones** (apagado por
defecto; descarga `versiones.json` de la web del proyecto, sin enviar ningún dato) y para
**descargar el modelo del recorte de la mano** de Google (solo si eliges ese estilo y no está
instalado). Ninguna imagen de la cámara sale de tu PC. Política completa:
[control-gestos.vercel.app/privacidad.html](https://control-gestos.vercel.app/privacidad.html).

## Reglas al firmar

1. **No se modifica un archivo después de firmarlo** (ni se comprime de nuevo, ni se le cambia
   el icono o la versión): la firma dejaría de valer. Por eso las sumas, el SBOM y las
   atestaciones se calculan **después** de firmar.
2. **Los nombres de archivo no cambian** entre versiones (`control-gestos.exe`,
   `control-gestos-setup-<versión>.exe`): la reputación de SmartScreen se apoya en el editor y
   en el archivo.
3. Cada firma lleva **sello de tiempo**, para que siga siendo válida cuando caduque el certificado.
4. Si una versión firmada resultara comprometida, se avisaría en el repositorio y se pediría a
   SignPath revocar las firmas afectadas.
