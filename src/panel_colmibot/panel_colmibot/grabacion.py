"""Graba la ruta del robot real con grabar_ruta (no mueve el robot)."""
import os
import shutil
import signal
import subprocess
import threading
import time


class Grabacion:
    """El proceso grabar_ruta que arranco el panel."""

    def __init__(self, datos):
        self.datos = datos
        self.carpeta = os.path.join(datos, 'rutas')
        self.candado = threading.Lock()
        self.proc = None
        self.mensaje = ''

    def propia(self):
        with self.candado:
            if self.proc is not None and self.proc.poll() is not None:
                self.proc = None
                self.mensaje = ('La grabacion se cerro sola: revisa '
                                'rutas/grabar_ruta.log')
            return self.proc is not None

    def iniciar(self, nodos, hay_odom):
        if self.propia() or nodos['grabando']:
            self.mensaje = 'Ya se esta grabando.'
            return
        if not hay_odom:  # grabar_ruta borra la ruta al arrancar
            self.mensaje = 'No llega /odom: no se graba y la ruta no se toca.'
            return
        with self.candado:
            if self.proc is not None:
                return
            copia = self.respaldar()
            with open(os.path.join(self.carpeta, 'grabar_ruta.log'), 'w') as log:
                self.proc = subprocess.Popen(
                    ['ros2', 'run', 'colmibot_puente', 'grabar_ruta'],
                    stdout=log, stderr=subprocess.STDOUT,
                    env=dict(os.environ, COLMIBOT_DATOS=self.datos),
                    start_new_session=True)
            self.mensaje = f'Copia de la ruta anterior: {copia}.' if copia else ''
            if not nodos['lector']:
                self.mensaje += ' Lector de codigos apagado: no se marcan maquinas.'

    def respaldar(self):
        os.makedirs(self.carpeta, exist_ok=True)
        ruta = os.path.join(self.carpeta, 'ronda.csv')
        if not os.path.exists(ruta):
            return ''
        copia = time.strftime('ronda_%Y-%m-%d_%H-%M-%S.csv')
        shutil.copy2(ruta, os.path.join(self.carpeta, copia))
        return copia

    def terminar(self):
        with self.candado:
            if self.proc is None:
                return
            try:  # Ctrl+C a ros2 run y a grabar_ruta
                os.killpg(self.proc.pid, signal.SIGINT)
                self.proc.wait(timeout=10)
            except ProcessLookupError:
                pass
            except subprocess.TimeoutExpired:
                os.killpg(self.proc.pid, signal.SIGKILL)
                self.proc.wait()
            self.proc = None
            self.mensaje = 'Grabacion terminada.'
