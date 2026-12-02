"""Perfiles predefinidos para empezar rápido (se eligen en el tutorial).

Aplicar un perfil activa sus gestos (con la acción indicada) y desactiva los demás gestos
predefinidos. Tus gestos propios no se tocan.
"""

PRESETS = {
    "musica": {
        "nombre": "Música", "icono": "music",
        "descripcion": "Volumen con el pulgar, pausa con la V y canciones deslizando la mano.",
        "gestos": {"pulgar_arriba": None, "pulgar_abajo": None, "victoria": None,
                   "deslizar_derecha": None, "deslizar_izquierda": None, "pellizco": None},
    },
    "presentaciones": {
        "nombre": "Presentaciones", "icono": "monitor",
        "descripcion": "Desliza para pasar diapositivas; la V empieza la presentación.",
        "gestos": {"deslizar_derecha": {"tipo": "pulsar_atajo", "valor": "<right>"},
                   "deslizar_izquierda": {"tipo": "pulsar_atajo", "valor": "<left>"},
                   "victoria": {"tipo": "pulsar_atajo", "valor": "<f5>"},
                   "pulgar_abajo": {"tipo": "pulsar_atajo", "valor": "<esc>"}},
    },
    "ventanas": {
        "nombre": "Ventanas", "icono": "app-window",
        "descripcion": "Palma → puño minimiza todo y puño → palma lo devuelve; OK cambia de ventana.",
        "gestos": {"open_palm__closed_fist": None, "closed_fist__open_palm": None, "ok": None,
                   "deslizar_arriba": None, "deslizar_abajo": None},
    },
}


def aplicar(config, clave):
    """Aplica el perfil. Devuelve los nombres de los gestos activados."""
    preset = PRESETS[clave]
    activados = []
    for gesto in config["gestos"]:
        if not gesto.get("predefinido"):
            continue   # los gestos del usuario se quedan como están
        if gesto["id"] in preset["gestos"]:
            accion = preset["gestos"][gesto["id"]]
            if accion is not None:
                gesto["accion"] = dict(accion)
            gesto["activo"] = True
            gesto["revisar"] = False
            activados.append(gesto["nombre"])
        else:
            gesto["activo"] = False
    return activados
