"""Estadísticas de uso, todo en local (datos/estadisticas.json; nunca sale del PC).

Por gesto: veces usado, fallos y a qué horas. Por día: cuántos gestos.
"Fallo" = deshacer la acción en los 5 s siguientes o fallar un gesto en la práctica.
"""
import json
import time
from pathlib import Path

DIAS_GUARDADOS = 90


class Estadisticas:
    def __init__(self, ruta):
        self.ruta = Path(ruta)
        self.datos = {"gestos": {}, "dias": {}, "practica": {"aciertos": 0, "fallos": 0, "mejor_racha": 0}}
        self.cargar()

    # ---------- Archivo ----------

    def cargar(self):
        try:
            datos = json.loads(self.ruta.read_text(encoding="utf-8"))
            if isinstance(datos, dict):
                for clave in self.datos:
                    if isinstance(datos.get(clave), dict):
                        self.datos[clave].update(datos[clave])
        except (OSError, ValueError):
            pass   # no hay o está roto: se empieza de cero (no es algo que perder grave)

    def guardar(self):
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        temporal = self.ruta.with_suffix(".tmp")
        temporal.write_text(json.dumps(self.datos, ensure_ascii=False), encoding="utf-8")
        temporal.replace(self.ruta)

    def borrar(self):
        self.datos = {"gestos": {}, "dias": {}, "practica": {"aciertos": 0, "fallos": 0, "mejor_racha": 0}}

    # ---------- Registrar ----------

    def _gesto(self, gesto_id, nombre=""):
        g = self.datos["gestos"].setdefault(gesto_id, {"nombre": nombre or gesto_id, "usos": 0, "fallos": 0,
                                                        "horas": [0] * 24})
        if nombre:
            g["nombre"] = nombre
        return g

    def registrar_uso(self, gesto_id, nombre, momento=None):
        momento = time.localtime(momento if momento is not None else time.time())
        g = self._gesto(gesto_id, nombre)
        g["usos"] += 1
        g["horas"][momento.tm_hour] += 1
        dia = time.strftime("%Y-%m-%d", momento)
        self.datos["dias"][dia] = self.datos["dias"].get(dia, 0) + 1
        if len(self.datos["dias"]) > DIAS_GUARDADOS:
            for viejo in sorted(self.datos["dias"])[:-DIAS_GUARDADOS]:
                del self.datos["dias"][viejo]

    def registrar_fallo(self, gesto_id, nombre=""):
        self._gesto(gesto_id, nombre)["fallos"] += 1

    def registrar_practica(self, acierto, racha):
        p = self.datos["practica"]
        p["aciertos" if acierto else "fallos"] += 1
        p["mejor_racha"] = max(p["mejor_racha"], racha)

    # ---------- Consultar ----------

    def mas_usados(self, n=6):
        """[(nombre, usos, fallos)] de más a menos usado."""
        gestos = sorted(self.datos["gestos"].values(), key=lambda g: g["usos"], reverse=True)
        return [(g["nombre"], g["usos"], g["fallos"]) for g in gestos[:n] if g["usos"]]

    def por_hora(self):
        total = [0] * 24
        for g in self.datos["gestos"].values():
            for h, n in enumerate(g["horas"]):
                total[h] += n
        return total

    def total(self):
        return sum(g["usos"] for g in self.datos["gestos"].values())

    def hoy(self, ahora=None):
        return self.datos["dias"].get(time.strftime("%Y-%m-%d", time.localtime(ahora)), 0)

    def ultimos_dias(self, n=14, ahora=None):
        """[(día "dd/mm", usos)] de los últimos n días (incluidos los que no hubo)."""
        ahora = time.time() if ahora is None else ahora
        resultado = []
        for i in range(n - 1, -1, -1):
            dia = time.localtime(ahora - i * 86400)
            resultado.append((time.strftime("%d/%m", dia), self.datos["dias"].get(time.strftime("%Y-%m-%d", dia), 0)))
        return resultado

    def tasa_aciertos(self):
        """Porcentaje (0-1) de usos que no se deshicieron, o None si no hay datos."""
        usos = self.total()
        if not usos:
            return None
        fallos = sum(g["fallos"] for g in self.datos["gestos"].values())
        return max(0.0, 1 - fallos / usos)

    def hora_favorita(self):
        horas = self.por_hora()
        return horas.index(max(horas)) if any(horas) else None
