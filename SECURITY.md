# Seguridad

## Cómo avisar de un fallo de seguridad

**No abras un issue público.** Usa el aviso privado de GitHub:

1. Ve a la pestaña **Security** del repositorio →
   [**Report a vulnerability**](https://github.com/aaaleex/control-gestos/security/advisories/new).
2. Cuenta qué pasa, cómo reproducirlo y qué versión usas (Acerca de, en la app).

Solo lo ve el responsable del proyecto. Respondo en unos **7 días**. Si se confirma, preparo el
arreglo en privado, publico una versión nueva y después el aviso (con tu nombre, si quieres).

Ejemplos de lo que cuenta como fallo de seguridad:

- Un archivo de gestos o de tema importado que consigue ejecutar algo sin que lo confirmes.
- Otro programa que logra que control-gestos haga algo (pulsar teclas, abrir cosas) sin un gesto.
- Que se guarde o se envíe una imagen de la cámara, o cualquier dato tuyo.
- Que el instalador, el `.exe` o una descarga del programa se pueda sustituir por otro.

## Versiones que se mantienen

| Versión | Arreglos de seguridad |
|---|---|
| La última publicada (estable o beta) | Sí |
| Anteriores | No: actualiza a la última |

## Qué hace el programa para protegerte

Resumen (el detalle está en [docs/ESTRUCTURA_Y_SEGURIDAD.md](docs/ESTRUCTURA_Y_SEGURIDAD.md)):

- Todo se procesa en tu PC. **Ninguna imagen de la cámara se guarda ni se envía.**
- Solo se conecta a Internet si tú lo pides: buscar actualizaciones (apagado por defecto) y
  descargar el modelo del recorte de la mano si eliges ese estilo y falta (versión fija y
  huella SHA-256 comprobada).
- Lo que importas (gestos, temas) se valida, llega apagado y, si abre o ejecuta algo, tienes que
  confirmarlo viendo exactamente qué hará.
- Cada versión se construye en GitHub Actions desde el código público, con su
  `SHA256SUMS.txt`, una atestación de procedencia y la lista de componentes (SBOM). Cómo
  comprobarlo: [README, «Instalación paso a paso»](README.md#instalación-paso-a-paso) y
  [CODE_SIGNING_POLICY.md](CODE_SIGNING_POLICY.md).
