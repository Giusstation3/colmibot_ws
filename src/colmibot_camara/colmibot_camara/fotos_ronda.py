"""R3: toma la foto de cada maquina detectada durante la ronda y la guarda con guardar_foto.

Entradas: /image_raw (sensor_msgs/Image) y /codigo_detectado (std_msgs/String)
Salida:   foto en ~/colmibot_datos/rondas/<ronda>/AAAA-MM-DD_HH-MM-SS_MAQUINA.jpg
          y un evento FOTO en ~/colmibot_datos/eventos.log

Por defecto solo toma fotos mientras hay una ronda activa (iniciar_ronda / finalizar_ronda)
y toma una sola foto por maquina en cada ronda.
"""
import os
import time

import rclpy
from cv_bridge import CvBridge
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String

from colmibot_datos.apagado import instalar_ctrl_c
from colmibot_datos.registro import carpeta_datos, guardar_foto, registrar_evento


def ronda_activa():
    """Devuelve la carpeta de la ronda en curso, o None si no hay ronda activa."""
    ruta = os.path.join(carpeta_datos(), 'ronda_actual.txt')
    try:
        with open(ruta, encoding='utf-8') as f:
            carpeta = f.read().strip()
    except FileNotFoundError:
        return None
    return carpeta if carpeta and os.path.isdir(carpeta) else None


class FotosRonda(Node):

    def __init__(self):
        super().__init__('fotos_ronda')
        self.declare_parameter('topico_imagen', '/image_raw')
        self.declare_parameter('topico_codigo', '/codigo_detectado')
        self.declare_parameter('solo_durante_ronda', True)
        self.declare_parameter('una_por_maquina', True)
        self.declare_parameter('intervalo_misma_maquina', 10.0)

        self.bridge = CvBridge()
        self.ultima_imagen = None
        self.ultima_foto = {}
        self.ronda = None
        self.fotografiadas = set()

        self.create_subscription(
            Image, self.get_parameter('topico_imagen').value, self.imagen_cb, 10)
        self.create_subscription(
            String, self.get_parameter('topico_codigo').value, self.codigo_cb, 10)
        self.get_logger().info('Fotos listo: espera codigos para tomar fotos')

    def imagen_cb(self, msg):
        self.ultima_imagen = msg

    def codigo_cb(self, msg):
        maquina = msg.data.strip().upper()
        p = self.get_parameter

        ronda = ronda_activa()
        if p('solo_durante_ronda').value and ronda is None:
            self.get_logger().info(f'{maquina} detectada, pero no hay ronda activa: no se toma foto',
                                   throttle_duration_sec=10.0)
            return
        if ronda != self.ronda:
            self.ronda = ronda
            self.fotografiadas = set()
            self.ultima_foto = {}

        if p('una_por_maquina').value and maquina in self.fotografiadas:
            return
        ahora = time.monotonic()
        if ahora - self.ultima_foto.get(maquina, -1e9) < p('intervalo_misma_maquina').value:
            return
        if self.ultima_imagen is None:
            self.get_logger().warn('Todavia no llega ninguna imagen, no hay foto')
            return

        frame = self.bridge.imgmsg_to_cv2(self.ultima_imagen, desired_encoding='bgr8')
        ruta = guardar_foto(frame, maquina)
        registrar_evento('FOTO', f'{maquina} {ruta}')
        self.fotografiadas.add(maquina)
        self.ultima_foto[maquina] = ahora
        self.get_logger().info(f'Foto guardada: {ruta}')


def main(args=None):
    instalar_ctrl_c()
    rclpy.init(args=args)
    nodo = FotosRonda()
    try:
        rclpy.spin(nodo)
    except KeyboardInterrupt:
        pass
    finally:
        nodo.destroy_node()
        rclpy.try_shutdown()
