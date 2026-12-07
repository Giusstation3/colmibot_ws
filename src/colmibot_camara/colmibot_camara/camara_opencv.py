"""Lee la camara con OpenCV y publica cada imagen en /image_raw (sensor_msgs/Image).

Se usa en lugar de v4l2_camera, que se cerraba con la C920 en la maquina virtual.
"""
from colmibot_datos.apagado import instalar_ctrl_c
import cv2
import rclpy
from cv_bridge import CvBridge
from rclpy.node import Node
from sensor_msgs.msg import Image


class CamaraOpenCV(Node):

    def __init__(self):
        super().__init__('camara')
        self.declare_parameter('dispositivo', '/dev/video0')
        self.declare_parameter('ancho', 640)
        self.declare_parameter('alto', 480)
        self.declare_parameter('fps', 15.0)
        self.declare_parameter('topico_imagen', '/image_raw')

        dispositivo = str(self.get_parameter('dispositivo').value)
        fuente = int(dispositivo) if dispositivo.isdigit() else dispositivo
        self.cap = cv2.VideoCapture(fuente, cv2.CAP_V4L2)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.get_parameter('ancho').value)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.get_parameter('alto').value)
        if not self.cap.isOpened():
            self.get_logger().error(f'No se pudo abrir la camara {dispositivo}')
        else:
            self.get_logger().info(f'Camara abierta: {dispositivo}')

        self.bridge = CvBridge()
        self.pub = self.create_publisher(
            Image, self.get_parameter('topico_imagen').value, 10)
        self.create_timer(1.0 / self.get_parameter('fps').value, self.publicar)

    def publicar(self):
        ok, frame = self.cap.read()
        if not ok:
            self.get_logger().warn('No llego imagen de la camara',
                                   throttle_duration_sec=5.0)
            return
        msg = self.bridge.cv2_to_imgmsg(frame, encoding='bgr8')
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = 'camara'
        self.pub.publish(msg)

    def destroy_node(self):
        self.cap.release()
        super().destroy_node()


def main(args=None):
    instalar_ctrl_c()
    rclpy.init(args=args)
    nodo = CamaraOpenCV()
    try:
        rclpy.spin(nodo)
    except KeyboardInterrupt:
        pass
    finally:
        nodo.destroy_node()
        rclpy.try_shutdown()
