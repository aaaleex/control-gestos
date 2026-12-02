"""Modo práctica: te propone un gesto y comprueba si lo haces, sin ejecutar ninguna acción.

Puntos: 10 por acierto, más 5 por cada acierto seguido de la racha (máximo +50).
Fallar (hacer otro gesto) o que se acabe el tiempo rompe la racha.
"""
import random

PUNTOS_BASE = 10
PUNTOS_RACHA = 5
TOPE_RACHA = 50
SEGUNDOS_POR_GESTO = 8.0


class Practica:
    def __init__(self, gestos, azar=None):
        self.gestos = gestos            # lista de la configuración (se lee al elegir)
        self.azar = azar or random.Random()
        self.objetivo = None
        self.puntos = self.racha = self.mejor_racha = 0
        self.aciertos = self.fallos = 0

    def candidatos(self):
        """Se practican los gestos activos (son los que el detector puede reconocer)."""
        return [g for g in self.gestos if g["activo"]]

    def empezar(self):
        self.puntos = self.racha = self.aciertos = self.fallos = 0
        return self.siguiente()

    def siguiente(self):
        """Elige otro gesto (distinto del anterior si hay más de uno)."""
        candidatos = self.candidatos()
        if not candidatos:
            self.objetivo = None
            return None
        anterior = self.objetivo["id"] if self.objetivo else None
        opciones = [g for g in candidatos if g["id"] != anterior] or candidatos
        self.objetivo = self.azar.choice(opciones)
        return self.objetivo

    def gesto_hecho(self, gesto_id):
        """Se ha reconocido un gesto. Devuelve ("acierto"|"fallo", puntos ganados)."""
        if self.objetivo is None:
            return None, 0
        if gesto_id == self.objetivo["id"]:
            ganados = PUNTOS_BASE + min(TOPE_RACHA, PUNTOS_RACHA * self.racha)
            self.racha += 1
            self.mejor_racha = max(self.mejor_racha, self.racha)
            self.puntos += ganados
            self.aciertos += 1
            return "acierto", ganados
        self.racha = 0
        self.fallos += 1
        return "fallo", 0

    def tiempo_agotado(self):
        self.racha = 0
        self.fallos += 1
