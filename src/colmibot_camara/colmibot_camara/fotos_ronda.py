"""R3: toma una foto cada vez que se detecta una maquina y la guarda con guardar_foto.

Entradas: /image_raw (sensor_msgs/Image) y /codigo_detectado (std_msgs/String)
Salida:   foto en ~/colmibot_datos/rondas/<ronda>/AAAA-MM-DD_HH-MM-SS_MAQUINA.jpg
          y un evento FOTO en ~/colmibot_datos/eventos.log
"""
import time

import rclpy
from cv_bridge import CvBridge
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String

from colmibot_datos.registro import guardar_foto, registrar_evento


class FotosRonda(Node):

    def __init__(self):
        super().__init__('fotos_ronda')
        self.declare_parameter('topico_imagen', '/image_raw')
        self.declare_parameter('topico_codigo', '/codigo_detectado')
        self.declare_parameter('intervalo_misma_maquina', 10.0)

        self.bridge = CvBridge()
        self.ultima_imagen = None
        self.ultima_foto = {}

        self.create_subscription(
            Image, self.get_parameter('topico_imagen').value, self.imagen_cb, 10)
        self.create_subscription(
            String, self.get_parameter('topico_codigo').value, self.codigo_cb, 10)
        self.get_logger().info('Fotos listo: espera codigos para tomar fotos')

    def imagen_cb(self, msg):
        self.ultima_imagen = msg

    def codigo_cb(self, msg):
        maquina = msg.data.strip().upper()
        if self.ultima_imagen is None:
            self.get_logger().warn('Todavia no llega ninguna imagen, no hay foto')
            return
        ahora = time.monotonic()
        espera = self.get_parameter('intervalo_misma_maquina').value
        if ahora - self.ultima_foto.get(maquina, -1e9) < espera:
            return
        self.ultima_foto[maquina] = ahora
        frame = self.bridge.imgmsg_to_cv2(self.ultima_imagen, desired_encoding='bgr8')
        ruta = guardar_foto(frame, maquina)
        registrar_evento('FOTO', f'{maquina} {ruta}')
        self.get_logger().info(f'Foto guardada: {ruta}')


def main(args=None):
    rclpy.init(args=args)
    nodo = FotosRonda()
    try:
        rclpy.spin(nodo)
    except KeyboardInterrupt:
        pass
    finally:
        nodo.destroy_node()
        rclpy.try_shutdown()
