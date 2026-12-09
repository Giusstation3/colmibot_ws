"""
Repite la ruta grabada por grabar_ruta siguiendo sus puntos con /odom.

Ordenes por /maquina_objetivo: un codigo de la ruta (p. ej. M-02) lleva
al robot a esa maquina; RONDA recorre la ruta completa con una espera en
cada maquina. Publica la velocidad en /cmd_vel_auto para el arbitro.
El boton boton_iniciar del control manda la orden RONDA.
Avisa por /en_ronda si va una RONDA (grabar_ruta no graba mientras tanto).
"""
import math
import os

from colmibot_datos.apagado import instalar_ctrl_c
from colmibot_datos.registro import (carpeta_datos, finalizar_ronda,
                                     iniciar_ronda, reanudar_registros,
                                     registrar_evento)
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import Imu, Joy, LaserScan
from std_msgs.msg import Bool, String


class SeguirRuta(Node):

    def __init__(self):
        super().__init__('seguir_ruta')
        reanudar_registros()  # sesion nueva: sin silencio viejo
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
        # ToF izquierdo y derecho, en diagonal hacia adelante
        self.declare_parameter('dist_diagonal', 0.15)  # m, sin confirmar en el robot real
        self.declare_parameter('tiempo_libre', 1.0)  # s libre para seguir
        self.declare_parameter('espera_obstaculo', 3.0)  # s antes de rodear
        self.declare_parameter('paso_lado', 0.35)  # m de lado al rodear
        self.declare_parameter('espacio_lado', 0.40)  # m libres para rodear
        self.declare_parameter('intentos_max', 3)  # rodeos antes de rendirse
        self.declare_parameter('umbral_choque', 5.0)  # m/s2 sobre gravedad
        self.declare_parameter('boton_iniciar', 3)  # Y, empieza la RONDA
        # Rampa: cuanto puede cambiar la velocidad por segundo (sin confirmar
        # en el robot real)
        self.declare_parameter('acel_lineal', 0.5)  # m/s2
        self.declare_parameter('acel_angular', 3.0)  # rad/s2
        self.declare_parameter('gravedad', 9.81)  # m/s2
        # Anclaje en cada maquina con las lecturas de ToF grabadas
        self.declare_parameter('tolerancia_lados', 0.005)  # m, izq - der
        self.declare_parameter('tolerancia_frente', 0.01)  # m
        self.declare_parameter('vel_anclar', 0.05)  # m/s maxima
        self.declare_parameter('tiempo_anclar', 15.0)  # s maximo
        # Robot real: al iniciar la RONDA se toma que el robot esta en el
        # primer punto de la ruta (se coloca a mano, la odometria no lo sabe)
        self.declare_parameter('alinear_inicio', False)

        p = self.get_parameter
        self.archivo = os.path.join(carpeta_datos(), 'rutas',
                                    p('nombre').value + '.csv')
        self.boton_iniciar = p('boton_iniciar').value
        self.vel_lineal = p('vel_lineal').value
        self.vel_angular = p('vel_angular').value
        self.ganancia = p('ganancia_angular').value
        self.angulo_giro = math.radians(p('angulo_giro').value)
        self.tol_dist = p('tolerancia_dist').value
        self.tol_ang = math.radians(p('tolerancia_ang').value)
        self.espera = p('espera').value
        self.dist_obstaculo = p('dist_obstaculo').value
        self.dist_diagonal = p('dist_diagonal').value
        self.tiempo_libre = p('tiempo_libre').value
        self.espera_obstaculo = p('espera_obstaculo').value
        self.paso_lado = p('paso_lado').value
        self.espacio_lado = p('espacio_lado').value
        self.intentos_max = p('intentos_max').value
        self.umbral_choque = p('umbral_choque').value
        self.acel_lineal = p('acel_lineal').value
        self.acel_angular = p('acel_angular').value
        self.periodo = 1.0 / p('frecuencia').value
        self.ultimo = Twist()  # ultima velocidad publicada
        self.gravedad = p('gravedad').value
        self.tol_lados = p('tolerancia_lados').value
        self.tol_frente = p('tolerancia_frente').value
        self.vel_anclar = p('vel_anclar').value
        self.tiempo_anclar = p('tiempo_anclar').value
        self.alinear_inicio = p('alinear_inicio').value

        self.pose = None  # ultima pose de /odom corregida: (x, y, theta)
        self.crudo = None  # ultima pose de /odom sin corregir
        # Correccion del ultimo anclaje: giro y traslacion de odom a la ruta
        self.corr = (0.0, 0.0, 0.0)  # (dx, dy, dtheta)
        self.ancla_desde = 0.0  # hora (s) en que empezo a anclar
        # Puntos de la ruta: [x, y, theta, codigo, frente, izq, der]
        self.ruta = []
        self.tramos = []  # tramos pendientes, cada uno es una lista de indices
        self.camino = []  # tramo actual
        self.i = 0  # punto actual dentro del tramo
        # Fases: quieto, avanzar (sigue puntos), girar (a la theta final),
        # espera (parado en una maquina durante la RONDA), lado (paso de
        # lado para rodear un obstaculo), buscar (punto libre para regresar),
        # anclar (frente a la maquina con los ToF para corregir /odom)
        self.fase = 'quieto'
        self.hasta = 0.0  # hora (s) en que termina la espera
        self.ronda = False
        self.grabando = False  # lo avisa grabar_ruta
        self.boton_ant = False  # para detectar el flanco de subida
        self.maquina = None  # codigo de la maquina donde esta parado
        self.confirmado = False
        self.frente = math.inf  # rayo central del ToF frontal (m)
        self.izquierda = math.inf  # rayo central del ToF izquierdo (m)
        self.derecha = math.inf  # rayo central del ToF derecho (m)
        self.alcance = 1.2  # m, alcance del ToF frontal (range_max)
        self.bloqueado = False  # detenido por un obstaculo
        self.libre_desde = 0.0  # hora (s) de la ultima lectura cerca
        self.bloqueo_desde = 0.0  # hora (s) en que se detuvo
        self.bloqueo_pose = (0.0, 0.0)  # donde se detuvo (x, y)
        self.bloqueo_dist = 0.0  # distancia al obstaculo al detenerse
        self.intentos = 0  # veces que ha intentado rodear este obstaculo
        self.atorado = False  # ya aviso que no puede pasar
        self.rumbo = 0.0  # angulo del paso de lado
        self.inicio_lado = (0.0, 0.0)  # donde empezo el paso de lado
        self.j = 0  # punto candidato para regresar a la ruta
        self.reingreso = -1  # punto donde regreso a la ruta

        self.pub = self.create_publisher(Twist, '/cmd_vel_auto', 10)
        self.declare_parameter('topico_odom', '/odom')
        self.create_subscription(
            Odometry, self.get_parameter('topico_odom').value,
            self.odom_cb, 10)
        self.create_subscription(String, '/maquina_objetivo',
                                 self.orden_cb, 10)
        self.create_subscription(String, '/codigo_detectado',
                                 self.codigo_cb, 10)
        self.create_subscription(Joy, '/joy', self.joy_cb, 10)
        self.create_subscription(Bool, '/grabando',
                                 self.grabando_cb, 10)
        # Si va una RONDA: grabar_ruta no empieza a grabar mientras tanto
        self.pub_ronda = self.create_publisher(Bool, '/en_ronda', 10)
        self.timer_ronda = self.create_timer(0.5, self.avisar_ronda)
        # Aviso de llegada (codigo de la maquina), para las fotos
        self.pub_llegada = self.create_publisher(String, '/llegada', 10)
        self.create_subscription(LaserScan, '/tof/frontal', self.tof_cb, 10)
        self.create_subscription(LaserScan, '/tof/izquierdo',
                                 self.tof_izq_cb, 10)
        self.create_subscription(LaserScan, '/tof/derecho',
                                 self.tof_der_cb, 10)
        self.create_subscription(Imu, '/imu/data_raw', self.imu_cb, 10)
        self.timer_ = self.create_timer(1.0 / p('frecuencia').value,
                                        self.control)
        self.get_logger().info(f'Seguir ruta listo: {self.archivo}')

    def avisar_ronda(self):
        self.pub_ronda.publish(Bool(data=self.ronda))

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
        self.crudo = (pos.x, pos.y, self.angulo(theta))
        self.pose = self.corregir(self.crudo)

    def alinear_con_inicio(self, ruta):
        # Toma la pose actual como el primer punto de la ruta: la correccion
        # lleva la pose de /odom (sin corregir) al punto 0
        x0, y0, th0 = ruta[0][0], ruta[0][1], ruta[0][2]
        ox, oy, oth = self.crudo
        dth = self.angulo(th0 - oth)
        c = math.cos(dth)
        s = math.sin(dth)
        self.corr = (x0 - (c * ox - s * oy), y0 - (s * ox + c * oy), dth)
        self.pose = self.corregir(self.crudo)
        self.get_logger().info('Inicio alineado: el robot se toma en el '
                               'primer punto de la ruta')

    def corregir(self, crudo):
        # Pose en la ruta: gira dtheta la pose de /odom y traslada (dx, dy)
        x, y, theta = crudo
        dx, dy, dth = self.corr
        c = math.cos(dth)
        s = math.sin(dth)
        return (c * x - s * y + dx, s * x + c * y + dy,
                self.angulo(theta + dth))

    def tof_cb(self, msg):
        # Solo el rayo central; -inf es demasiado cerca, inf no ve nada
        if msg.ranges:
            self.frente = msg.ranges[len(msg.ranges) // 2]
            self.alcance = msg.range_max

    def tof_izq_cb(self, msg):
        if msg.ranges:
            self.izquierda = msg.ranges[len(msg.ranges) // 2]

    def tof_der_cb(self, msg):
        if msg.ranges:
            self.derecha = msg.ranges[len(msg.ranges) // 2]

    def imu_cb(self, msg):
        # Choque: la aceleracion total se aleja de la gravedad
        if self.fase == 'quieto' or self.fase == 'espera':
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
            self.avisar_ronda()
            finalizar_ronda()

    def obstaculo(self):
        # True mientras hay algo cerca enfrente o en las diagonales; tras la
        # espera intenta rodearlo
        sensor = ''
        if self.frente < self.dist_obstaculo:
            sensor = 'frente'
            distancia = self.frente
        elif self.izquierda < self.dist_diagonal:
            sensor = 'izquierdo'
            distancia = self.izquierda
        elif self.derecha < self.dist_diagonal:
            sensor = 'derecho'
            distancia = self.derecha
        if sensor:
            if not self.bloqueado:
                self.bloqueado = True
                self.bloqueo_desde = self.ahora()
                if not self.atorado:
                    registrar_evento('OBSTACULO',
                                     f'{sensor} a {distancia:.3f} m')
                    self.get_logger().info(
                        f'Obstaculo ({sensor}) a {distancia:.3f} m')
            self.libre_desde = self.ahora()
            espera = self.ahora() - self.bloqueo_desde
            if not self.atorado and espera >= self.espera_obstaculo:
                self.rodear()
            return True
        espera = self.ahora() - self.libre_desde
        if self.bloqueado and espera < self.tiempo_libre:
            return True
        self.bloqueado = False
        return False

    def rodear(self):
        # Paso de lado hacia donde los ToF laterales ven mas espacio
        if self.intentos >= self.intentos_max:
            self.atascado('ya intento rodearlo')
            return
        if (self.izquierda < self.espacio_lado
                and self.derecha < self.espacio_lado):
            self.atascado('sin espacio a los lados')
            return
        x, y, theta = self.pose
        if self.izquierda >= self.derecha:
            self.rumbo = self.angulo(theta + math.pi / 2.0)
            lado = 'izquierda'
        else:
            self.rumbo = self.angulo(theta - math.pi / 2.0)
            lado = 'derecha'
        self.bloqueo_pose = (x, y)
        # Distancia al obstaculo: la lectura mas cercana de los tres ToF
        cerca = min(self.frente, self.izquierda, self.derecha)
        self.bloqueo_dist = max(cerca, 0.0)
        self.inicio_lado = None
        self.intentos = self.intentos + 1
        self.reingreso = len(self.camino)  # aun no regresa a la ruta
        self.fase = 'lado'
        registrar_evento('RODEAR', f'por la {lado}')
        self.get_logger().info(f'Rodeando el obstaculo por la {lado}')

    def atascado(self, motivo):
        # No puede pasar: se queda quieto y avisa para tomar el control
        self.atorado = True
        self.bloqueado = True
        self.bloqueo_desde = self.ahora()
        self.fase = 'avanzar'
        # No vuelve a intentar hasta pasar el punto actual
        if self.reingreso < self.i:
            self.reingreso = self.i
        registrar_evento('OBSTACULO_ATORADO', motivo)
        self.get_logger().warn(f'Obstaculo sin paso ({motivo}): tomar el '
                               'control con L1')

    def hacerse_a_un_lado(self, cmd):
        # Gira hacia el rumbo y avanza paso_lado metros
        x, y, theta = self.pose
        error = self.angulo(self.rumbo - theta)
        if abs(error) > self.tol_ang:
            self.girar(cmd, error)
            return
        if self.inicio_lado is None:
            self.inicio_lado = (x, y)
        avance = math.hypot(x - self.inicio_lado[0], y - self.inicio_lado[1])
        if avance >= self.paso_lado:
            self.j = self.i
            self.fase = 'buscar'
            return
        if self.frente < self.dist_obstaculo:
            self.atascado('algo enfrente en el paso de lado')
            return
        cmd.linear.x = self.vel_lineal

    def buscar(self, cmd):
        # Punto de la ruta mas cercano, mas alla del obstaculo, con el
        # camino libre segun el ToF frontal
        while self.j < len(self.camino):
            punto = self.ruta[self.camino[self.j]]
            d = math.hypot(punto[0] - self.bloqueo_pose[0],
                           punto[1] - self.bloqueo_pose[1])
            if d > self.bloqueo_dist:
                break
            self.j = self.j + 1
        if self.j >= len(self.camino):
            self.atascado('sin puntos libres en la ruta')
            return
        k = self.camino[self.j]
        if self.distancia(k) > self.alcance:
            self.atascado('ningun punto libre al alcance del sensor')
            return
        x, y, theta = self.pose
        error = self.angulo(math.atan2(self.ruta[k][1] - y,
                                       self.ruta[k][0] - x) - theta)
        if abs(error) > self.tol_ang:
            self.girar(cmd, error)
            return
        if self.frente > self.distancia(k):
            self.i = self.j
            self.reingreso = self.j
            self.bloqueado = False
            self.fase = 'avanzar'
            self.get_logger().info(f'Regresa a la ruta en el punto {k}')
            return
        self.j = self.j + 1  # camino ocupado, prueba el siguiente

    def leer_ruta(self):
        # Lee el CSV x,y,theta,codigo,frente,izq,der (la primera linea es el
        # encabezado); un CSV viejo sin las lecturas de ToF tambien sirve
        ruta = []
        try:
            with open(self.archivo, encoding='utf-8') as f:
                lineas = f.read().splitlines()
            for linea in lineas[1:]:
                datos = linea.split(',')
                punto = [float(datos[0]), float(datos[1]),
                         float(datos[2]), datos[3].strip()]
                # Lecturas frente, izq, der; None si estan vacias o no hay
                for n in range(4, 7):
                    valor = None
                    if n < len(datos) and datos[n].strip():
                        valor = float(datos[n])
                    punto.append(valor)
                ruta.append(punto)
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

        venia_en_ronda = self.ronda
        if self.ronda:
            self.get_logger().info('Ronda interrumpida por orden nueva')
            finalizar_ronda()
            self.ronda = False
            self.avisar_ronda()
        reanudar_registros()  # orden nueva: los nodos vuelven a atender
        self.ruta = ruta

        # Robot real: se coloco en el inicio, la odometria no se entero.
        # Si venia una ronda (reiniciarla a media ruta) el robot no esta en
        # el inicio: se queda la odometria y vuelve al inicio por la ruta
        if orden == 'RONDA' and self.alinear_inicio and not venia_en_ronda:
            self.alinear_con_inicio(ruta)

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
            self.avisar_ronda()
            iniciar_ronda()
        else:
            self.tramos = [self.tramo(actual, codigos.index(orden))]
        self.get_logger().info(f'Orden {orden} desde el punto {actual}')
        self.siguiente()

    def grabando_cb(self, msg):
        self.grabando = msg.data

    def joy_cb(self, msg):
        presionado = False
        if 0 <= self.boton_iniciar < len(msg.buttons):
            presionado = msg.buttons[self.boton_iniciar] == 1
        if presionado and not self.boton_ant:
            self.iniciar_con_boton()
        self.boton_ant = presionado

    def iniciar_con_boton(self):
        if self.grabando:
            self.get_logger().warn('Boton ignorado: se esta grabando')
            return
        if self.ronda:
            self.get_logger().warn('Boton ignorado: ya va una ronda')
            return
        orden = String()
        orden.data = 'RONDA'
        self.orden_cb(orden)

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
        self.bloqueado = False
        self.atorado = False
        self.intentos = 0
        self.reingreso = -1
        if self.tramos:
            self.camino = self.tramos.pop(0)
            self.i = 0
            self.fase = 'avanzar'
            return
        self.fase = 'quieto'
        if self.ronda:
            self.ronda = False
            self.avisar_ronda()
            finalizar_ronda()
            self.get_logger().info('Ronda terminada')

    def valido(self, valor):
        # Lectura de ToF utilizable: hay dato y no es inf ni -inf
        return valor is not None and math.isfinite(valor)

    def anclar(self, cmd):
        # Repite frente a la maquina las lecturas de ToF grabadas y corrige
        # /odom con la pose grabada de la maquina
        x, y, theta, codigo, frente, izq, der = self.ruta[self.camino[-1]]
        if self.ahora() - self.ancla_desde > self.tiempo_anclar:
            registrar_evento('ANCLAJE_FALLIDO', f'{codigo} tiempo agotado, '
                             'sigue sin corregir')
            self.get_logger().warn(f'Anclaje en {codigo}: tiempo agotado, '
                                   'sigue sin corregir')
            self.llegada(codigo)
            return
        usados = ''
        # a. Angulo: la diferencia izq - der igual a la grabada
        if (self.valido(izq) and self.valido(der)
                and self.valido(self.izquierda)
                and self.valido(self.derecha)):
            error = (self.izquierda - self.derecha) - (izq - der)
            if abs(error) > self.tol_lados:
                # Girar a la izquierda alarga el izquierdo y acorta el derecho
                self.girar(cmd, -error)
                return
            usados = 'lados'
        # b. Distancia: el frontal igual al grabado
        if self.valido(frente) and self.valido(self.frente):
            error = self.frente - frente
            if abs(error) > self.tol_frente:
                cmd.linear.x = max(-self.vel_anclar,
                                   min(self.vel_anclar, error))
                return
            usados = usados + ' frente'
        if not usados:
            return  # los ToF no ven la maquina: espera hasta el limite
        # c. Correccion: la pose cruda actual corresponde a la grabada.
        # El angulo solo se corrige si las dos diagonales vieron la
        # maquina; si no, se deja el que ya habia
        ox, oy, oth = self.crudo
        if 'lados' in usados:
            dth = self.angulo(theta - oth)
        else:
            dth = self.corr[2]
        c = math.cos(dth)
        s = math.sin(dth)
        self.corr = (x - (c * ox - s * oy), y - (s * ox + c * oy), dth)
        self.pose = self.corregir(self.crudo)
        dx, dy, dth = self.corr
        registrar_evento('ANCLAJE', f'{codigo} dx={dx:.3f} dy={dy:.3f} '
                         f'dtheta={math.degrees(dth):.2f} grados '
                         f'({usados.strip()})')
        self.get_logger().info(
            f'Anclaje en {codigo} ({usados.strip()}): dx={dx:.3f} '
            f'dy={dy:.3f} dtheta={math.degrees(dth):.2f} grados, pose '
            f'cruda x={ox:.3f} y={oy:.3f} theta={oth:.3f}')
        self.llegada(codigo)

    def llegada(self, codigo):
        # Parado en la maquina: registra y espera (RONDA) o se queda quieto
        px, py, pth = self.pose
        registrar_evento('LLEGADA', f'{codigo} x={px:.3f} y={py:.3f} '
                         f'theta={pth:.3f}')
        self.get_logger().info(f'Llegada a {codigo} x={px:.3f} '
                               f'y={py:.3f} theta={pth:.3f}')
        self.pub_llegada.publish(String(data=codigo))
        self.fase = 'quieto'
        if self.ronda:
            self.fase = 'espera'
            self.hasta = self.ahora() + self.espera
        self.maquina = codigo
        self.confirmado = False

    def girar(self, cmd, error):
        # Giro proporcional al error, recortado a la velocidad maxima
        cmd.angular.z = max(-self.vel_angular,
                            min(self.vel_angular, self.ganancia * error))

    def rampa(self, antes, despues, acel):
        # Limita el cambio de velocidad en un periodo de control
        paso = acel * self.periodo
        return max(antes - paso, min(antes + paso, despues))

    def control(self):
        cmd = Twist()  # cero cuando esta quieto
        if self.pose is not None:
            self.paso(cmd)
        cmd.linear.x = self.rampa(self.ultimo.linear.x, cmd.linear.x,
                                  self.acel_lineal)
        cmd.angular.z = self.rampa(self.ultimo.angular.z, cmd.angular.z,
                                   self.acel_angular)
        self.ultimo = cmd
        self.pub.publish(cmd)

    def paso(self, cmd):
        if self.fase == 'espera':
            if self.ahora() >= self.hasta:
                self.siguiente()
            return

        if self.fase == 'lado':
            self.hacerse_a_un_lado(cmd)
            return

        if self.fase == 'buscar':
            self.buscar(cmd)
            return

        if self.fase == 'anclar':
            self.anclar(cmd)  # sin obstaculo(): la maquina esta enfrente
            return

        if self.fase == 'avanzar':
            # Salta los puntos ya alcanzados (incluye giros en el lugar)
            while (self.i < len(self.camino) - 1
                   and self.distancia(self.camino[self.i]) < self.tol_dist):
                self.i += 1
            # Ya paso el punto donde regreso: puede volver a rodear
            if self.i > self.reingreso:
                self.intentos = 0
                self.atorado = False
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
            x, y, theta, codigo, frente, izq, der = self.ruta[self.camino[-1]]
            error = self.angulo(theta - self.pose[2])
            if abs(error) > self.tol_ang:
                self.girar(cmd, error)
                return
            if not codigo:
                self.siguiente()
                return
            # Maquina con lecturas de ToF grabadas: primero se ancla
            if self.valido(frente) or (self.valido(izq)
                                       and self.valido(der)):
                self.fase = 'anclar'
                self.ancla_desde = self.ahora()
                return
            self.llegada(codigo)


def main(args=None):
    instalar_ctrl_c()
    rclpy.init(args=args)
    node = SeguirRuta()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass  # Ctrl+C
    finally:
        if node.ronda:
            finalizar_ronda()  # no dejar la ronda abierta al apagar
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
