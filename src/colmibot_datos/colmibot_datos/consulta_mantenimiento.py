"""R7 en la ronda: consulta y actualiza el mantenimiento al escanear

Entradas:
    /codigo_detectado (std_msgs/String), por ejemplo "M-03"
    /codigo_completo  (std_msgs/String), por ejemplo "M-03|20261130"
Salida: mensaje en la terminal y evento MANTENIMIENTO en eventos.log

Registra una vez por visita: primero la consulta y despues la fecha que
trae el codigo. Es visita nueva si la maquina se dejo de ver durante
intervalo_misma_maquina segundos o si empezo otra ronda.

Uso:
    ros2 run colmibot_datos consulta_mantenimiento
"""
import os
import time
from datetime import datetime

import rclpy
from rclpy.node import Node
from std_msgs.msg import String

from colmibot_datos.apagado import instalar_ctrl_c
from colmibot_datos.mantenimiento import consultar, registrar
from colmibot_datos.registro import (carpeta_datos, en_silencio,
                                     registrar_evento)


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


def ronda_en_curso():
    """Carpeta de la ronda activa, o None si no hay ronda."""
    try:
        ruta = os.path.join(carpeta_datos(), 'ronda_actual.txt')
        with open(ruta, encoding='utf-8') as f:
            return f.read().strip() or None
    except FileNotFoundError:
        return None


class ConsultaMantenimiento(Node):

    def __init__(self):
        super().__init__('consulta_mantenimiento')
        self.declare_parameter('topico_codigo', '/codigo_detectado')
        self.declare_parameter('topico_completo', '/codigo_completo')
        self.declare_parameter('intervalo_misma_maquina', 10.0)
        self.ultima_vista = {}  # maquina -> hora de la ultima lectura
        self.ronda = {}         # maquina -> ronda de su ultima visita
        self.registrada = {}    # maquina -> fecha ya procesada en la visita
        self.invalidos = {}     # texto invalido -> hora del ultimo aviso
        self.create_subscription(
            String, self.get_parameter('topico_codigo').value, self.codigo_cb, 10)
        self.create_subscription(
            String, self.get_parameter('topico_completo').value,
            self.completo_cb, 10)
        self.get_logger().info('Mantenimiento listo: espera codigos')

    def _intervalo(self):
        return self.get_parameter('intervalo_misma_maquina').value

    def _ver(self, maquina):
        """Anota la lectura y, si empieza una visita, consulta la maquina."""
        ahora = time.monotonic()
        ronda = ronda_en_curso()
        nueva = (ahora - self.ultima_vista.get(maquina, -1e9) >= self._intervalo()
                 or (ronda is not None and ronda != self.ronda.get(maquina)))
        self.ultima_vista[maquina] = ahora
        if not nueva:
            return
        self.ronda[maquina] = ronda
        self.registrada.pop(maquina, None)
        fecha, mensaje = consultar(maquina)
        if fecha is None:
            self.get_logger().warn(mensaje)
        else:
            self.get_logger().info(mensaje)
        registrar_evento('MANTENIMIENTO', mensaje)

    def codigo_cb(self, msg):
        if en_silencio():
            self.get_logger().info(
                'Ronda terminada: no atiende codigos hasta la '
                'siguiente orden', throttle_duration_sec=30.0)
            return
        maquina = msg.data.strip().upper()
        if maquina:
            self._ver(maquina)

    def completo_cb(self, msg):
        if en_silencio():
            self.get_logger().info(
                'Ronda terminada: no atiende codigos hasta la '
                'siguiente orden', throttle_duration_sec=30.0)
            return
        texto = msg.data.strip().upper()
        if not texto:
            return
        datos = separar(texto)
        if datos is None:
            ahora = time.monotonic()
            if ahora - self.invalidos.get(texto, -1e9) >= self._intervalo():
                self.invalidos[texto] = ahora
                self.get_logger().warn(
                    f'AVISO: codigo con formato invalido "{texto}"')
            return
        maquina, fecha = datos
        self._ver(maquina)  # asegura que la consulta quede antes
        if self.registrada.get(maquina) == fecha:
            return
        self.registrada[maquina] = fecha
        ok, mensaje = registrar(maquina, fecha)
        if not ok:
            self.get_logger().warn(mensaje)
            return
        self.get_logger().info(mensaje)
        registrar_evento('MANTENIMIENTO', mensaje)


def main(args=None):
    instalar_ctrl_c()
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
