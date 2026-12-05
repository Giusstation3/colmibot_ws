"""
Puente entre ROS 2 y la ESP32 del COLMIBOT por el puerto serial.

Manda /cmd_vel a la ESP32 como "M,izq,der" y publica lo que llega de ella
(E: encoders, I: IMU, T: ToF) en los mismos topicos que la simulacion.
"""
import math

from geometry_msgs.msg import TransformStamped, Twist
from nav_msgs.msg import Odometry
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import Imu, JointState, LaserScan
import serial
from tf2_ros import TransformBroadcaster


class PuenteESP32(Node):

    def __init__(self):
        super().__init__('puente_esp32')
        self.declare_parameter('puerto', '/dev/ttyUSB0')
        self.declare_parameter('baudios', 115200)
        self.declare_parameter('radio_rueda', 0.030)  # m, URDF
        self.declare_parameter('separacion_ruedas', 0.174)  # m, URDF
        self.declare_parameter('cuentas_por_vuelta', 1920)  # hoja de datos
        # Hoja de datos: 330 rpm en vacio a 12 V con rueda de 0.030 m
        # (unos 1.04 m/s). Hay que calibrarlo con el robot en el piso.
        self.declare_parameter('velocidad_max',
                               330.0 / 60.0 * 2.0 * math.pi * 0.030)
        # Orden de los ToF A, B y C en la linea "T,a,b,c"
        self.declare_parameter('orden_tof',
                               ['izquierdo', 'frontal', 'derecho'])

        p = self.get_parameter
        self.radio = p('radio_rueda').value
        self.separacion = p('separacion_ruedas').value
        self.cuentas = p('cuentas_por_vuelta').value
        self.v_max = p('velocidad_max').value
        self.orden_tof = p('orden_tof').value

        self.odom_pub = self.create_publisher(Odometry, '/odom', 10)
        self.joint_pub = self.create_publisher(JointState, '/joint_states', 10)
        self.imu_pub = self.create_publisher(Imu, '/imu/data_raw', 10)
        self.tof_pubs = {}
        for nombre in ['izquierdo', 'frontal', 'derecho']:
            self.tof_pubs[nombre] = self.create_publisher(
                LaserScan, '/tof/' + nombre, 10)
        self.tf_broadcaster = TransformBroadcaster(self)
        self.create_subscription(Twist, '/cmd_vel', self.cmd_vel_cb, 10)

        # Estado de la odometria
        self.x = 0.0
        self.y = 0.0
        self.theta = 0.0
        self.ticks_ant = None  # la primera lectura E solo sirve de referencia
        self.tiempo_ant = None

        puerto = p('puerto').value
        # timeout corto: una linea a medias no debe trabar el nodo
        self.serial_ = serial.Serial(puerto, p('baudios').value,
                                     timeout=0.05)
        # Polling del serial muy seguido para no perder datos de la ESP32
        self.timer_ = self.create_timer(0.01, self.read_serial)
        self.get_logger().info(f'ESP32 conectada en {puerto}')

    def cmd_vel_cb(self, msg):
        # Cinematica diferencial: velocidad de cada rueda en m/s
        v = msg.linear.x
        w = msg.angular.z
        v_izq = v - w * self.separacion / 2.0
        v_der = v + w * self.separacion / 2.0
        izq = self.a_pwm(v_izq)
        der = self.a_pwm(v_der)
        self.serial_.write(f'M,{izq},{der}\n'.encode())

    def a_pwm(self, velocidad):
        pwm = velocidad / self.v_max * 255.0
        return int(max(-255.0, min(255.0, pwm)))

    def read_serial(self):
        # Leemos todas las lineas que esten esperando
        while self.serial_.in_waiting > 0:
            try:
                linea = self.serial_.readline().decode().strip()
                datos = linea.split(',')
                if datos[0] == 'E' and len(datos) == 3:
                    self.procesar_encoders(int(datos[1]), int(datos[2]))
                elif datos[0] == 'I' and len(datos) == 7:
                    self.procesar_imu([float(d) for d in datos[1:]])
                elif datos[0] == 'T' and len(datos) == 4:
                    self.procesar_tof([float(d) for d in datos[1:]])
            except (UnicodeDecodeError, ValueError, KeyError):
                pass  # linea mal formada, se ignora

    def procesar_encoders(self, ticks_izq, ticks_der):
        ahora = self.get_clock().now()
        if self.ticks_ant is None:
            self.ticks_ant = (ticks_izq, ticks_der)
            self.tiempo_ant = ahora
            return

        # Distancia recorrida por cada rueda desde la ultima lectura
        m_por_tick = 2.0 * math.pi * self.radio / self.cuentas
        d_izq = (ticks_izq - self.ticks_ant[0]) * m_por_tick
        d_der = (ticks_der - self.ticks_ant[1]) * m_por_tick
        dt = (ahora - self.tiempo_ant).nanoseconds / 1e9
        self.ticks_ant = (ticks_izq, ticks_der)
        self.tiempo_ant = ahora

        d = (d_izq + d_der) / 2.0
        d_theta = (d_der - d_izq) / self.separacion
        self.x += d * math.cos(self.theta + d_theta / 2.0)
        self.y += d * math.sin(self.theta + d_theta / 2.0)
        self.theta += d_theta

        stamp = ahora.to_msg()
        q_z = math.sin(self.theta / 2.0)
        q_w = math.cos(self.theta / 2.0)

        odom = Odometry()
        odom.header.stamp = stamp
        odom.header.frame_id = 'odom'
        odom.child_frame_id = 'base_link'
        odom.pose.pose.position.x = self.x
        odom.pose.pose.position.y = self.y
        odom.pose.pose.orientation.z = q_z
        odom.pose.pose.orientation.w = q_w
        if dt > 0.0:
            odom.twist.twist.linear.x = d / dt
            odom.twist.twist.angular.z = d_theta / dt
        self.odom_pub.publish(odom)

        tf = TransformStamped()
        tf.header.stamp = stamp
        tf.header.frame_id = 'odom'
        tf.child_frame_id = 'base_link'
        tf.transform.translation.x = self.x
        tf.transform.translation.y = self.y
        tf.transform.rotation.z = q_z
        tf.transform.rotation.w = q_w
        self.tf_broadcaster.sendTransform(tf)

        # Angulo de cada rueda en rad a partir de los ticks acumulados
        juntas = JointState()
        juntas.header.stamp = stamp
        juntas.name = ['rueda_izquierda_joint', 'rueda_derecha_joint']
        juntas.position = [ticks_izq * 2.0 * math.pi / self.cuentas,
                           ticks_der * 2.0 * math.pi / self.cuentas]
        self.joint_pub.publish(juntas)

    def procesar_imu(self, valores):
        imu = Imu()
        imu.header.stamp = self.get_clock().now().to_msg()
        imu.header.frame_id = 'imu'
        imu.orientation_covariance[0] = -1.0  # sin orientacion
        imu.linear_acceleration.x = valores[0]
        imu.linear_acceleration.y = valores[1]
        imu.linear_acceleration.z = valores[2]
        imu.angular_velocity.x = valores[3]
        imu.angular_velocity.y = valores[4]
        imu.angular_velocity.z = valores[5]
        self.imu_pub.publish(imu)

    def procesar_tof(self, distancias_mm):
        stamp = self.get_clock().now().to_msg()
        for nombre, mm in zip(self.orden_tof, distancias_mm):
            scan = LaserScan()
            scan.header.stamp = stamp
            scan.header.frame_id = 'tof_' + nombre
            scan.angle_min = -0.218
            scan.angle_max = 0.218
            scan.angle_increment = (scan.angle_max - scan.angle_min) / 4
            scan.range_min = 0.03
            scan.range_max = 1.2
            # El VL53L0X da una sola distancia: va igual en los 5 rayos
            distancia = mm / 1000.0
            if distancia < scan.range_min:
                distancia = -math.inf  # obstaculo demasiado cerca
            elif distancia > scan.range_max:
                distancia = math.inf  # no ve nada
            scan.ranges = [distancia] * 5
            self.tof_pubs[nombre].publish(scan)


def main(args=None):
    rclpy.init(args=args)
    node = PuenteESP32()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass  # Ctrl+C
    finally:
        node.serial_.close()  # cerrar bien la conexion con el puerto serial
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
