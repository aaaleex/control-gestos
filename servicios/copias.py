"""Copias de seguridad automáticas de la configuración (datos/copias/).

Cada copia es una carpeta con la fecha (AAAAMMDD-HHMMSS) que guarda config.json y las
muestras de los gestos personalizados. Se hace una al arrancar si algo ha cambiado desde la
última, y otra justo antes de restaurar (para poder volver atrás). Se guardan las MAXIMO
más recientes.
"""
import hashlib
import shutil
import time
from pathlib import Path

MAXIMO = 10
ARCHIVOS = ("config.json", "gestos_personalizados.json")


def _huella(carpeta):
    resumen = hashlib.sha256()
    for nombre in ARCHIVOS:
        ruta = Path(carpeta) / nombre
        if ruta.exists():
            resumen.update(nombre.encode())
            resumen.update(ruta.read_bytes())
    return resumen.hexdigest()


class Copias:
    def __init__(self, carpeta_datos, reloj=time.time):
        self.datos = Path(carpeta_datos)
        self.carpeta = self.datos / "copias"
        self.reloj = reloj

    def listar(self):
        """[(nombre, fecha legible, tamaño en KB)] de la más nueva a la más vieja."""
        if not self.carpeta.exists():
            return []
        copias = []
        for c in sorted((c for c in self.carpeta.iterdir() if c.is_dir() and (c / "config.json").exists()),
                        key=lambda c: c.name, reverse=True):
            try:
                fecha = time.strftime("%d/%m/%Y %H:%M", time.strptime(c.name[:15], "%Y%m%d-%H%M%S"))
            except ValueError:
                fecha = c.name
            tamano = sum(f.stat().st_size for f in c.iterdir() if f.is_file()) / 1024
            copias.append((c.name, fecha, round(tamano, 1)))
        return copias

    def crear(self, solo_si_cambia=True):
        """Hace una copia. Devuelve su nombre o None si no hacía falta (nada ha cambiado)."""
        if not (self.datos / "config.json").exists():
            return None
        huella = _huella(self.datos)
        existentes = self.listar()
        if solo_si_cambia and existentes and _huella(self.carpeta / existentes[0][0]) == huella:
            return None
        nombre = time.strftime("%Y%m%d-%H%M%S", time.localtime(self.reloj()))
        destino = self.carpeta / nombre
        n = 2
        while destino.exists():
            destino = self.carpeta / f"{nombre}-{n}"
            n += 1
        destino.mkdir(parents=True)
        for archivo in ARCHIVOS:
            if (self.datos / archivo).exists():
                shutil.copy2(self.datos / archivo, destino / archivo)
        self._recortar()
        return destino.name

    def _recortar(self):
        for nombre, _, _ in self.listar()[MAXIMO:]:
            shutil.rmtree(self.carpeta / nombre, ignore_errors=True)

    def restaurar(self, nombre):
        """Vuelve a una copia (antes guarda otra del estado actual). Devuelve la copia de seguridad hecha."""
        origen = self.carpeta / nombre
        if not (origen / "config.json").exists():
            raise FileNotFoundError(nombre)
        antes = self.crear(solo_si_cambia=False)
        for archivo in ARCHIVOS:
            if (origen / archivo).exists():
                shutil.copy2(origen / archivo, self.datos / archivo)
            elif (self.datos / archivo).exists() and archivo != "config.json":
                (self.datos / archivo).unlink()   # la copia no tenía gestos grabados
        return antes
