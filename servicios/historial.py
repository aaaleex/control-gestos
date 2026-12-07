"""Historial reciente de Inicio (sin Qt): si la misma acción se ejecuta varias veces seguidas,
es una sola fila con un contador (×2, ×3…) y la hora de la última vez."""

MAXIMO = 200


def anadir(entradas, hora, gesto, resultado, icono="zap", correcto=True, maximo=MAXIMO):
    """Apunta una ejecución al principio de `entradas` (la más nueva primero).
    Devuelve True si es una fila nueva y False si se ha sumado a la de arriba."""
    if entradas:
        primera = entradas[0]
        if (primera["gesto"], primera["resultado"], primera["icono"], primera["correcto"]) == (
                gesto, resultado, icono, correcto):
            primera["veces"] += 1
            primera["hora"] = hora
            return False
    entradas.insert(0, {"hora": hora, "gesto": gesto, "resultado": resultado, "icono": icono,
                        "correcto": correcto, "veces": 1})
    del entradas[maximo:]
    return True


def contador(veces):
    """Texto del contador de una fila ("" si solo ha sido una vez)."""
    return f"×{veces}" if veces > 1 else ""
