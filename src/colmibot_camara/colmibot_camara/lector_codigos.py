"""R5: lee codigos de barras (Code128) de la camara y publica el codigo de la maquina.

Entrada:  /image_raw         (sensor_msgs/Image)
Salidas:  /codigo_detectado  (std_msgs/String), solo la maquina, por ejemplo "M-03"
          /codigo_completo   (std_msgs/String), texto con fecha, por ejemplo "M-03|20261125"
Los codigos sin fecha ("M-03") solo se publican en /codigo_detectado.
"""
import time

import cv2
import rclpy
from cv_bridge import CvBridge
from pyzbar.pyzbar import ZBarSymbol, decode
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String

from colmibot_datos.apagado import instalar_ctrl_c
from colmibot_datos.maquinas import cargar_maquinas


class LectorCodigos(Node):

    def __init__(self):
        super().__init__('lector_codigos')
        self.declare_parameter('topico_imagen', '/image_raw')
        self.declare_parameter('topico_codigo', '/codigo_detectado')
        self.declare_parameter('topico_completo', '/codigo_completo')
        self.declare_parameter('intervalo_repeticion', 2.0)
        self.declare_parameter('solo_maquinas_conocidas', True)

        self.bridge = CvBridge()
        self.maquinas = cargar_maquinas()
        self.ultima_vez = {}

        self.pub = self.create_publisher(
            String, self.get_parameter('topico_codigo').value, 10)
        self.pub_completo = self.create_publisher(
            String, self.get_parameter('topico_completo').value, 10)
        self.create_subscription(
            Image, self.get_parameter('topico_imagen').value, self.imagen_cb, 10)
        self.get_logger().info(
            'Lector listo. Maquinas conocidas: ' + ', '.join(self.maquinas))

    def imagen_cb(self, msg):
        frame = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
        gris = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        for resultado in decode(gris, symbols=[ZBarSymbol.CODE128]):
            codigo = resultado.data.decode('utf-8').strip().upper()
            maquina, separador, _ = codigo.partition('|')
            maquina = maquina.strip()
            if (self.get_parameter('solo_maquinas_conocidas').value
                    and maquina not in self.maquinas):
                self.get_logger().warn(
                    f'Codigo {codigo} no esta en maquinas.csv, se ignora',
                    throttle_duration_sec=5.0)
                continue
            ahora = time.monotonic()
            espera = self.get_parameter('intervalo_repeticion').value
            if ahora - self.ultima_vez.get(codigo, -1e9) < espera:
                continue
            self.ultima_vez[codigo] = ahora
            if separador:
                self.pub_completo.publish(String(data=codigo))
            self.pub.publish(String(data=maquina))
            self.get_logger().info(f'Codigo detectado: {codigo}')


def main(args=None):
    instalar_ctrl_c()
    rclpy.init(args=args)
    nodo = LectorCodigos()
    try:
        rclpy.spin(nodo)
    except KeyboardInterrupt:
        pass
    finally:
        nodo.destroy_node()
        rclpy.try_shutdown()
