"""Ubica al robot en la ruta con su odometria, sin tocar seguir_ruta."""
import csv
import math
import os
import threading
import time

from nav_msgs.msg import Odometry
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import String


class Avance(Node):

    def __init__(self, datos, real=False):
        super().__init__('panel_colmibot')
        self.archivo = os.path.join(datos, 'rutas', 'ronda.csv')
        self.candado = threading.Lock()
        self.fecha = None
        self.ultimo = None  # cuando llego el ultimo odom
        self.reiniciar()
        self.create_subscription(Odometry, '/odom' if real else '/odom_giro',
                                 self.odom_cb, 10)
        if real:  # en simulacion esto se lee de la salida del launch
            self.create_subscription(String, '/maquina_objetivo',
                                     self.orden_cb, 10)
            self.create_subscription(
                String, '/llegada', lambda msg: self.llegar(msg.data), 10)

    def reiniciar(self):
        with self.candado:
            self.i = 0
            self.pose = None
        self.cargar()

    def refrescar(self):
        """Vuelve a leer la ruta si cambio (se esta grabando)."""
        try:
            fecha = os.path.getmtime(self.archivo)
        except OSError:
            fecha = None
        if fecha != self.fecha:
            self.fecha = fecha
            self.cargar()

    def hay_odom(self):
        return self.ultimo is not None and time.monotonic() - self.ultimo < 2

    def orden_cb(self, msg):
        if msg.data.strip().upper() == 'RONDA':
            with self.candado:
                self.i = 0

    def cargar(self):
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
        except (OSError, KeyError, TypeError, ValueError):
            ruta, largos, maquinas = [], [], {}
        with self.candado:
            self.ruta, self.largos, self.maquinas = ruta, largos, maquinas
            self.i = min(self.i, max(len(ruta) - 1, 0))

    def odom_cb(self, msg):
        p = msg.pose.pose.position
        with self.candado:
            self.pose = [p.x, p.y]
            self.ultimo = time.monotonic()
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
                    'pct': pct, 'largo': total,
                    'maquinas': self.maquinas}


def escuchar(nodo):
    try:
        rclpy.spin(nodo)
    except ExternalShutdownException:
        pass
