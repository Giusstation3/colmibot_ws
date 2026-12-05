"""
Arbitro de velocidades del COLMIBOT (control manual con prioridad).

Elige entre /cmd_vel_manual (teleop) y /cmd_vel_auto (navegacion) segun
el boton de mando del control y publica el resultado en /cmd_vel.
"""
from geometry_msgs.msg import Twist
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import Joy


class Arbitro(Node):

    def __init__(self):
        super().__init__('arbitro')
        # Indices de botones sin confirmar: revisar con ros2 topic echo /joy
        self.declare_parameter('boton_mando', 9)  # L1, se mantiene
        self.declare_parameter('boton_paro', 1)  # circulo, alterna el paro
        self.declare_parameter('frecuencia', 20.0)  # Hz
        self.declare_parameter('tiempo_limite', 0.5)  # s sin mensajes

        p = self.get_parameter
        self.boton_mando = p('boton_mando').value
        self.boton_paro = p('boton_paro').value
        self.tiempo_limite = p('tiempo_limite').value

        self.pub = self.create_publisher(Twist, '/cmd_vel', 10)
        self.create_subscription(Twist, '/cmd_vel_manual', self.manual_cb, 10)
        self.create_subscription(Twist, '/cmd_vel_auto', self.auto_cb, 10)
        self.create_subscription(Joy, '/joy', self.joy_cb, 10)

        # Ultimo mensaje y hora de llegada de cada fuente
        self.manual = None
        self.auto = None
        self.joy = None
        self.paro = False
        self.paro_ant = False  # para detectar el flanco de subida

        self.timer_ = self.create_timer(1.0 / p('frecuencia').value,
                                        self.publicar)
        self.get_logger().info('Arbitro listo, publicando en /cmd_vel')

    def manual_cb(self, msg):
        self.manual = (msg, self.get_clock().now())

    def auto_cb(self, msg):
        self.auto = (msg, self.get_clock().now())

    def boton(self, msg, idx):
        return 0 <= idx < len(msg.buttons) and msg.buttons[idx] == 1

    def joy_cb(self, msg):
        self.joy = (msg, self.get_clock().now())
        paro = self.boton(msg, self.boton_paro)
        if paro and not self.paro_ant:
            self.paro = not self.paro
            estado = 'activado' if self.paro else 'liberado'
            self.get_logger().info(f'Paro {estado}')
        self.paro_ant = paro

    def reciente(self, fuente):
        # True si la fuente mando algo dentro del tiempo limite
        if fuente is None:
            return False
        edad = (self.get_clock().now() - fuente[1]).nanoseconds / 1e9
        return edad <= self.tiempo_limite

    def publicar(self):
        mando = (self.reciente(self.joy)
                 and self.boton(self.joy[0], self.boton_mando))
        fuente = self.manual if mando else self.auto
        cmd = Twist()  # cero por defecto
        if not self.paro and self.reciente(fuente):
            cmd = fuente[0]
        self.pub.publish(cmd)


def main(args=None):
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
