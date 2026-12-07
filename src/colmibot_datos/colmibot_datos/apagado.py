"""
Ctrl+C repetido sin romper el cierre del nodo.

La terminal y ros2 launch mandan cada uno un SIGINT a cada nodo. Si la
segunda senal llega mientras el nodo cierra (destroy_node,
finalizar_ronda), Python levanta otro KeyboardInterrupt y el nodo muere
con traceback. Aqui la primera senal levanta KeyboardInterrupt y las
siguientes se ignoran.
"""
import signal

_cierre = False


def _una_vez(signum, frame):
    global _cierre
    _cierre = True
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    raise KeyboardInterrupt


def instalar_ctrl_c():
    """Instala el manejador; llamar antes de rclpy.init()."""
    signal.signal(signal.SIGINT, _una_vez)


def en_cierre():
    """Dice si ya llego el primer Ctrl+C."""
    return _cierre
