"""
Arbitro de velocidades del COLMIBOT (control manual con prioridad).

Elige entre /cmd_vel_manual (teleop) y /cmd_vel_auto (navegacion) segun
el boton de mando del control y publica el resultado en /cmd_vel.
"""
from colmibot_datos.apagado import instalar_ctrl_c
from geometry_msgs.msg import Twist
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import Joy


class Arbitro(Node):

    def __init__(self):
        super().__init__('arbitro')
        # Indices del DualSense, revisados con ros2 topic echo /joy
        self.declare_parameter('boton_mando', 4)  # L1, se mantiene
        self.declare_parameter('boton_paro', 1)  # circulo, alterna el paro
        self.declare_parameter('frecuencia', 20.0)  # Hz
        self.declare_parameter('tiempo_limite', 0.5)  # s sin mensajes
        self.declare_parameter('paro_inicial', False)  # arranca en paro

        p = self.get_parameter
        self.boton_mando = p('boton_mando').value
        self.boton_paro = p('boton_paro').value
        self.tiempo_limite = p('tiempo_limite').value

        self.pub = self.create_publisher(Twist, '/cmd_vel', 10)
        self.create_subscription(Twist, '/cmd_vel_manual', self.manual_cb, 10)
        self.create_subscription(Twist, '/cmd_vel_auto', self.auto_cb, 10)
        self.create_subscription(Joy, '/joy', self.joy_cb, 10)

        # Ultimo mensaje y hora de llegada de cada fuente
        self.manual_msg = None
        self.manual_hora = None
        self.auto_msg = None
        self.auto_hora = None
        self.joy_msg = None
        self.joy_hora = None
        self.paro = p('paro_inicial').value
        self.paro_ant = False  # para detectar el flanco de subida

        self.timer_ = self.create_timer(1.0 / p('frecuencia').value,
                                        self.publicar)
        self.get_logger().info('Arbitro listo, publicando en /cmd_vel')
        if self.paro:
            self.get_logger().info('Arranca en paro: el boton lo libera')

    def manual_cb(self, msg):
        self.manual_msg = msg
        self.manual_hora = self.get_clock().now()

    def auto_cb(self, msg):
        self.auto_msg = msg
        self.auto_hora = self.get_clock().now()

    def boton(self, msg, idx):
        # True si el boton idx existe y esta presionado
        if idx < 0 or idx >= len(msg.buttons):
            return False
        return msg.buttons[idx] == 1

    def joy_cb(self, msg):
        self.joy_msg = msg
        self.joy_hora = self.get_clock().now()
        paro = self.boton(msg, self.boton_paro)
        if paro and not self.paro_ant:
            self.paro = not self.paro
            if self.paro:
                self.get_logger().info('Paro activado')
            else:
                self.get_logger().info('Paro liberado')
        self.paro_ant = paro

    def reciente(self, hora):
        # True si la fuente mando algo dentro del tiempo limite
        if hora is None:
            return False
        diferencia = self.get_clock().now() - hora
        edad = diferencia.nanoseconds / 1e9  # en segundos
        return edad <= self.tiempo_limite

    def publicar(self):
        # El mando cuenta solo si /joy sigue llegando
        mando = False
        if self.reciente(self.joy_hora):
            mando = self.boton(self.joy_msg, self.boton_mando)

        if mando:
            msg = self.manual_msg
            hora = self.manual_hora
        else:
            msg = self.auto_msg
            hora = self.auto_hora

        cmd = Twist()  # cero por defecto
        if not self.paro and self.reciente(hora):
            cmd = msg
        self.pub.publish(cmd)


def main(args=None):
    instalar_ctrl_c()
    rclpy.init(args=args)
    node = Arbitro()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass  # Ctrl+C
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
