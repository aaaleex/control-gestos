"""Atajos de teclado globales con pynput.

Formato en config.json: "<ctrl>+<alt>+g", "<ctrl>+<shift>+<f5>"...

No usamos keyboard.GlobalHotKeys de pynput porque en Windows, con Ctrl+Alt
pulsadas, la letra llega solo como código de tecla y GlobalHotKeys no la
reconoce. Aquí comparamos directamente por código de tecla (virtual key),
que además no depende de la distribución del teclado.
"""
from pynput import keyboard
from pynput.keyboard import Key

MODIFICADORES = {"ctrl": Key.ctrl, "alt": Key.alt, "shift": Key.shift, "cmd": Key.cmd}


def _codigo_tecla(nombre):
    """'g' -> 71, 'f5' -> código de F5..."""
    if len(nombre) == 1:
        return ord(nombre.upper())  # en Windows, letras y números usan su ASCII en mayúscula
    return Key[nombre].value.vk


def legible(atajo):
    """'<ctrl>+<alt>+g' -> 'Ctrl+Alt+G'"""
    return "+".join(parte.strip().strip("<>").capitalize() for parte in atajo.split("+"))


def interpretar(texto):
    """'<ctrl>+<alt>+g' -> ({Key.ctrl, Key.alt}, 71)"""
    modificadores, codigo = set(), None
    for parte in texto.lower().split("+"):
        nombre = parte.strip().strip("<>")
        if nombre in MODIFICADORES:
            modificadores.add(MODIFICADORES[nombre])
        else:
            codigo = _codigo_tecla(nombre)
    if codigo is None:
        raise ValueError(f"El atajo '{texto}' necesita una tecla además de los modificadores")
    return frozenset(modificadores), codigo


class Atajos:
    def __init__(self, atajos):
        """atajos: {"<ctrl>+<alt>+g": funcion, ...}"""
        self.combinaciones = [(*interpretar(texto), funcion) for texto, funcion in atajos.items()]
        self.modificadores_pulsados = set()
        self.teclas_pulsadas = set()  # para no repetir el atajo al mantener la tecla
        self.escuchador = keyboard.Listener(on_press=self._al_pulsar, on_release=self._al_soltar)

    def _codigo(self, tecla):
        if isinstance(tecla, Key):
            return tecla.value.vk
        return tecla.vk

    def _al_pulsar(self, tecla):
        normalizada = self.escuchador.canonical(tecla)  # ctrl_l / ctrl_r -> ctrl
        if normalizada in MODIFICADORES.values():
            self.modificadores_pulsados.add(normalizada)
            return
        codigo = self._codigo(tecla)
        if codigo in self.teclas_pulsadas:
            return  # repetición automática de una tecla mantenida
        self.teclas_pulsadas.add(codigo)
        for modificadores, objetivo, funcion in self.combinaciones:
            if codigo == objetivo and self.modificadores_pulsados == modificadores:
                funcion()

    def _al_soltar(self, tecla):
        normalizada = self.escuchador.canonical(tecla)
        self.modificadores_pulsados.discard(normalizada)
        self.teclas_pulsadas.discard(self._codigo(tecla))

    def iniciar(self):
        self.escuchador.start()

    def detener(self):
        self.escuchador.stop()
