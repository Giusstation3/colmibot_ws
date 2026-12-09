"""
Graba la ruta de la ronda mientras el operador maneja el COLMIBOT.

La grabacion empieza y termina con un boton del control (boton_grabar)
o con /orden_grabar ('empezar' o 'terminar', lo manda el panel cuando no
hay control); mientras tanto no toca el archivo. Avisa si esta grabando
por /grabando. No empieza mientras seguir_ruta avise /en_ronda: un X a
media ronda no sobrescribe la ruta.

Guarda la pose de /odom cada cierta distancia o giro y marca el punto de
cada maquina cuando llega /codigo_detectado, junto con el rayo central
de los 3 ToF en ese momento. El resultado queda en
<carpeta_datos>/rutas/<nombre>.csv con columnas
x,y,theta,codigo,frente,izq,der (las 3 ultimas vacias fuera de maquinas).
"""
import math
import os
import shutil
import time

from colmibot_datos.registro import carpeta_datos
from nav_msgs.msg import Odometry
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import Joy, LaserScan
from std_msgs.msg import Bool, String


class GrabarRuta(Node):

    def __init__(self):
        super().__init__('grabar_ruta')
        # Valores por defecto sin confirmar: ajustar en pruebas
        self.declare_parameter('nombre', 'ronda')
        self.declare_parameter('distancia_min', 0.10)  # m entre puntos
        self.declare_parameter('angulo_min', 15.0)  # grados entre puntos
        self.declare_parameter('radio_maquina', 0.50)  # m, sigue frente
        self.declare_parameter('boton_grabar', 2)  # X, alterna grabar

        p = self.get_parameter
        self.distancia_min = p('distancia_min').value
        self.angulo_min = math.radians(p('angulo_min').value)
        self.radio_maquina = p('radio_maquina').value
        self.boton_grabar = p('boton_grabar').value

        carpeta = os.path.join(carpeta_datos(), 'rutas')
        os.makedirs(carpeta, exist_ok=True)
        self.archivo = os.path.join(carpeta, p('nombre').value + '.csv')

        self.puntos = []  # [x, y, theta, codigo, frente, izq, der]
        self.pose = None  # ultima pose de /odom
        self.marca = None  # indice de la ultima maquina, si sigue cerca
        self.frente = None  # rayo central del ToF frontal (m)
        self.izquierda = None  # rayo central del ToF izquierdo (m)
        self.derecha = None  # rayo central del ToF derecho (m)
        self.grabando = False
        self.boton_ant = False  # para detectar el flanco de subida
        self.en_ronda = False  # lo avisa seguir_ruta cada 0.5 s
        self.hora_ronda = None

        self.declare_parameter('topico_odom', '/odom')
        self.create_subscription(
            Odometry, self.get_parameter('topico_odom').value,
            self.odom_cb, 10)
        self.create_subscription(String, '/codigo_detectado',
                                 self.codigo_cb, 10)
        self.create_subscription(LaserScan, '/tof/frontal', self.tof_cb, 10)
        self.create_subscription(LaserScan, '/tof/izquierdo',
                                 self.tof_izq_cb, 10)
        self.create_subscription(LaserScan, '/tof/derecho',
                                 self.tof_der_cb, 10)
        self.create_subscription(Joy, '/joy', self.joy_cb, 10)
        self.create_subscription(String, '/orden_grabar', self.orden_cb, 10)
        self.create_subscription(Bool, '/en_ronda', self.en_ronda_cb, 10)
        self.pub_grabando = self.create_publisher(Bool, '/grabando', 10)
        self.timer_ = self.create_timer(0.5, self.avisar)
        self.get_logger().info(
            f'Listo. El boton {self.boton_grabar} empieza a grabar y se '
            f'sobrescribe: {self.archivo}')

    def avisar(self):
        msg = Bool()
        msg.data = self.grabando
        self.pub_grabando.publish(msg)

    def joy_cb(self, msg):
        presionado = False
        if 0 <= self.boton_grabar < len(msg.buttons):
            presionado = msg.buttons[self.boton_grabar] == 1
        if presionado and not self.boton_ant:
            if self.grabando:
                self.terminar()
            else:
                self.empezar()
        self.boton_ant = presionado

    def en_ronda_cb(self, msg):
        self.en_ronda = msg.data
        self.hora_ronda = time.monotonic()

    def ronda_activa(self):
        # Solo cuenta un aviso reciente: si seguir_ruta se cae, no bloquea
        return (self.en_ronda and self.hora_ronda is not None
                and time.monotonic() - self.hora_ronda < 2.0)

    def orden_cb(self, msg):
        orden = msg.data.strip().lower()
        if orden == 'empezar' and not self.grabando:
            self.empezar()
        elif orden == 'terminar' and self.grabando:
            self.terminar()

    def empezar(self):
        if self.ronda_activa():
            self.get_logger().warn('No se graba: va una ronda')
            return
        if self.pose is None:
            self.get_logger().warn('No se graba: todavia no llega /odom')
            return
        self.respaldar()
        self.puntos = []
        self.marca = None
        self.grabando = True
        self.guardar()
        self.avisar()
        self.get_logger().info(
            f'Grabando (se sobrescribe): {self.archivo}')

    def respaldar(self):
        # Guarda la ruta anterior con la fecha, solo si tiene varios puntos
        if not os.path.exists(self.archivo):
            return
        with open(self.archivo, encoding='utf-8') as f:
            lineas = f.readlines()
        if len(lineas) < 4:
            return  # encabezado y casi nada: no vale la pena
        fecha = time.strftime('%Y-%m-%d_%H-%M-%S')
        copia = self.archivo.replace('.csv', f'_{fecha}.csv')
        shutil.copy2(self.archivo, copia)
        self.get_logger().info(f'Ruta anterior guardada en: {copia}')

    def terminar(self):
        self.grabando = False
        self.guardar()
        self.avisar()
        self.get_logger().info(
            f'Ruta guardada con {len(self.puntos)} puntos: {self.archivo}')

    def angulo(self, a):
        # Deja el angulo entre -pi y pi
        return math.atan2(math.sin(a), math.cos(a))

    def odom_cb(self, msg):
        pos = msg.pose.pose.position
        q = msg.pose.pose.orientation
        theta = 2.0 * math.atan2(q.z, q.w)  # solo yaw
        self.pose = (pos.x, pos.y, self.angulo(theta))
        if not self.grabando:
            return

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
        self.puntos.append([x, y, theta, '', None, None, None])
        self.guardar()

    def tof_cb(self, msg):
        # Solo el rayo central; -inf es demasiado cerca, inf no ve nada
        if msg.ranges:
            self.frente = msg.ranges[len(msg.ranges) // 2]

    def tof_izq_cb(self, msg):
        if msg.ranges:
            self.izquierda = msg.ranges[len(msg.ranges) // 2]

    def tof_der_cb(self, msg):
        if msg.ranges:
            self.derecha = msg.ranges[len(msg.ranges) // 2]

    def codigo_cb(self, msg):
        codigo = msg.data.strip()
        if not self.grabando or self.pose is None or not codigo:
            return  # sin grabar o todavia no llega /odom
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
        self.puntos.append([x, y, theta, codigo, self.frente,
                            self.izquierda, self.derecha])
        self.marca = len(self.puntos) - 1
        self.guardar()
        self.get_logger().info(
            f'Maquina {codigo} en x={x:.3f} y={y:.3f} theta={theta:.3f} '
            f'ToF frente={self.frente} izq={self.izquierda} '
            f'der={self.derecha} -> {self.archivo}')

    def distancia(self, punto):
        return math.hypot(self.pose[0] - punto[0], self.pose[1] - punto[1])

    def guardar(self):
        # Se reescribe completo para no perder nada con Ctrl+C
        with open(self.archivo, 'w', encoding='utf-8') as f:
            f.write('x,y,theta,codigo,frente,izq,der\n')
            for x, y, theta, codigo, frente, izq, der in self.puntos:
                f.write(f'{x:.3f},{y:.3f},{theta:.4f},{codigo},'
                        f'{self.lectura(frente)},{self.lectura(izq)},'
                        f'{self.lectura(der)}\n')

    def lectura(self, valor):
        # Vacio si no hay dato; inf y -inf se escriben tal cual
        if valor is None:
            return ''
        return f'{valor:.3f}'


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
