"""Ubica al robot en la ruta con su odometria, sin tocar seguir_ruta."""
import csv
import math
import os
import threading
import time

from nav_msgs.msg import Odometry
from rclpy.executors import ExternalShutdownException, SingleThreadedExecutor
from rclpy.node import Node
from sensor_msgs.msg import Joy
from std_msgs.msg import Bool, String

CONTROL = 1.5  # s sin /joy: el control esta desconectado
GRABANDO = 2.0  # s sin /grabando: no se sabe si graba
PARO = 2.0  # s sin /paro: el arbitro no acepta ordenes del panel
PAGINA = 1.0  # s sin consulta de la pagina: deja de latir /panel_vivo
PELIGRO = 60.0  # s que se muestra un aviso de /peligro


class Avance(Node):

    def __init__(self, datos, real=False, context=None):
        # context: el de la simulacion va en otro dominio (ver panel.py)
        super().__init__('panel_colmibot' if real else 'panel_colmibot_sim',
                         context=context)
        self.archivo = os.path.join(datos, 'rutas', 'ronda.csv')
        self.candado = threading.Lock()
        self.fecha = None
        self.ultimo = None  # cuando llego el ultimo odom
        self.grabando = None  # lo avisa grabar_ruta cada 0.5 s
        self.hora_grabando = None
        self.hora_joy = None
        self.paro = None  # lo avisa arbitro cada 0.5 s
        self.hora_paro = None
        self.hora_pagina = None  # ultima consulta de la pagina
        self.en_ronda = None  # lo avisa seguir_ruta cada 0.5 s
        self.hora_ronda = None
        self.peligros = {}  # texto -> hora del ultimo aviso de /peligro
        self.reiniciar()
        self.create_subscription(Odometry, '/odom' if real else '/odom_giro',
                                 self.odom_cb, 10)
        if real:  # en simulacion esto se lee de la salida del launch
            self.create_subscription(String, '/maquina_objetivo',
                                     self.orden_cb, 10)
            self.create_subscription(
                String, '/llegada', lambda msg: self.llegar(msg.data), 10)
            self.create_subscription(Bool, '/grabando', self.grabando_cb, 10)
            self.create_subscription(Joy, '/joy', self.joy_cb, 10)
            self.create_subscription(Bool, '/paro', self.paro_cb, 10)
            self.create_subscription(Bool, '/en_ronda', self.en_ronda_cb, 10)
            # Avisos de decisiones_vision (Gemini), p. ej. "persona P=0.93"
            self.create_subscription(String, '/peligro', self.peligro_cb, 10)
            # Ordenes del panel real
            self.pub_grabar = self.create_publisher(String, '/orden_grabar',
                                                    10)
            self.pub_paro = self.create_publisher(String, '/orden_paro', 10)
            self.pub_orden = self.create_publisher(String,
                                                   '/maquina_objetivo', 10)
            # Hombre muerto: late solo mientras la pagina consulta
            self.pub_vivo = self.create_publisher(Bool, '/panel_vivo', 10)
            self.create_timer(0.2, self.latir)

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

    def grabando_cb(self, msg):
        self.grabando = msg.data
        self.hora_grabando = time.monotonic()

    def joy_cb(self, msg):
        self.hora_joy = time.monotonic()

    def paro_cb(self, msg):
        self.paro = msg.data
        self.hora_paro = time.monotonic()

    def en_ronda_cb(self, msg):
        self.en_ronda = msg.data
        self.hora_ronda = time.monotonic()

    def estado_en_ronda(self):
        """True o False segun /en_ronda; None si seguir_ruta no lo avisa."""
        if not self.reciente(self.hora_ronda, GRABANDO):
            return None
        return self.en_ronda

    def peligro_cb(self, msg):
        texto = msg.data.strip()[:200]
        if texto:
            with self.candado:
                self.peligros[texto] = time.monotonic()

    def estado_peligros(self):
        """Avisos de /peligro del ultimo minuto, el mas nuevo primero."""
        ahora = time.monotonic()
        with self.candado:
            for texto, hora in list(self.peligros.items()):
                if ahora - hora > PELIGRO:
                    del self.peligros[texto]
            lista = sorted(self.peligros.items(), key=lambda x: -x[1])
        return [{'texto': t, 'hace': round(ahora - h)} for t, h in lista]

    def consulta(self):
        """La pagina pidio el estado: sigue abierta."""
        self.hora_pagina = time.monotonic()

    def latir(self):
        if self.reciente(self.hora_pagina, PAGINA):
            self.pub_vivo.publish(Bool(data=True))

    def estado_paro(self):
        """True o False segun /paro; None si arbitro no lo avisa."""
        if not self.reciente(self.hora_paro, PARO):
            return None
        return self.paro

    def publicar(self, pub, texto):
        pub.publish(String(data=texto))

    def reciente(self, hora, limite):
        return hora is not None and time.monotonic() - hora < limite

    def control(self):
        """True si /joy sigue llegando (control conectado)."""
        return self.reciente(self.hora_joy, CONTROL)

    def estado_grabacion(self):
        """True o False segun /grabando; None si grabar_ruta no avisa."""
        if not self.reciente(self.hora_grabando, GRABANDO):
            return None
        return self.grabando

    def ordenar_grabacion(self, orden):
        self.publicar(self.pub_grabar, orden)

    def ordenar_paro(self, orden):
        self.publicar(self.pub_paro, orden)

    def iniciar_ronda(self):
        # Primero la orden y despues se libera el paro
        self.publicar(self.pub_orden, 'RONDA')
        self.publicar(self.pub_paro, 'liberar')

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
    # Ejecutor propio: cada nodo gira en su contexto (dominio)
    ejecutor = SingleThreadedExecutor(context=nodo.context)
    ejecutor.add_node(nodo)
    try:
        ejecutor.spin()
    except ExternalShutdownException:
        pass
