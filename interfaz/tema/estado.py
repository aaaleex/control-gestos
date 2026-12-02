"""Estado actual del tema (modo, color, transparencia, animaciones), común a toda la interfaz.

Los componentes lo consultan al pintarse. Cuando cambia, la aplicación vuelve a generar la
hoja de estilos y pide repintar los componentes registrados.
"""
import weakref

from interfaz.tema import sistema, tokens


class EstadoTema:
    def __init__(self):
        self.modo = "claro"            # modo efectivo: "claro" u "oscuro"
        self.acento = tokens.paleta(tokens.PALETA_POR_DEFECTO)["acento"]
        self.paleta = tokens.PALETA_POR_DEFECTO
        self.reducida = False          # transparencia reducida: superficies opacas
        self.animaciones = True        # False si Windows pide reducir animaciones
        self.fondo_animado = True
        self.efectos_avanzados = False
        self._componentes = weakref.WeakSet()

    def configurar(self, interfaz):
        """Lee la sección "interfaz" de la configuración (y lo que diga Windows)."""
        modo = interfaz.get("modo", "auto")
        self.modo = sistema.modo_sistema() if modo == "auto" else modo
        self.acento = interfaz.get("color") or tokens.paleta(interfaz.get("paleta"))["acento"]
        self.paleta = interfaz.get("paleta", tokens.PALETA_POR_DEFECTO)
        self.reducida = interfaz.get("transparencia_reducida", False) or not sistema.transparencia_sistema()
        self.animaciones = interfaz.get("animaciones", True) and not sistema.reducir_animaciones()
        self.fondo_animado = interfaz.get("fondo_animado", True) and self.animaciones and not self.reducida
        self.efectos_avanzados = interfaz.get("efectos_avanzados", False)

    @property
    def c(self):
        """Colores del modo actual."""
        return tokens.colores(self.modo)

    def duracion(self, nombre):
        """Duración de una animación (0 si las animaciones están desactivadas)."""
        return tokens.DURACION[nombre] if self.animaciones else 0

    def registrar(self, componente):
        """Componentes pintados a mano que deben repintarse al cambiar el tema."""
        self._componentes.add(componente)

    def repintar(self):
        for componente in list(self._componentes):
            if hasattr(componente, "aplicar_tema"):
                componente.aplicar_tema()
            componente.update()


TEMA = EstadoTema()
