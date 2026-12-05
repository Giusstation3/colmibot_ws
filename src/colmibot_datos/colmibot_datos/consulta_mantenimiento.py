"""R7 en la ronda: consulta y actualiza el mantenimiento al escanear

Entradas:
    /codigo_detectado (std_msgs/String), por ejemplo "M-03"
    /codigo_completo  (std_msgs/String), por ejemplo "M-03|20261130"
Salida: mensaje en la terminal y evento MANTENIMIENTO en eventos.log

Uso:
    ros2 run colmibot_datos consulta_mantenimiento
"""
import time
from datetime import datetime

import rclpy
from rclpy.node import Node
from std_msgs.msg import String

from colmibot_datos.mantenimiento import consultar, registrar
from colmibot_datos.registro import registrar_evento


def separar(texto):
    """De "M-03|20261130" devuelve ("M-03", "2026-11-30") o None."""
    partes = texto.strip().upper().split('|')
    if len(partes) != 2 or not partes[0]:
        return None
    if len(partes[1]) != 8 or not partes[1].isdigit():
        return None
    try:
        dia = datetime.strptime(partes[1], '%Y%m%d')
    except ValueError:
        return None
    return partes[0], dia.strftime('%Y-%m-%d')


class ConsultaMantenimiento(Node):

    def __init__(self):
        super().__init__('consulta_mantenimiento')
        self.declare_parameter('topico_codigo', '/codigo_detectado')
        self.declare_parameter('topico_completo', '/codigo_completo')
        self.declare_parameter('intervalo_misma_maquina', 10.0)
        self.ultima_vez = {}
        self.create_subscription(
            String, self.get_parameter('topico_codigo').value, self.codigo_cb, 10)
        self.create_subscription(
            String, self.get_parameter('topico_completo').value,
            self.completo_cb, 10)
        self.get_logger().info('Mantenimiento listo: espera codigos')

    def _repetido(self, clave):
        ahora = time.monotonic()
        espera = self.get_parameter('intervalo_misma_maquina').value
        if ahora - self.ultima_vez.get(clave, -1e9) < espera:
            return True
        self.ultima_vez[clave] = ahora
        return False

    def codigo_cb(self, msg):
        maquina = msg.data.strip().upper()
        if not maquina or self._repetido(maquina):
            return
        fecha, mensaje = consultar(maquina)
        if fecha is None:
            self.get_logger().warn(mensaje)
        else:
            self.get_logger().info(mensaje)
        registrar_evento('MANTENIMIENTO', mensaje)

    def completo_cb(self, msg):
        texto = msg.data.strip().upper()
        if not texto or self._repetido('completo ' + texto):
            return
        datos = separar(texto)
        if datos is None:
            self.get_logger().warn(f'AVISO: codigo con formato invalido "{texto}"')
            return
        ok, mensaje = registrar(*datos)
        if not ok:
            self.get_logger().warn(mensaje)
            return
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
