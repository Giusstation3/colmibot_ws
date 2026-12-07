"""R4: nodo que vigila el audio y avisa de sonidos anormales

Publica la alerta en /alerta_sonido (std_msgs/String) y la registra con
registrar_evento('SONIDO_ANORMAL', ...).

Modos (parametro modo):
    ''        vigila todo el tiempo contra una sola linea base
    grabar    primer recorrido: al llegar un codigo graba la linea base
              de esa maquina
    detectar  rondas siguientes: al llegar un codigo escucha y compara
              contra la linea base de esa maquina
Uso:
    ros2 run colmibot_datos detector_sonido
    ros2 run colmibot_datos detector_sonido --ros-args -p modo:=grabar
    ros2 run colmibot_datos detector_sonido --ros-args -p modo:=detectar
Con un WAV en vez del microfono (en grabar y detectar se lee desde el
inicio en cada maquina):
    ... --ros-args -p fuente:=prueba.wav
Con carpeta_audio, en modo detectar cada maquina usa su propio WAV
(anormal_M-01.wav, ...) de esa carpeta, o fuente si no existe:
    ... -p modo:=detectar -p fuente:=normal.wav -p carpeta_audio:=audio/
"""
import os
import queue
import time

from colmibot_datos.apagado import instalar_ctrl_c
import numpy as np
import rclpy
from rclpy.node import Node
from std_msgs.msg import String

from colmibot_datos import sonido
from colmibot_datos.maquinas import cargar_maquinas
from colmibot_datos.registro import (carpeta_datos, en_silencio,
                                     registrar_evento)


def ruta_base_maquina(maquina):
    return os.path.join(carpeta_datos(), 'lineas_base', f'{maquina}.json')


class DetectorSonido(Node):

    def __init__(self):
        super().__init__('detector_sonido')
        self.declare_parameter('fuente', 'micro')  # 'micro' o ruta de un WAV
        self.declare_parameter('dispositivo', '')
        self.declare_parameter('linea_base', '')
        self.declare_parameter('umbral', 4.0)
        self.declare_parameter('enfriamiento_s', 5.0)
        self.declare_parameter('modo', '')  # '', 'grabar' o 'detectar'
        self.declare_parameter('duracion_s', 10.0)
        self.declare_parameter('intervalo_misma_maquina', 60.0)
        self.declare_parameter('topico_codigo', '/codigo_detectado')
        self.declare_parameter('carpeta_audio', '')  # anormal_<MAQUINA>.wav

        self.modo = self.get_parameter('modo').value
        if self.modo not in ('', 'grabar', 'detectar'):
            raise RuntimeError('modo debe ser grabar o detectar')
        self.umbral = float(self.get_parameter('umbral').value)
        self.enfriamiento = float(self.get_parameter('enfriamiento_s').value)
        self.duracion = float(self.get_parameter('duracion_s').value)
        if self.modo == 'grabar' and self.duracion < 5.0:
            raise RuntimeError('Para grabar, duracion_s debe ser al menos 5')
        self.ultima_alerta = -1e9
        self.pub = self.create_publisher(String, '/alerta_sonido', 10)
        self.cola = queue.Queue(maxsize=20)
        self.stream = None
        self.base = None
        self.maquina = None  # maquina que se esta escuchando
        self.capturadas = []
        self.ultima_visita = {}

        fuente = self.get_parameter('fuente').value
        self.es_micro = fuente == 'micro'
        self.ventana_s = sonido.VENTANA_S
        self.fs = sonido.FS
        if not self.es_micro:
            self.audio, self.fs = sonido.leer_wav(os.path.expanduser(fuente))

        if not self.modo:
            ruta_base = (self.get_parameter('linea_base').value
                         or sonido.ruta_linea_base())
            try:
                self.base = sonido.cargar_linea_base(ruta_base)
            except FileNotFoundError:
                raise RuntimeError(
                    f'No hay linea base en {ruta_base}. Primero corre: '
                    'ros2 run colmibot_datos grabar_linea_base')
            if self.es_micro:
                self.fs = self.base['fs']
                self.ventana_s = self.base['ventana_s']
            elif self.fs != self.base['fs']:
                raise RuntimeError(
                    f'El WAV es de {self.fs} Hz y la linea base de '
                    f'{self.base["fs"]} Hz')

        if self.es_micro:
            self._abrir_microfono()
            self.timer = self.create_timer(0.1, self._procesar_cola)
        else:
            self.ventanas = sonido.ventanas(self.audio, self.fs, self.ventana_s)
            self.timer = self.create_timer(self.ventana_s, self._siguiente)

        if self.modo:
            self.maquinas = cargar_maquinas()
            self.create_subscription(
                String, self.get_parameter('topico_codigo').value,
                self.codigo_cb, 10)
            self.get_logger().info(
                f'Modo {self.modo} (fuente: {fuente}): espera codigos')
        else:
            self.get_logger().info(
                f'Vigilando audio (fuente: {fuente}, umbral: {self.umbral})')

    def _abrir_microfono(self):
        import sounddevice as sd  # requiere libportaudio2
        dispositivo = self.get_parameter('dispositivo').value or None
        if dispositivo and dispositivo.isdigit():
            dispositivo = int(dispositivo)

        def llegada(datos, cuadros, tiempo, estado):
            try:
                self.cola.put_nowait(datos[:, 0].astype(np.float64).copy())
            except queue.Full:
                pass

        self.stream = sd.InputStream(
            samplerate=self.fs, channels=1, dtype='float32',
            blocksize=int(self.fs * self.ventana_s), device=dispositivo,
            callback=llegada)
        self.stream.start()

    def codigo_cb(self, msg):
        if en_silencio():
            self.get_logger().info(
                'Ronda terminada: no atiende codigos hasta la '
                'siguiente orden', throttle_duration_sec=30.0)
            return
        maquina = msg.data.strip().upper()
        if maquina not in self.maquinas or self.maquina is not None:
            return
        espera = self.get_parameter('intervalo_misma_maquina').value
        if time.monotonic() - self.ultima_visita.get(maquina, -1e9) < espera:
            return
        if self.modo == 'detectar':
            try:
                self.base = sonido.cargar_linea_base(ruta_base_maquina(maquina))
            except FileNotFoundError:
                self.get_logger().warn(
                    f'{maquina}: sin linea base, corre antes el modo grabar')
                self.ultima_visita[maquina] = time.monotonic()
                return
            if self.base['fs'] != self.fs:
                self.get_logger().warn(
                    f'{maquina}: la linea base es de otra frecuencia')
                self.ultima_visita[maquina] = time.monotonic()
                return
        # Se descarta el audio anterior a la llegada
        while not self.cola.empty():
            self.cola.get_nowait()
        if not self.es_micro:
            self.ventanas = sonido.ventanas(
                self._audio_de(maquina), self.fs, self.ventana_s)
        self.capturadas = []
        self.ultima_alerta = -1e9
        self.maquina = maquina
        self.get_logger().info(f'{maquina}: escuchando {self.duracion:.0f} s')

    def _audio_de(self, maquina):
        """Audio de la maquina: su WAV de carpeta_audio (solo al detectar) o fuente."""
        carpeta = self.get_parameter('carpeta_audio').value
        if self.modo == 'detectar' and carpeta:
            ruta = os.path.join(os.path.expanduser(carpeta),
                                f'anormal_{maquina}.wav')
            if os.path.exists(ruta):
                audio, fs = sonido.leer_wav(ruta)
                if fs == self.fs:
                    return audio
                self.get_logger().warn(f'{ruta}: frecuencia distinta, se usa fuente')
        return self.audio

    def _procesar_cola(self):
        while not self.cola.empty():
            self._recibir(self.cola.get_nowait())

    def _siguiente(self):
        if self.modo and self.maquina is None:
            return
        try:
            ventana = next(self.ventanas)
        except StopIteration:
            if self.modo:
                self._terminar()
            else:
                self.get_logger().info('Fin del archivo de audio')
                self.timer.cancel()
            return
        self._recibir(ventana)

    def _recibir(self, ventana):
        if not self.modo:
            self._analizar(ventana)
            return
        if self.maquina is None:
            return
        self.capturadas.append(ventana)
        if self.modo == 'detectar':
            self._analizar(ventana)
        if len(self.capturadas) >= round(self.duracion / self.ventana_s):
            self._terminar()

    def _terminar(self):
        maquina = self.maquina
        if self.modo == 'grabar':
            try:
                base = sonido.calcular_linea_base(
                    np.concatenate(self.capturadas), self.fs, self.ventana_s)
            except ValueError as error:
                self.get_logger().warn(f'{maquina}: {error}')
            else:
                ruta = ruta_base_maquina(maquina)
                os.makedirs(os.path.dirname(ruta), exist_ok=True)
                sonido.guardar_linea_base(base, ruta)
                self.get_logger().info(f'{maquina}: linea base guardada en {ruta}')
        else:
            self.get_logger().info(f'{maquina}: fin de la escucha')
        self.ultima_visita[maquina] = time.monotonic()
        self.maquina = None

    def _analizar(self, ventana):
        vec = sonido.caracteristicas(ventana, self.fs)
        valor, i = sonido.puntaje(vec, self.base)
        if valor <= self.umbral:
            return
        ahora = time.monotonic()
        if ahora - self.ultima_alerta < self.enfriamiento:
            return
        self.ultima_alerta = ahora
        detalle = sonido.describir(vec, self.base, i, valor)
        if self.maquina:
            detalle = f'{self.maquina}: {detalle}'
        self.pub.publish(String(data=detalle))
        registrar_evento('SONIDO_ANORMAL', detalle)
        self.get_logger().warn(f'Sonido anormal: {detalle}')

    def destroy_node(self):
        if self.stream is not None:
            self.stream.stop()
            self.stream.close()
        super().destroy_node()


def main(args=None):
    instalar_ctrl_c()
    rclpy.init(args=args)
    try:
        nodo = DetectorSonido()
    except RuntimeError as error:
        print(f'ERROR: {error}')
        rclpy.shutdown()
        return
    try:
        rclpy.spin(nodo)
    except KeyboardInterrupt:
        pass
    finally:
        nodo.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
