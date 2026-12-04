"""Perfil por cámara: la zona activa, el espejo y el pellizco dependen de la cámara (la del
portátil no ve lo mismo que una externa). Se guardan por cámara y resolución y se recuperan
al volver a abrirla: así, al pasar al ordenador de sobremesa, cada cámara tiene lo suyo.
"""
CLAVES = ("zona", "espejo", "pellizco_abierto", "pellizco_cerrado", "pellizco_entrar", "pellizco_salir")


def clave(indice, resolucion):
    """«0:1280x720». Sin resolución conocida, solo el índice."""
    if not resolucion:
        return str(indice)
    return f"{indice}:{resolucion[0]}x{resolucion[1]}"


def aplicar(opciones, nombre):
    """Al abrir la cámara: recupera su perfil (True) o lo crea con lo de ahora (False)."""
    perfiles = opciones.setdefault("perfiles_camara", {})
    opciones["perfil_actual"] = nombre
    if nombre in perfiles:
        opciones.update({k: v for k, v in perfiles[nombre].items() if k in CLAVES})
        return True
    guardar(opciones)
    return False


def guardar(opciones):
    """Apunta los ajustes de ahora en el perfil de la cámara abierta."""
    nombre = opciones.get("perfil_actual")
    if nombre:
        opciones.setdefault("perfiles_camara", {})[nombre] = {k: opciones.get(k) for k in CLAVES}
