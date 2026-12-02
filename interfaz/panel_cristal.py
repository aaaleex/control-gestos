"""Compatibilidad: las páginas antiguas usan PanelCristal; ahora es el panel del sistema de
diseño (componentes/panel.Panel), que sigue el tema actual (claro, oscuro, transparencia)."""
from interfaz.componentes.panel import Panel
from interfaz.tema import tokens


class PanelCristal(Panel):
    def __init__(self, *args, radio=None, sombra=True, objectName=None, **kwargs):
        super().__init__(None, tokens.RADIO["panel"] if radio is None else radio, sombra)
        if objectName:
            self.setObjectName(objectName)


def actualizar_paneles():
    """(Compatibilidad) Los paneles se repintan solos con TEMA.aplicar()."""
