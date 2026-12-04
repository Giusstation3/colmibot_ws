"""R7 en la ronda: al detectar un codigo muestra el ultimo mantenimiento

Entrada: /codigo_detectado (std_msgs/String), por ejemplo "M-03"
Salida:  mensaje en la terminal y evento MANTENIMIENTO en eventos.log

Uso:
    ros2 run colmibot_datos consulta_mantenimiento
"""
import time

import rclpy
from rclpy.node import Node
from std_msgs.msg import String

from colmibot_datos.mantenimiento import consultar
from colmibot_datos.registro import registrar_evento


class ConsultaMantenimiento(Node):

    def __init__(self):
        super().__init__('consulta_mantenimiento')
        self.declare_parameter('topico_codigo', '/codigo_detectado')
        self.declare_parameter('intervalo_misma_maquina', 10.0)
        self.ultima_consulta = {}
        self.create_subscription(
            String, self.get_parameter('topico_codigo').value, self.codigo_cb, 10)
        self.get_logger().info('Mantenimiento listo: espera codigos')

    def codigo_cb(self, msg):
        maquina = msg.data.strip().upper()
        if not maquina:
            return
        ahora = time.monotonic()
        espera = self.get_parameter('intervalo_misma_maquina').value
        if ahora - self.ultima_consulta.get(maquina, -1e9) < espera:
            return
        self.ultima_consulta[maquina] = ahora
        fecha, mensaje = consultar(maquina)
        if fecha is None:
            self.get_logger().warn(mensaje)
        else:
            self.get_logger().info(mensaje)
        registrar_evento('MANTENIMIENTO', mensaje)


def main(args=None):
    rclpy.init(args=args)
    nodo = ConsultaMantenimiento()
    try:
        rclpy.spin(nodo)
    except KeyboardInterrupt:
        pass
    finally:
        nodo.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
