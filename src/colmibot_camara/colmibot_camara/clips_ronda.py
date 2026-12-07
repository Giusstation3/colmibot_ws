"""R6: graba un clip de video al llegar a cada maquina.

Entradas: /image_raw (sensor_msgs/Image) y /llegada (std_msgs/String, codigo de la maquina)
Salida:   clip AAAA-MM-DD_HH-MM-SS_MAQUINA.mp4 en la carpeta de la ronda (junto a las fotos)
          y un evento CLIP en eventos.log

El clip dura duracion_s segundos (10 por defecto, lo que espera el robot en cada maquina).
Solo graba mientras hay una ronda activa y un clip a la vez. Los cuadros se guardan en
memoria y se escriben al terminar; los cuadros por segundo del archivo se calculan con los
que llegaron de verdad, asi el clip dura lo mismo que la espera aunque la simulacion
vaya lenta.
"""
from datetime import datetime
import os
import time

from colmibot_camara.fotos_ronda import ronda_activa
from colmibot_datos.apagado import instalar_ctrl_c
from colmibot_datos.registro import registrar_evento
import cv2
from cv_bridge import CvBridge
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String


def ruta_clip(carpeta, inicio, maquina):
    """Devuelve la ruta AAAA-MM-DD_HH-MM-SS_MAQUINA.mp4 dentro de la carpeta."""
    nombre = inicio.strftime('%Y-%m-%d_%H-%M-%S') + f'_{maquina}'
    ruta = os.path.join(carpeta, nombre + '.mp4')
    n = 2
    while os.path.exists(ruta):  # misma maquina en el mismo segundo
        ruta = os.path.join(carpeta, f'{nombre}_{n}.mp4')
        n += 1
    return ruta


def escribir_clip(cuadros, fps, ruta):
    """Escribe los cuadros (imagenes BGR de OpenCV) como mp4. Devuelve True si se pudo."""
    alto, ancho = cuadros[0].shape[:2]
    for codec in ('avc1', 'mp4v'):
        salida = cv2.VideoWriter(ruta, cv2.VideoWriter_fourcc(*codec), fps, (ancho, alto))
        if salida.isOpened():
            for cuadro in cuadros:
                salida.write(cuadro)
            salida.release()
            return True
        salida.release()
    return False


class ClipsRonda(Node):

    def __init__(self):
        super().__init__('clips_ronda')
        self.declare_parameter('topico_imagen', '/image_raw')
        self.declare_parameter('topico_llegada', '/llegada')
        self.declare_parameter('duracion_s', 10.0)
        self.declare_parameter('max_cuadros', 600)

        self.bridge = CvBridge()
        self.clip = None  # clip en curso: maquina, carpeta, inicio, t0, cuadros

        self.create_subscription(
            Image, self.get_parameter('topico_imagen').value, self.imagen_cb, 10)
        self.create_subscription(
            String, self.get_parameter('topico_llegada').value, self.llegada_cb, 10)
        self.create_timer(0.25, self.revisar_fin)
        self.get_logger().info('Clips listo: graba un clip al llegar a cada maquina')

    def llegada_cb(self, msg):
        maquina = msg.data.strip().upper()
        carpeta = ronda_activa()
        if carpeta is None:
            self.get_logger().info(f'Llegada a {maquina} sin ronda activa: no se graba clip')
            return
        if self.clip is not None:
            self.get_logger().warn(
                f'Llegada a {maquina}, pero aun se graba el clip de '
                f'{self.clip["maquina"]}: no se graba otro')
            return
        self.clip = {'maquina': maquina, 'carpeta': carpeta, 'inicio': datetime.now(),
                     't0': time.monotonic(), 'cuadros': []}
        self.get_logger().info(f'Grabando clip de {maquina}')

    def imagen_cb(self, msg):
        if self.clip is None:
            return
        if len(self.clip['cuadros']) >= self.get_parameter('max_cuadros').value:
            return
        self.clip['cuadros'].append(self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8'))

    def revisar_fin(self):
        if self.clip is None:
            return
        transcurrido = time.monotonic() - self.clip['t0']
        if transcurrido < self.get_parameter('duracion_s').value:
            return
        clip, self.clip = self.clip, None
        maquina, cuadros = clip['maquina'], clip['cuadros']
        if len(cuadros) < 2:
            self.get_logger().warn(f'{maquina}: llegaron {len(cuadros)} imagenes, no hay clip')
            return
        fps = min(max(len(cuadros) / transcurrido, 1.0), 30.0)
        ruta = ruta_clip(clip['carpeta'], clip['inicio'], maquina)
        try:
            ok = escribir_clip(cuadros, fps, ruta)
        except cv2.error as e:
            self.get_logger().error(f'{maquina}: error de OpenCV al escribir el clip: {e}')
            return
        if not ok:
            self.get_logger().error(f'{maquina}: no se pudo abrir el escritor de mp4 en {ruta}')
            return
        registrar_evento('CLIP', f'{maquina} {ruta}')
        self.get_logger().info(
            f'Clip guardado: {ruta} ({len(cuadros)} cuadros, {fps:.1f} cuadros por segundo)')


def main(args=None):
    instalar_ctrl_c()
    rclpy.init(args=args)
    nodo = ClipsRonda()
    try:
        rclpy.spin(nodo)
    except KeyboardInterrupt:
        pass
    finally:
        nodo.destroy_node()
        rclpy.try_shutdown()
