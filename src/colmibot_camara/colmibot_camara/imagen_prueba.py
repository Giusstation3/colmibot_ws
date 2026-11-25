"""Prueba sin camara: publica una imagen de archivo en /image_raw como si fuera la camara.

Cambiar de imagen sin detener el nodo:
    ros2 param set /imagen_prueba ruta ~/colmibot_datos/codigos/M-02.png
"""
import os

import cv2
import rclpy
from cv_bridge import CvBridge
from rclpy.node import Node
from sensor_msgs.msg import Image


class ImagenPrueba(Node):

    def __init__(self):
        super().__init__('imagen_prueba')
        self.declare_parameter(
            'ruta', os.path.expanduser('~/colmibot_datos/codigos/M-01.png'))
        self.declare_parameter('topico_imagen', '/image_raw')
        self.declare_parameter('frecuencia', 5.0)

        self.bridge = CvBridge()
        self.ruta_actual = None
        self.imagen = None
        self.pub = self.create_publisher(
            Image, self.get_parameter('topico_imagen').value, 10)
        self.create_timer(1.0 / self.get_parameter('frecuencia').value, self.publicar)

    def publicar(self):
        ruta = os.path.expanduser(self.get_parameter('ruta').value)
        if ruta != self.ruta_actual:
            self.ruta_actual = ruta
            self.imagen = cv2.imread(ruta)
            if self.imagen is None:
                self.get_logger().error(f'No se pudo abrir la imagen {ruta}')
            else:
                self.get_logger().info(f'Publicando {ruta}')
        if self.imagen is not None:
            msg = self.bridge.cv2_to_imgmsg(self.imagen, encoding='bgr8')
            msg.header.stamp = self.get_clock().now().to_msg()
            msg.header.frame_id = 'camara'
            self.pub.publish(msg)


def main(args=None):
    rclpy.init(args=args)
    nodo = ImagenPrueba()
    try:
        rclpy.spin(nodo)
    except KeyboardInterrupt:
        pass
    finally:
        nodo.destroy_node()
        rclpy.try_shutdown()
