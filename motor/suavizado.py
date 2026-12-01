"""Suavizado de las poses entre fotogramas.

El modelo y los cálculos de cada fotograma tienen "ruido": una palma clara puede dar
0,9 - 0,4 - 0,9 en tres fotogramas seguidos. Promediando con los anteriores (media
móvil exponencial) un fotograma malo suelto ya no rompe el gesto, a cambio de unas
pocas centésimas de segundo de retraso.
"""

ALFA = 0.45      # peso del fotograma nuevo (1 = sin suavizar); una pose clara cuenta en 2 fotogramas
MINIMO = 0.05    # por debajo de esto, la pose se olvida


class Suavizador:
    def __init__(self, alfa=ALFA):
        self.alfa = alfa
        self.poses = {}

    def reiniciar(self):
        self.poses = {}

    def actualizar(self, poses):
        """poses de este fotograma -> poses suavizadas. Las que no aparecen cuentan como 0."""
        nuevas = {}
        for pose in set(self.poses) | set(poses):
            if pose.startswith("Dedos_"):
                nuevas[pose] = poses.get(pose, 0.0)  # el número de dedos es exacto: sin suavizar
                continue
            valor = self.alfa * poses.get(pose, 0.0) + (1 - self.alfa) * self.poses.get(pose, 0.0)
            if valor >= MINIMO:
                nuevas[pose] = valor
        self.poses = {p: v for p, v in nuevas.items() if v > 0}
        return dict(self.poses)
