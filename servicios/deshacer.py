"""Deshacer la última acción reversible hecha con un gesto.

No cambia acciones.py: para deshacer se ejecuta la acción contraria (bajar el volumen si se
subió, la canción anterior si se pasó a la siguiente...). Las ventanas son especiales: se
recuerda cuál era la ventana activa justo antes, para devolverla a como estaba.

Las repeticiones seguidas se agrupan: si mantener el pulgar subió el volumen 5 veces,
deshacer lo baja 5 veces. Solo se puede deshacer durante un rato (CADUCA segundos).
"""
import time

CADUCA = 60.0          # segundos durante los que se puede deshacer
AGRUPAR = 2.0          # repeticiones de la misma acción a menos de esto se deshacen juntas
FALLO_SI_ANTES_DE = 5.0  # deshacer tan pronto cuenta como "fallo" del gesto (estadísticas)

# Acción -> acción que la deshace
CONTRARIAS = {
    "minimizar_ventanas": "restaurar_ventanas",
    "subir_volumen": "bajar_volumen", "bajar_volumen": "subir_volumen",
    "silenciar": "silenciar", "reproducir_pausar": "reproducir_pausar",
    "siguiente_cancion": "cancion_anterior", "cancion_anterior": "siguiente_cancion",
    "escritorio_siguiente": "escritorio_anterior", "escritorio_anterior": "escritorio_siguiente",
    "pantalla_completa": "pantalla_completa",
    "pestana_siguiente": "pestana_anterior", "pestana_anterior": "pestana_siguiente",
    "cerrar_pestana": "reabrir_pestana", "nueva_pestana": "cerrar_pestana",
    "pagina_atras": "pagina_adelante", "pagina_adelante": "pagina_atras",
    "zoom_mas": "zoom_menos", "zoom_menos": "zoom_mas",
    "pagina_arriba": "pagina_abajo", "pagina_abajo": "pagina_arriba",
    "scroll_arriba": "scroll_abajo", "scroll_abajo": "scroll_arriba",
    "deshacer": "rehacer", "rehacer": "deshacer",
}
# Estas se deshacen devolviendo la ventana que estaba activa a su estado anterior
DE_VENTANA = {"minimizar_ventana_actual", "maximizar_ventana_actual"}


def es_reversible(accion):
    return accion.get("tipo") in CONTRARIAS or accion.get("tipo") in DE_VENTANA


class Ventanas:
    """Lo que hace falta de Windows para las acciones de ventana (se sustituye en las pruebas)."""

    def activa(self):
        import ctypes
        return ctypes.windll.user32.GetForegroundWindow()

    def maximizada(self, ventana):
        import ctypes
        return bool(ctypes.windll.user32.IsZoomed(ventana))

    def poner(self, ventana, estado):
        """estado: "normal" o "maximizada"; la trae al frente."""
        import ctypes
        user32 = ctypes.windll.user32
        user32.ShowWindow(ventana, 3 if estado == "maximizada" else 9)   # SW_MAXIMIZE / SW_RESTORE
        user32.SetForegroundWindow(ventana)


class Deshacer:
    def __init__(self, ejecutar, ventanas=None, reloj=time.monotonic):
        self.ejecutar = ejecutar        # función que ejecuta una acción ({"tipo": ...})
        self.ventanas = ventanas or Ventanas()
        self.reloj = reloj
        self.ultima = None              # {"accion", "veces", "momento", "ventana", "estado", "gesto"}

    def antes_de_ejecutar(self, accion):
        """Llamar justo ANTES de ejecutar la acción de un gesto: recuerda la ventana activa."""
        if accion.get("tipo") in DE_VENTANA:
            try:
                ventana = self.ventanas.activa()
                return {"ventana": ventana, "estado": "maximizada" if self.ventanas.maximizada(ventana) else "normal"}
            except Exception:
                return {}
        return {}

    def registrar(self, accion, gesto_id="", contexto=None, resultado=True):
        """Tras ejecutar la acción de un gesto. Devuelve True si se podrá deshacer."""
        ahora = self.reloj()
        if not resultado or not es_reversible(accion):
            self.ultima = None          # lo último ya no se puede deshacer
            return False
        tipo = accion["tipo"]
        u = self.ultima
        if u and u["accion"]["tipo"] == tipo and tipo in CONTRARIAS and ahora - u["momento"] <= AGRUPAR:
            u["veces"] += 1
            u["momento"] = ahora
            return True
        self.ultima = {"accion": dict(accion), "veces": 1, "momento": ahora, "primera": ahora,
                       "gesto": gesto_id, **(contexto or {})}
        return True

    def disponible(self):
        return self.ultima is not None and self.reloj() - self.ultima["momento"] <= CADUCA

    def descripcion(self):
        if not self.disponible():
            return ""
        u = self.ultima
        veces = f" ({u['veces']} veces)" if u["veces"] > 1 else ""
        return f"{u['accion'].get('nombre') or u['accion']['tipo'].replace('_', ' ')}{veces}"

    def deshacer(self):
        """Deshace lo último. Devuelve (texto del resultado, gesto, fue un fallo rápido) o None."""
        if not self.disponible():
            self.ultima = None
            return None
        u, self.ultima = self.ultima, None
        tipo = u["accion"]["tipo"]
        rapido = self.reloj() - u["primera"] <= FALLO_SI_ANTES_DE
        if tipo in DE_VENTANA:
            if not u.get("ventana"):
                return None
            self.ventanas.poner(u["ventana"], u["estado"])
            return "Ventana devuelta a como estaba", u["gesto"], rapido
        contraria = {"tipo": CONTRARIAS[tipo]}
        texto = None
        for _ in range(u["veces"]):
            texto = self.ejecutar(contraria) or texto
        return texto or "Deshecho", u["gesto"], rapido
