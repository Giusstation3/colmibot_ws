"""
Avisa de los peligros que ve la camara con la API Gemini Decisions.

Entrada: /image_raw (sensor_msgs/Image)
Salida:  un aviso en la terminal y un evento PELIGRO en
         ~/colmibot_datos/eventos.log, igual que CHOQUE. El panel web
         muestra ese archivo, asi que ahi tambien aparece.

Cada intervalo_s toma el ultimo cuadro y le hace las seis preguntas de
peligros (humo, llamas, persona, obstaculo, derrame y pieza) en una sola
llamada. Un peligro se avisa cuando aparece y, si sigue ahi, se vuelve a
avisar cada enfriamiento_s. No mueve el robot ni frena nada.

Por defecto solo vigila mientras hay una ronda activa. La llave de la
API se lee de GEMINI_API_KEY o de ~/.gemini_key (ver decisiones.py).
"""
import threading
import time
import urllib.error

from colmibot_camara.decisiones import (
    CONFIANZA_MIN, leer_llave, PELIGROS, preguntar)
from colmibot_camara.fotos_ronda import ronda_activa
from colmibot_datos.apagado import instalar_ctrl_c
from colmibot_datos.registro import registrar_evento
import cv2
from cv_bridge import CvBridge
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image


class DecisionesVision(Node):

    def __init__(self, llave):
        super().__init__('decisiones_vision')
        self.declare_parameter('topico_imagen', '/image_raw')
        self.declare_parameter('intervalo_s', 5.0)
        self.declare_parameter('enfriamiento_s', 30.0)
        self.declare_parameter('solo_durante_ronda', True)
        self.declare_parameter('confianza_min', CONFIANZA_MIN)
        p = self.get_parameter
        self.intervalo = p('intervalo_s').value
        self.enfriamiento = p('enfriamiento_s').value
        self.solo_ronda = p('solo_durante_ronda').value
        self.confianza_min = p('confianza_min').value

        self.llave = llave
        self.bridge = CvBridge()
        self.ultima_imagen = None
        self.ocupado = False  # hay una pregunta en camino a Google
        self.avisados = {}  # peligro -> hora (s) del ultimo aviso

        self.create_subscription(
            Image, p('topico_imagen').value, self.imagen_cb, 10)
        self.create_timer(self.intervalo, self.revisar)
        self.get_logger().info(
            f'Decisiones listo: revisa la camara cada {self.intervalo:.0f} s'
            + (' durante la ronda' if self.solo_ronda else ''))

    def imagen_cb(self, msg):
        self.ultima_imagen = msg

    def revisar(self):
        if self.ocupado or self.ultima_imagen is None:
            return
        if self.solo_ronda and ronda_activa() is None:
            return
        frame = self.bridge.imgmsg_to_cv2(self.ultima_imagen,
                                          desired_encoding='bgr8')
        ok, jpeg = cv2.imencode('.jpg', frame)
        if not ok:
            return
        # La llamada tarda alrededor de un segundo: va en otro hilo para no
        # detener el resto del nodo
        self.ocupado = True
        threading.Thread(target=self.preguntar, args=(jpeg.tobytes(),),
                         daemon=True).start()

    def preguntar(self, jpeg):
        try:
            respuesta = preguntar(self.llave, jpeg, 'image/jpeg', PELIGROS)
            self.avisar(respuesta['answers'])
        except urllib.error.HTTPError as error:
            self.get_logger().warn(
                f'Google rechazo la peticion (HTTP {error.code})',
                throttle_duration_sec=30.0)
        except (OSError, ValueError, KeyError) as error:
            self.get_logger().warn(f'Sin respuesta de Google: {error}',
                                   throttle_duration_sec=30.0)
        finally:
            self.ocupado = False

    def avisar(self, respuestas):
        ahora = time.monotonic()
        for nombre, r in respuestas.items():
            if r['confidence'] < self.confianza_min:
                self.get_logger().info(
                    f'{nombre}: dudoso (confianza {r["confidence"]:.2f})',
                    throttle_duration_sec=30.0)
                continue
            if r['noul'] < 0.5:
                self.avisados.pop(nombre, None)  # ya no esta
                continue
            if ahora - self.avisados.get(nombre, -1e9) < self.enfriamiento:
                continue
            self.avisados[nombre] = ahora
            registrar_evento('PELIGRO', f'{nombre} P={r["noul"]:.2f}')
            self.get_logger().warn(
                f'Peligro: {nombre} (P={r["noul"]:.2f}, '
                f'confianza {r["confidence"]:.2f})')


def main(args=None):
    instalar_ctrl_c()
    llave = leer_llave()
    if not llave:
        print('No hay llave de Gemini. Poner GEMINI_API_KEY o guardarla en '
              '~/.gemini_key (con chmod 600).')
        return 1
    rclpy.init(args=args)
    nodo = DecisionesVision(llave)
    try:
        rclpy.spin(nodo)
    except KeyboardInterrupt:
        pass
    finally:
        nodo.destroy_node()
        rclpy.try_shutdown()
    return 0
