"""Estado actual del tema (modo, color, transparencia, animaciones), común a toda la interfaz.

Los componentes lo consultan al pintarse y se registran con `TEMA.registrar(self)`.
`TEMA.aplicar()` vuelve a generar la hoja de estilos y pide a los registrados que se
repinten (y a las ventanas que cambien su fondo de Windows).
En modo "auto" sigue a Windows: si cambias allí entre claro y oscuro, cambia al momento.
"""
import weakref

from interfaz.tema import sistema, tokens

# Valores de la sección "interfaz" de config.json que usa el tema (y su valor por defecto)
PREFERENCIAS = {
    "modo": "auto",                  # "auto" (como Windows), "claro" u "oscuro"
    "paleta": tokens.PALETA_POR_DEFECTO,
    "color_propio": "",              # color principal elegido a mano ("" = el de la paleta)
    "transparencia_reducida": False,
    "animaciones": True,
    "fondo_animado": True,
    "efectos_avanzados": False,
    "fondo_sistema": tokens.FONDO_SISTEMA,   # "acrilico" o "mica"
}


class EstadoTema:
    def __init__(self):
        self.preferencias = dict(PREFERENCIAS)
        self.modo = "claro"            # modo efectivo: "claro" u "oscuro"
        self.paleta = tokens.PALETA_POR_DEFECTO
        self.acento = tokens.paleta(self.paleta)["acento"]
        self.reducida = False          # superficies opacas en lugar de cristal
        self.reducida_por_windows = False
        self.animaciones = True
        self.animaciones_por_windows = True
        self.fondo_animado = True
        self.efectos_avanzados = False
        self.fondo_sistema = tokens.FONDO_SISTEMA
        self.tipo_fondo = "opaco"      # lo que de verdad se usa: "nativo", "clasico" u "opaco"
        self._componentes = weakref.WeakSet()
        self._escuchando = False

    def configurar(self, preferencias):
        """Lee las preferencias (la sección "interfaz" de la configuración) y lo que diga Windows."""
        self.preferencias = {clave: preferencias.get(clave, defecto) for clave, defecto in PREFERENCIAS.items()}
        pref = self.preferencias
        self.modo = sistema.modo_sistema() if pref["modo"] == "auto" else pref["modo"]
        self.paleta = pref["paleta"] if pref["paleta"] in tokens.PALETAS else tokens.PALETA_POR_DEFECTO
        self.acento = (pref["color_propio"] or tokens.paleta(self.paleta)["acento"]).lower()
        self.reducida_por_windows = not sistema.transparencia_sistema()
        self.reducida = bool(pref["transparencia_reducida"]) or self.reducida_por_windows
        self.animaciones_por_windows = not sistema.reducir_animaciones()
        self.animaciones = bool(pref["animaciones"]) and self.animaciones_por_windows
        self.fondo_animado = bool(pref["fondo_animado"]) and self.animaciones and not self.reducida
        self.efectos_avanzados = bool(pref["efectos_avanzados"]) and not self.reducida
        self.fondo_sistema = pref["fondo_sistema"] if pref["fondo_sistema"] in ("acrilico", "mica") else "acrilico"
        self.tipo_fondo = sistema.tipo_fondo(sistema.compilacion(), self.reducida, not self.reducida_por_windows)

    @property
    def c(self):
        """Colores del modo actual."""
        return tokens.colores(self.modo)

    @property
    def acento_texto(self):
        """El color principal, ajustado para leerse como texto (enlaces, etiquetas, lo activo)."""
        return tokens.legible(self.acento, self.modo)

    @property
    def claro(self):
        return self.modo == "claro"

    def duracion(self, nombre):
        """Duración de una animación (0 si las animaciones están desactivadas)."""
        return tokens.DURACION[nombre] if self.animaciones else 0

    def registrar(self, componente):
        """Componentes pintados a mano que deben repintarse al cambiar el tema."""
        self._componentes.add(componente)

    def aplicar(self):
        """Aplica el tema a toda la aplicación (hoja de estilos, fuente y componentes)."""
        from PySide6.QtGui import QFont, QGuiApplication
        from PySide6.QtWidgets import QApplication

        from interfaz.tema import qss

        app = QApplication.instance()
        if app is None:
            return
        fuente = QFont()
        fuente.setFamilies([tokens.FUENTE_TEXTO, tokens.FUENTE_RESPALDO])
        fuente.setPointSizeF(tokens.TAMANO["texto"])
        fuente.setHintingPreference(QFont.PreferNoHinting)  # como en Windows 11: más suave
        app.setFont(fuente)
        app.setStyleSheet(qss.hoja())
        for componente in list(self._componentes):
            if hasattr(componente, "aplicar_tema"):
                componente.aplicar_tema()
            componente.update()
        if not self._escuchando:
            self._escuchando = True
            QGuiApplication.styleHints().colorSchemeChanged.connect(self._windows_cambio)

    def _windows_cambio(self, *_):
        """Windows ha cambiado entre claro y oscuro: seguirle si estamos en "auto"."""
        if self.preferencias["modo"] == "auto":
            antes = self.modo
            self.configurar(self.preferencias)
            if self.modo != antes:
                self.aplicar()


TEMA = EstadoTema()
