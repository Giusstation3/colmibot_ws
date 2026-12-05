"""
Repite la ruta grabada por grabar_ruta siguiendo sus puntos con /odom.

Ordenes por /maquina_objetivo: un codigo de la ruta (p. ej. M-02) lleva
al robot a esa maquina; RONDA recorre la ruta completa con una espera en
cada maquina. Publica la velocidad en /cmd_vel_auto para el arbitro.
"""
import math
import os

from colmibot_datos.registro import (carpeta_datos, finalizar_ronda,
                                     iniciar_ronda, registrar_evento)
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import Imu, LaserScan
from std_msgs.msg import String


class SeguirRuta(Node):

    def __init__(self):
        super().__init__('seguir_ruta')
        # Valores por defecto sin confirmar: ajustar en pruebas
        self.declare_parameter('nombre', 'ronda')
        self.declare_parameter('frecuencia', 20.0)  # Hz
        self.declare_parameter('vel_lineal', 0.15)  # m/s maxima
        self.declare_parameter('vel_angular', 0.8)  # rad/s maxima
        self.declare_parameter('ganancia_angular', 1.5)
        self.declare_parameter('angulo_giro', 45.0)  # grados, gira quieto
        self.declare_parameter('tolerancia_dist', 0.05)  # m
        self.declare_parameter('tolerancia_ang', 3.0)  # grados
        self.declare_parameter('espera', 10.0)  # s en cada maquina (RONDA)
        self.declare_parameter('dist_obstaculo', 0.25)  # m, rayo central
        self.declare_parameter('tiempo_libre', 1.0)  # s libre para seguir
        self.declare_parameter('umbral_choque', 5.0)  # m/s2 sobre gravedad
        self.declare_parameter('gravedad', 9.81)  # m/s2

        p = self.get_parameter
        self.archivo = os.path.join(carpeta_datos(), 'rutas',
                                    p('nombre').value + '.csv')
        self.vel_lineal = p('vel_lineal').value
        self.vel_angular = p('vel_angular').value
        self.ganancia = p('ganancia_angular').value
        self.angulo_giro = math.radians(p('angulo_giro').value)
        self.tol_dist = p('tolerancia_dist').value
        self.tol_ang = math.radians(p('tolerancia_ang').value)
        self.espera = p('espera').value
        self.dist_obstaculo = p('dist_obstaculo').value
        self.tiempo_libre = p('tiempo_libre').value
        self.umbral_choque = p('umbral_choque').value
        self.gravedad = p('gravedad').value

        self.pose = None  # ultima pose de /odom: (x, y, theta)
        self.ruta = []  # puntos de la ruta: [x, y, theta, codigo]
        self.tramos = []  # tramos pendientes, cada uno es una lista de indices
        self.camino = []  # tramo actual
        self.i = 0  # punto actual dentro del tramo
        # Fases: quieto, avanzar (sigue puntos), girar (a la theta final),
        # espera (parado en una maquina durante la RONDA)
        self.fase = 'quieto'
        self.hasta = 0.0  # hora (s) en que termina la espera
        self.ronda = False
        self.maquina = None  # codigo de la maquina donde esta parado
        self.confirmado = False
        self.frente = math.inf  # rayo central del ToF frontal (m)
        self.bloqueado = False  # detenido por un obstaculo
        self.libre_desde = 0.0  # hora (s) de la ultima lectura cerca

        self.pub = self.create_publisher(Twist, '/cmd_vel_auto', 10)
        self.create_subscription(Odometry, '/odom', self.odom_cb, 10)
        self.create_subscription(String, '/maquina_objetivo',
                                 self.orden_cb, 10)
        self.create_subscription(String, '/codigo_detectado',
                                 self.codigo_cb, 10)
        self.create_subscription(LaserScan, '/tof/frontal', self.tof_cb, 10)
        self.create_subscription(Imu, '/imu/data_raw', self.imu_cb, 10)
        self.timer_ = self.create_timer(1.0 / p('frecuencia').value,
                                        self.control)
        self.get_logger().info(f'Seguir ruta listo: {self.archivo}')

    def angulo(self, a):
        # Deja el angulo entre -pi y pi
        return math.atan2(math.sin(a), math.cos(a))

    def tramo(self, a, b):
        # Indices de a hasta b, hacia adelante o en inverso
        if b >= a:
            return list(range(a, b + 1))
        return list(range(a, b - 1, -1))

    def ahora(self):
        return self.get_clock().now().nanoseconds / 1e9  # en segundos

    def odom_cb(self, msg):
        pos = msg.pose.pose.position
        q = msg.pose.pose.orientation
        theta = 2.0 * math.atan2(q.z, q.w)  # solo yaw
        self.pose = (pos.x, pos.y, self.angulo(theta))

    def tof_cb(self, msg):
        # Solo el rayo central; -inf es demasiado cerca, inf no ve nada
        if msg.ranges:
            self.frente = msg.ranges[len(msg.ranges) // 2]

    def imu_cb(self, msg):
        # Choque: la aceleracion total se aleja de la gravedad
        if self.fase != 'avanzar' and self.fase != 'girar':
            return
        a = msg.linear_acceleration
        valor = abs(math.hypot(a.x, a.y, a.z) - self.gravedad)
        if valor <= self.umbral_choque:
            return
        self.fase = 'quieto'
        self.tramos = []
        registrar_evento('CHOQUE', f'{valor:.2f} m/s2')
        self.get_logger().warn(f'Choque detectado ({valor:.2f} m/s2): '
                               'quieto hasta una orden nueva')
        if self.ronda:
            self.ronda = False
            finalizar_ronda()

    def obstaculo(self):
        # Espera mientras el rayo central ve algo cerca y un tiempo despues
        if self.frente < self.dist_obstaculo:
            if not self.bloqueado:
                self.bloqueado = True
                registrar_evento('OBSTACULO', f'frente a {self.frente:.3f} m')
                self.get_logger().info(f'Obstaculo a {self.frente:.3f} m')
            self.libre_desde = self.ahora()
            return True
        espera = self.ahora() - self.libre_desde
        if self.bloqueado and espera < self.tiempo_libre:
            return True
        self.bloqueado = False
        return False

    def leer_ruta(self):
        # Lee el CSV x,y,theta,codigo (la primera linea es el encabezado)
        ruta = []
        try:
            with open(self.archivo, encoding='utf-8') as f:
                lineas = f.read().splitlines()
            for linea in lineas[1:]:
                datos = linea.split(',')
                ruta.append([float(datos[0]), float(datos[1]),
                             float(datos[2]), datos[3].strip()])
        except (OSError, ValueError, IndexError) as e:
            self.get_logger().warn(f'No se pudo leer la ruta: {e}')
            return []
        return ruta

    def orden_cb(self, msg):
        orden = msg.data.strip().upper()
        if self.pose is None:
            self.get_logger().warn(f'Orden {orden} ignorada: sin /odom')
            return
        ruta = self.leer_ruta()  # la ultima ruta grabada
        codigos = []
        for punto in ruta:
            codigos.append(punto[3])
        if not ruta or (orden != 'RONDA' and orden not in codigos):
            self.get_logger().warn(f'Orden {orden} ignorada: no esta en '
                                   f'la ruta {self.archivo}')
            return

        if self.ronda:
            self.get_logger().info('Ronda interrumpida por orden nueva')
            finalizar_ronda()
            self.ronda = False
        self.ruta = ruta

        # Posicion actual en la ruta: el punto mas cercano
        actual = 0
        for k in range(len(ruta)):
            if self.distancia(k) < self.distancia(actual):
                actual = k

        if orden == 'RONDA':
            # Paradas: inicio, cada maquina y el final, sin repetir
            paradas = [0]
            for k in range(len(ruta)):
                if codigos[k] and k not in paradas:
                    paradas.append(k)
            if len(ruta) - 1 not in paradas:
                paradas.append(len(ruta) - 1)
            # Primero al inicio, luego de parada en parada
            self.tramos = [self.tramo(actual, 0)]
            for n in range(len(paradas) - 1):
                self.tramos.append(self.tramo(paradas[n], paradas[n + 1]))
            self.ronda = True
            iniciar_ronda()
        else:
            self.tramos = [self.tramo(actual, codigos.index(orden))]
        self.get_logger().info(f'Orden {orden} desde el punto {actual}')
        self.siguiente()

    def codigo_cb(self, msg):
        if (self.maquina and not self.confirmado
                and msg.data.strip() == self.maquina):
            self.confirmado = True
            registrar_evento('CODIGO_CONFIRMADO', self.maquina)
            self.get_logger().info(f'Codigo {self.maquina} confirmado')

    def distancia(self, k):
        punto = self.ruta[k]
        return math.hypot(punto[0] - self.pose[0], punto[1] - self.pose[1])

    def siguiente(self):
        # Pasa al siguiente tramo o termina
        self.maquina = None
        if self.tramos:
            self.camino = self.tramos.pop(0)
            self.i = 0
            self.fase = 'avanzar'
            return
        self.fase = 'quieto'
        if self.ronda:
            self.ronda = False
            finalizar_ronda()
            self.get_logger().info('Ronda terminada')

    def girar(self, cmd, error):
        # Giro proporcional al error, recortado a la velocidad maxima
        cmd.angular.z = max(-self.vel_angular,
                            min(self.vel_angular, self.ganancia * error))

    def control(self):
        cmd = Twist()  # cero cuando esta quieto
        if self.pose is not None:
            self.paso(cmd)
        self.pub.publish(cmd)

    def paso(self, cmd):
        if self.fase == 'espera':
            if self.ahora() >= self.hasta:
                self.siguiente()
            return

        if self.fase == 'avanzar':
            # Salta los puntos ya alcanzados (incluye giros en el lugar)
            while (self.i < len(self.camino) - 1
                   and self.distancia(self.camino[self.i]) < self.tol_dist):
                self.i += 1
            k = self.camino[self.i]
            if self.distancia(k) >= self.tol_dist:
                x, y, theta = self.pose
                error = self.angulo(math.atan2(self.ruta[k][1] - y,
                                               self.ruta[k][0] - x) - theta)
                # Si esta muy desviado gira quieto, aunque haya algo enfrente
                if abs(error) >= self.angulo_giro:
                    self.girar(cmd, error)
                    return
                if self.obstaculo():
                    return  # cmd queda en cero
                # Avanza mas lento mientras mas desviado este
                self.girar(cmd, error)
                cmd.linear.x = self.vel_lineal * (
                    1.0 - abs(error) / self.angulo_giro)
                return
            self.fase = 'girar'  # llego al ultimo punto del tramo

        if self.fase == 'girar':
            x, y, theta, codigo = self.ruta[self.camino[-1]]
            error = self.angulo(theta - self.pose[2])
            if abs(error) > self.tol_ang:
                self.girar(cmd, error)
                return
            if not codigo:
                self.siguiente()
                return
            px, py, pth = self.pose
            registrar_evento('LLEGADA', f'{codigo} x={px:.3f} y={py:.3f} '
                             f'theta={pth:.3f}')
            self.get_logger().info(f'Llegada a {codigo} x={px:.3f} '
                                   f'y={py:.3f} theta={pth:.3f}')
            self.fase = 'quieto'
            if self.ronda:
                self.fase = 'espera'
                self.hasta = self.ahora() + self.espera
            self.maquina = codigo
            self.confirmado = False


def main(args=None):
    rclpy.init(args=args)
    node = SeguirRuta()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass  # Ctrl+C
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
