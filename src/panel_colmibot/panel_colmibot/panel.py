"""Panel web de COLMIBOT: lanza la simulacion y manda ordenes con botones."""
from collections import deque
import csv
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time

from ament_index_python.packages import get_package_share_directory
from panel_colmibot import evidencia
from panel_colmibot.avance import Avance, escuchar
import rclpy
from rclpy.signals import SignalHandlerOptions

PUERTO = 8765
# Procesos de una ronda en simulacion (el panel no coincide con el patron)
PATRON = ('gz sim|ruby.*gz|ros2 topic pub|lib/colmibot|parameter_bridge'
          '|ros2 launch (colmibot|robot_description)|robot_state_publisher'
          '|web_video_server|joy_node|joy_robot_teleop')
ANSI = re.compile(r'\x1b\[[0-9;]*m')
MAQUINAS = ('M-01', 'M-02', 'M-03')
# Si alguno corre, es el robot real: el panel no mata nada
ROBOT_REAL = 'puente_esp32|ronda_real|camara_opencv|camara.launch'
# Lo que se vigila con el robot real
NODOS = {
    'puente': 'lib/colmibot_puente/puente_esp32',
    'camara': 'lib/colmibot_camara/camara_opencv',
    'video': 'lib/web_video_server/web_video_server',
    'grabando': 'lib/colmibot_puente/grabar_ruta',
    'ronda': 'lib/colmibot_puente/seguir_ruta',
    'lector': 'lib/colmibot_camara/lector_codigos',
    'control': 'lib/joy/joy_node',
}


class Panel:
    """Simulacion lanzada desde el panel, o vista del robot real."""

    def __init__(self, datos, real=False):
        self.datos = datos
        self.real = real
        self.aviso = ''  # ultimo aviso del panel real
        self.candado = threading.RLock()
        self.urgente = threading.Event()  # se pidio "Detener todo"
        self.proc = None
        self.avance = None
        self.salida = deque(maxlen=200)
        self.reiniciar('Lista para lanzar.')

    def reiniciar(self, mensaje):
        self.fase = 'apagado'
        self.mensaje = mensaje
        self.listos = set()
        self.llegadas = []
        self.orden = None
        self.sin_clip = set()
        self.usada = False  # ya hubo una ronda en este Gazebo
        self.modo = None  # modo de sonido de la simulacion abierta

    def puntos_ruta(self):
        try:
            with open(os.path.join(self.datos, 'rutas', 'ronda.csv')) as f:
                return max(0, sum(1 for _ in f) - 1)
        except OSError:
            return 0

    def ruta_guardada(self):
        """Maquinas marcadas en ronda.csv y cuando se guardo."""
        archivo = os.path.join(self.datos, 'rutas', 'ronda.csv')
        try:
            with open(archivo, encoding='utf-8') as f:
                codigos = [x['codigo'] for x in csv.DictReader(f)
                           if x.get('codigo')]
            hora = time.localtime(os.path.getmtime(archivo))
        except OSError:
            return [], ''
        return codigos, time.strftime('%d/%m %H:%M', hora)

    def nodos(self):
        vivos = self.procesos()
        return {nombre: any(ruta in x for x in vivos)
                for nombre, ruta in NODOS.items()}

    def seguir_desde(self):
        """Hora (epoch) en que arranco seguir_ruta; None si no corre."""
        res = subprocess.run(['pgrep', '-f', NODOS['ronda']],
                             capture_output=True, text=True)
        edades = []
        for pid in res.stdout.split():
            ps = subprocess.run(['ps', '-o', 'etimes=', '-p', pid],
                                capture_output=True, text=True)
            if ps.stdout.strip().isdigit():
                edades.append(int(ps.stdout))
        return time.time() - max(edades) if edades else None

    def estado_ronda(self, ronda):
        """'en_curso', 'interrumpida' o None.

        Manda /en_ronda de seguir_ruta. Si no llega (version vieja), una
        ronda sin FIN_RONDA solo sigue si el seguir_ruta que corre ya estaba
        antes de que empezara; si no (apagon, reinicio), se corto.
        """
        aviso = self.avance.estado_en_ronda() if self.avance else None
        if aviso:
            return 'en_curso'
        if not ronda['ronda'] or ronda['terminada']:
            return None
        if aviso is False:
            return 'interrumpida'
        try:
            inicio = datetime.strptime(ronda['ronda'],
                                       '%Y-%m-%d_%H-%M-%S').timestamp()
        except ValueError:
            return 'interrumpida'
        desde = self.seguir_desde()
        if desde is None or desde > inicio + 2:  # 2 s de margen
            return 'interrumpida'
        return 'en_curso'

    def grabar(self, orden):
        """Empieza o termina la grabacion del grabar_ruta del servicio."""
        a = self.avance
        grabando = a.estado_grabacion() if a else None
        if grabando is None:
            self.aviso = 'grabar_ruta no responde: no se manda nada.'
        elif orden == 'empezar' and not a.control():
            self.aviso = 'Conecta el control: sin el no se puede manejar.'
        elif orden == 'empezar' and a.estado_en_ronda():
            self.aviso = 'Va una ronda: no se graba (sobrescribiria la ruta).'
        elif orden == 'empezar' and not a.hay_odom():
            self.aviso = 'No llega /odom: no se graba.'
        elif grabando == (orden == 'empezar'):
            self.aviso = ('Ya esta grabando.' if grabando
                          else 'No se esta grabando.')
        else:
            a.ordenar_grabacion(orden)
            self.aviso = ('Grabando: la ruta anterior se guarda con la fecha.'
                          if orden == 'empezar' else 'Ruta guardada.')

    def ronda(self):
        """Inicia la ronda: manda RONDA y libera el paro."""
        a = self.avance
        if a.estado_paro() is None:
            self.aviso = ('arbitro no avisa /paro (servicio sin actualizar): '
                          'no se inicia desde el panel.')
        elif a.estado_grabacion():
            self.aviso = 'Se esta grabando: termina la grabacion primero.'
        elif not a.hay_odom():
            self.aviso = 'No llega /odom: no se inicia la ronda.'
        elif not self.puntos_ruta():
            self.aviso = 'No hay ruta grabada.'
        else:
            a.iniciar_ronda()
            self.aviso = 'Ronda iniciada. Detener activa el paro.'

    def parar(self):
        if self.avance.estado_paro() is None:
            self.aviso = 'arbitro no avisa /paro: usa B en el control.'
            return
        self.avance.ordenar_paro('parar')
        self.aviso = 'Paro activado.'

    def estado_real(self):
        marcadas, fecha = self.ruta_guardada()
        a = self.avance
        if a:
            a.refrescar()
            a.consulta()  # la pagina sigue abierta: late /panel_vivo
        ronda = self.estado_ronda(evidencia.ultima_ronda(self.datos))
        return {
            'real': True, 'datos': self.datos, 'puntos': self.puntos_ruta(),
            'marcadas': marcadas, 'fecha': fecha,
            'avance': a and a.resumen(), 'nodos': self.nodos(),
            'grabando': a.estado_grabacion() if a else None,
            'control': bool(a) and a.control(),
            'paro': a.estado_paro() if a else None,
            'en_ronda': ronda == 'en_curso',
            'interrumpida': ronda == 'interrumpida',
            'aviso': self.aviso,
        }

    def estado(self):
        if self.real:
            return self.estado_real()
        with self.candado:
            murio = self.proc is not None and self.proc.poll() is not None
            if murio and self.fase != 'cerrando':
                self.proc = None
                self.reiniciar('La simulacion se cerro sola: revisa la salida.')
            return {
                'fase': self.fase, 'mensaje': self.mensaje,
                'llegadas': self.llegadas, 'orden': self.orden,
                'usada': self.usada, 'puntos': self.puntos_ruta(),
                'datos': self.datos, 'salida': list(self.salida)[-80:],
                'avance': self.avance and self.avance.resumen(),
                'modo': self.modo, 'bases': self.hay_bases(),
            }

    def hay_bases(self):
        return all(os.path.exists(os.path.join(
            self.datos, 'lineas_base', f'{m}.json')) for m in MAQUINAS)

    def procesos(self):
        res = subprocess.run(['pgrep', '-af', PATRON],
                             capture_output=True, text=True)
        propios = (str(os.getpid()), str(os.getppid()))
        return [x for x in res.stdout.splitlines()
                if x.split()[0] not in propios and not re.search('panel_colmibot|apport', x)]

    def robot_real(self):
        return any(re.search(ROBOT_REAL, x) for x in self.procesos())

    def revisar(self):
        viejos = self.procesos()
        with self.candado:
            self.salida.append(f'--- procesos de ronda: {len(viejos)} ---')
            self.salida.extend(viejos)
            self.mensaje = (f'Hay {len(viejos)} procesos de ronda (ver salida).'
                            if viejos else 'No hay procesos viejos.')

    def falta_para_lanzar(self, modo):
        if not self.puntos_ruta():
            return f'Falta {self.datos}/rutas/ronda.csv'
        if modo == 'detectar':
            for maquina in MAQUINAS:
                base = os.path.join(self.datos, 'lineas_base',
                                    f'{maquina}.json')
                if not os.path.exists(base):
                    return 'Primero una ronda completa con "Linea base".'
        if self.robot_real():
            return 'El robot real esta corriendo: no se lanza la simulacion.'
        if self.procesos():
            return 'Hay procesos viejos: usa "Detener todo".'
        return None

    def lanzar(self, modo):
        with self.candado:
            if self.fase != 'apagado' or modo not in ('grabar', 'detectar'):
                return
            falta = self.falta_para_lanzar(modo)
            if falta:
                self.mensaje = falta
                return
            self.salida.clear()
            self.reiniciar('Arrancando Gazebo: puede tardar mas de un minuto.')
            self.fase = 'arrancando'
            self.modo = modo
            if self.avance:
                self.avance.reiniciar()
            env = dict(os.environ, COLMIBOT_DATOS=self.datos,
                       QT_QPA_PLATFORM='xcb', LIBGL_ALWAYS_SOFTWARE='1',
                       PYTHONUNBUFFERED='1')
            # Grupo propio: al cerrar, SIGINT al grupo equivale a Ctrl+C
            self.proc = subprocess.Popen(
                ['ros2', 'launch', 'colmibot_puente', 'ronda_sim.launch.py',
                 f'modo:={modo}'],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                errors='replace', env=env, start_new_session=True)
            threading.Thread(target=self.leer, args=(self.proc,),
                             daemon=True).start()

    def leer(self, proc):
        for linea in proc.stdout:
            self.procesar(ANSI.sub('', linea.rstrip()))

    def procesar(self, linea):
        with self.candado:
            self.salida.append(linea)
            clip = re.search(r'Clip guardado: \S+_(M-\d+)', linea)
            if clip:
                self.sin_clip.discard(clip.group(1))
                if self.mensaje.startswith('Guardando'):
                    self.mensaje = 'Ronda terminada.'
            if self.fase == 'cerrando':
                return
            if 'Lector listo' in linea:
                self.listos.add('lector')
            if 'Seguir ruta listo' in linea:
                self.listos.add('ruta')
            if self.fase == 'arrancando' and len(self.listos) == 2:
                self.fase = 'listo'
                self.mensaje = 'Simulacion lista: ya puedes mandar una orden.'
            if '[seguir_ruta]' not in linea:
                return
            texto = linea.split('[seguir_ruta]:', 1)[-1].strip()
            llegada = re.match(r'Llegada a (M-\d+)', texto)
            if llegada:
                self.llegadas.append(llegada.group(1))
                if self.orden == 'RONDA':
                    self.sin_clip.add(llegada.group(1))
                if self.avance:
                    self.avance.llegar(llegada.group(1))
                self.mensaje = f'Llego a {llegada.group(1)}.'
                if llegada.group(1) == self.orden:
                    self.fase = 'listo'
            elif re.match(r'Orden \S+ desde el punto', texto):
                self.fase = 'recorriendo'
                self.mensaje = texto
            elif texto == 'Ronda terminada':
                self.fase = 'listo'
                self.usada = True
                self.mensaje = ('Guardando el ultimo clip...'
                                if self.sin_clip
                                else 'Ronda terminada.')
            elif texto.startswith('Choque detectado'):
                self.fase = 'listo'
                self.usada = True
                self.mensaje = texto
            elif 'ignorada' in texto:
                self.fase = 'listo'
                self.mensaje = texto
            elif texto.startswith('Obstaculo sin paso'):
                self.mensaje = texto

    def ordenar(self, destino):
        with self.candado:
            if destino not in ('RONDA',) + MAQUINAS or self.fase != 'listo':
                return
            if destino == 'RONDA' and self.usada:
                self.mensaje = ('Para otra ronda, cierra y vuelve a lanzar '
                                '(el robot debe estar en el inicio).')
                return
            self.fase = 'enviando'
            self.orden = destino
            self.llegadas = []
            self.mensaje = f'Enviando {destino}...'
        threading.Thread(target=self.publicar, args=(destino,),
                         daemon=True).start()

    def publicar(self, destino):
        try:
            ok = subprocess.run(
                ['ros2', 'topic', 'pub', '--once', '/maquina_objetivo',
                 'std_msgs/msg/String', f"data: '{destino}'"],
                capture_output=True, timeout=90).returncode == 0
        except subprocess.TimeoutExpired:
            ok = False
        if ok:
            time.sleep(15)  # margen para que seguir_ruta confirme
        with self.candado:
            if self.fase == 'enviando' and self.orden == destino:
                self.fase = 'listo'
                self.mensaje = 'La orden no se confirmo: revisa la salida.'

    def cerrar_launch(self):
        proc = self.proc
        if proc is None:
            return
        try:
            os.killpg(proc.pid, signal.SIGINT)
            limite = time.time() + 40
            while proc.poll() is None and time.time() < limite:
                if self.urgente.is_set():  # "Detener todo": 3 s y fuera
                    limite = min(limite, time.time() + 3)
                time.sleep(0.2)
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait()
        self.proc = None

    def matar_sobrantes(self):
        for senal in (signal.SIGINT, signal.SIGKILL):
            if self.robot_real():
                return
            for linea in self.procesos():
                try:
                    os.kill(int(linea.split()[0]), senal)
                except ProcessLookupError:
                    pass
            time.sleep(3)

    def cerrar(self, todo):
        with self.candado:
            if self.fase == 'cerrando':
                if todo:  # corta las esperas del cierre en curso
                    self.urgente.set()
                    self.mensaje = 'Deteniendo todo...'
                return
            self.urgente.clear()
            if todo:
                self.urgente.set()
            self.fase = 'cerrando'
            self.mensaje = 'Deteniendo todo...' if todo else 'Cerrando...'

        def tarea():
            limite = time.time() + 30
            while (not self.urgente.is_set() and self.sin_clip
                   and time.time() < limite):
                self.urgente.wait(1)  # falta guardar el ultimo clip
            self.cerrar_launch()
            self.urgente.wait(2)  # si ya es urgente, no espera
            if self.urgente.is_set():
                self.matar_sobrantes()
            quedan = self.procesos()
            with self.candado:
                self.salida.extend(quedan)
                antes = self.llegadas
                texto = 'Todo cerrado.'
                if any(re.search(ROBOT_REAL, x) for x in quedan):
                    texto = 'Hay procesos del robot real: el panel no los toca.'
                elif quedan:
                    texto = (f'Quedaron {len(quedan)} procesos: usa '
                             '"Detener todo".')
                self.reiniciar(texto)
                self.llegadas = antes

        threading.Thread(target=tarea, daemon=True).start()


def crear_manejador(panel, pagina):

    class Manejador(BaseHTTPRequestHandler):

        def responder(self, codigo, tipo, cuerpo):
            self.send_response(codigo)
            self.send_header('Content-Type', tipo)
            self.send_header('Content-Length', str(len(cuerpo)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(cuerpo)

        def local(self):
            host = self.headers.get('Host', '').split(':')[0]
            return host in ('localhost', '127.0.0.1')

        def do_GET(self):
            if not self.local():
                self.responder(403, 'text/plain', b'no')
            elif self.path == '/':
                with open(pagina, 'rb') as f:
                    self.responder(200, 'text/html; charset=utf-8', f.read())
            elif self.path == '/estado':
                self.responder(200, 'application/json',
                               json.dumps(panel.estado()).encode())
            elif not evidencia.atender(self, panel.datos):
                self.responder(404, 'text/plain', b'no existe')

        def do_POST(self):
            # El encabezado propio impide que otra pagina mande ordenes
            if not self.local() or self.headers.get('X-Panel') != '1':
                self.responder(403, 'text/plain', b'no')
                return
            largo = int(self.headers.get('Content-Length', 0))
            datos = json.loads(self.rfile.read(largo) or b'{}')
            accion = datos.get('accion')
            # Acciones del robot real y de la simulacion, sin mezclarse
            reales = ('grabar_ruta', 'terminar_ruta', 'ronda_real',
                      'parar_robot')
            if panel.real != (accion in reales):
                self.responder(403, 'text/plain', b'no')
                return
            if accion == 'grabar_ruta':
                panel.grabar('empezar')
            elif accion == 'terminar_ruta':
                panel.grabar('terminar')
            elif accion == 'ronda_real':
                panel.ronda()
            elif accion == 'parar_robot':
                panel.parar()
            elif accion == 'revisar':
                panel.revisar()
            elif accion == 'lanzar':
                panel.lanzar(datos.get('modo'))
            elif accion == 'ordenar':
                panel.ordenar(datos.get('destino'))
            elif accion in ('cerrar', 'detener'):
                panel.cerrar(accion == 'detener')
            self.responder(200, 'application/json', b'{}')

        def log_message(self, *args):
            pass  # sin una linea por cada consulta

    return Manejador


def main():
    real = 'real' in sys.argv[1:]
    variable, carpeta = (('COLMIBOT_DATOS', '~/colmibot_datos') if real else
                         ('COLMIBOT_PANEL_DATOS', '~/colmibot_panel_datos'))
    datos = os.path.expanduser(os.environ.get(variable) or carpeta)
    pagina = os.path.join(
        get_package_share_directory('panel_colmibot'), 'web', 'index.html')
    panel = Panel(datos, real)
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    panel.avance = Avance(datos, real)
    hilo = threading.Thread(target=escuchar, args=(panel.avance,),
                            daemon=True)
    hilo.start()
    servidor = ThreadingHTTPServer(('127.0.0.1', PUERTO),
                                   crear_manejador(panel, pagina))
    signal.signal(signal.SIGINT, signal.default_int_handler)
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    signal.signal(signal.SIGHUP, signal.default_int_handler)
    print(f'Panel en http://localhost:{PUERTO}  (datos en {datos})')
    if real:
        print('Modo robot real: graba la ruta, inicia la ronda y activa el '
              'paro. Detener no es un paro fisico: el boton B si.')
    print('Ctrl+C una vez para salir.', flush=True)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        panel.fase = 'cerrando'
        panel.cerrar_launch()
        servidor.server_close()
        rclpy.try_shutdown()
        hilo.join(timeout=5)  # no salir con el hilo aun dentro de ROS


if __name__ == '__main__':
    main()
