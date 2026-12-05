"""
Graba la ruta de la ronda mientras el operador maneja el COLMIBOT.

Guarda la pose de /odom cada cierta distancia o giro y marca el punto de
cada maquina cuando llega /codigo_detectado. El resultado queda en
<carpeta_datos>/rutas/<nombre>.csv con columnas x,y,theta,codigo.
"""
import math
import os

from colmibot_datos.registro import carpeta_datos
from nav_msgs.msg import Odometry
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import String


class GrabarRuta(Node):

    def __init__(self):
        super().__init__('grabar_ruta')
        # Valores por defecto sin confirmar: ajustar en pruebas
        self.declare_parameter('nombre', 'ronda')
        self.declare_parameter('distancia_min', 0.10)  # m entre puntos
        self.declare_parameter('angulo_min', 15.0)  # grados entre puntos
        self.declare_parameter('radio_maquina', 0.50)  # m, sigue frente

        p = self.get_parameter
        self.distancia_min = p('distancia_min').value
        self.angulo_min = math.radians(p('angulo_min').value)
        self.radio_maquina = p('radio_maquina').value

        carpeta = os.path.join(carpeta_datos(), 'rutas')
        os.makedirs(carpeta, exist_ok=True)
        self.archivo = os.path.join(carpeta, p('nombre').value + '.csv')

        self.puntos = []  # [x, y, theta, codigo]
        self.pose = None  # ultima pose de /odom
        self.marca = None  # indice de la ultima maquina, si sigue cerca

        self.create_subscription(Odometry, '/odom', self.odom_cb, 10)
        self.create_subscription(String, '/codigo_detectado',
                                 self.codigo_cb, 10)
        self.guardar()
        self.get_logger().info(f'Ruta nueva (se sobrescribe): {self.archivo}')

    def angulo(self, a):
        # Deja el angulo entre -pi y pi
        return math.atan2(math.sin(a), math.cos(a))

    def odom_cb(self, msg):
        pos = msg.pose.pose.position
        q = msg.pose.pose.orientation
        theta = 2.0 * math.atan2(q.z, q.w)  # solo yaw
        self.pose = (pos.x, pos.y, self.angulo(theta))

        # El robot se alejo de la ultima maquina marcada
        if self.marca is not None and self.distancia(
                self.puntos[self.marca]) > self.radio_maquina:
            self.marca = None

        if self.puntos:
            ultimo = self.puntos[-1]
            giro = abs(self.angulo(self.pose[2] - ultimo[2]))
            if (self.distancia(ultimo) <= self.distancia_min
                    and giro <= self.angulo_min):
                return
        x, y, theta = self.pose
        self.puntos.append([x, y, theta, ''])
        self.guardar()

    def codigo_cb(self, msg):
        codigo = msg.data.strip()
        if self.pose is None or not codigo:
            return  # todavia no llega /odom
        codigos = []
        for punto in self.puntos:
            codigos.append(punto[3])
        if codigo in codigos:
            i = codigos.index(codigo)
            if i != self.marca:
                return  # ya marcada y el robot no sigue ahi
            # Sigue frente a la maquina: se queda la pose mas reciente y
            # se quitan los puntos grabados despues de marcarla (quedan i)
            while len(self.puntos) > i:
                self.puntos.pop()
        x, y, theta = self.pose
        self.puntos.append([x, y, theta, codigo])
        self.marca = len(self.puntos) - 1
        self.guardar()
        self.get_logger().info(
            f'Maquina {codigo} en x={x:.3f} y={y:.3f} theta={theta:.3f} '
            f'-> {self.archivo}')

    def distancia(self, punto):
        return math.hypot(self.pose[0] - punto[0], self.pose[1] - punto[1])

    def guardar(self):
        # Se reescribe completo para no perder nada con Ctrl+C
        with open(self.archivo, 'w', encoding='utf-8') as f:
            f.write('x,y,theta,codigo\n')
            for x, y, theta, codigo in self.puntos:
                f.write(f'{x:.3f},{y:.3f},{theta:.4f},{codigo}\n')


def main(args=None):
    rclpy.init(args=args)
    node = GrabarRuta()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass  # Ctrl+C
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
