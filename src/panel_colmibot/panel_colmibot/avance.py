"""Ubica al robot en la ruta con /odom_giro, sin tocar seguir_ruta."""
import csv
import math
import os
import threading

from nav_msgs.msg import Odometry
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node


class Avance(Node):

    def __init__(self, datos):
        super().__init__('panel_colmibot')
        self.archivo = os.path.join(datos, 'rutas', 'ronda.csv')
        self.candado = threading.Lock()
        self.reiniciar()
        self.create_subscription(Odometry, '/odom_giro', self.odom_cb, 10)

    def reiniciar(self):
        ruta, largos, maquinas = [], [], {}
        try:
            with open(self.archivo) as f:
                for k, fila in enumerate(csv.DictReader(f)):
                    punto = [float(fila['x']), float(fila['y'])]
                    paso = math.dist(ruta[-1], punto) if ruta else 0.0
                    largos.append((largos[-1] if largos else 0.0) + paso)
                    ruta.append(punto)
                    if fila['codigo']:
                        maquinas.setdefault(fila['codigo'], k)
        except (OSError, KeyError, ValueError):
            ruta, largos, maquinas = [], [], {}
        with self.candado:
            self.ruta, self.largos, self.maquinas = ruta, largos, maquinas
            self.i = 0
            self.pose = None

    def odom_cb(self, msg):
        p = msg.pose.pose.position
        with self.candado:
            self.pose = [p.x, p.y]
            # Solo puntos cercanos al actual, para no saltar de tramo
            cerca = range(max(0, self.i - 20),
                          min(len(self.ruta), self.i + 21))
            if cerca:
                self.i = min(cerca, key=lambda k: (
                    math.dist(self.ruta[k], self.pose), -k))

    def llegar(self, codigo):
        with self.candado:
            self.i = self.maquinas.get(codigo, self.i)

    def resumen(self):
        with self.candado:
            total = self.largos[-1] if self.largos else 0.0
            pct = round(100 * self.largos[self.i] / total) if total else 0
            return {'ruta': self.ruta, 'i': self.i, 'pose': self.pose,
                    'pct': pct}


def escuchar(nodo):
    try:
        rclpy.spin(nodo)
    except ExternalShutdownException:
        pass
