"""
Odometria con giroscopio.

El angulo sale de integrar la velocidad de giro (eje z) de /imu/data_raw
y la distancia sale de las ruedas (/odom): cada avance de /odom se coloca
sobre el rumbo del giroscopio. Publica /odom_giro con el formato de /odom.
"""
import math

from colmibot_datos.apagado import en_cierre, instalar_ctrl_c
from nav_msgs.msg import Odometry
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import Imu


class OdometriaGiro(Node):
    def __init__(self):
        super().__init__('odometria_giro')
        self.declare_parameter('signo_giro', 1.0)  # -1 si el eje va al reves
        self.declare_parameter('salto_max', 0.5)  # s, ignora huecos grandes
        self.signo = self.get_parameter('signo_giro').value
        self.salto_max = self.get_parameter('salto_max').value

        self.yaw = None  # rumbo del giroscopio (rad, sin recortar)
        self.yaw_ant = 0.0  # rumbo del giroscopio en la pose anterior
        self.t_imu = None  # marca de tiempo de la ultima lectura del IMU
        self.rueda = None  # ultima pose de /odom: (x, y, theta)
        self.x = 0.0
        self.y = 0.0

        self.pub = self.create_publisher(Odometry, '/odom_giro', 10)
        self.create_subscription(Odometry, '/odom', self.odom_cb, 10)
        self.create_subscription(Imu, '/imu/data_raw', self.imu_cb, 50)
        self.get_logger().info('Odometria con giroscopio lista: /odom_giro')

    def angulo(self, a):
        # Deja el angulo entre -pi y pi
        return math.atan2(math.sin(a), math.cos(a))

    def imu_cb(self, msg):
        if self.yaw is None:
            return  # espera la primera pose de /odom
        t = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
        if self.t_imu is not None:
            dt = t - self.t_imu
            if 0.0 < dt <= self.salto_max:
                self.yaw += self.signo * msg.angular_velocity.z * dt
        self.t_imu = t

    def odom_cb(self, msg):
        pos = msg.pose.pose.position
        q = msg.pose.pose.orientation
        theta = 2.0 * math.atan2(q.z, q.w)  # solo yaw
        if self.rueda is None:
            self.yaw = theta  # parte del rumbo de /odom
            self.yaw_ant = theta
            self.x = pos.x
            self.y = pos.y
        else:
            ox, oy, oth = self.rueda
            dx = pos.x - ox
            dy = pos.y - oy
            avance = math.hypot(dx, dy)
            medio = oth + self.angulo(theta - oth) / 2.0
            if dx * math.cos(medio) + dy * math.sin(medio) < 0.0:
                avance = -avance  # va en reversa
            medio_g = self.yaw_ant + (self.yaw - self.yaw_ant) / 2.0
            self.x += avance * math.cos(medio_g)
            self.y += avance * math.sin(medio_g)
            self.yaw_ant = self.yaw
        self.rueda = (pos.x, pos.y, theta)

        out = Odometry()
        out.header = msg.header
        out.child_frame_id = msg.child_frame_id
        out.pose.pose.position.x = self.x
        out.pose.pose.position.y = self.y
        out.pose.pose.orientation.z = math.sin(self.yaw / 2.0)
        out.pose.pose.orientation.w = math.cos(self.yaw / 2.0)
        out.twist = msg.twist
        self.pub.publish(out)


def main(args=None):
    instalar_ctrl_c()
    rclpy.init(args=args)
    node = OdometriaGiro()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass  # Ctrl+C
    except RuntimeError:
        if rclpy.ok() and not en_cierre():
            raise  # error de verdad, no el cierre de rclpy
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
