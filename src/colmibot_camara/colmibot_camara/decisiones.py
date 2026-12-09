"""
Cliente de la API Gemini Decisions para la camara del robot.

Le manda una imagen y un juego de preguntas y muestra, para cada una,
la respuesta, la confianza y un veredicto. Lo usa tambien el nodo
decisiones_vision. Solo usa la libreria estandar de Python.

Hay dos juegos de preguntas:
    peligros  humo, llamas, persona, obstaculo, derrame y pieza suelta
    maquina   luz indicadora, alarma, proteccion abierta y fuga (al llegar)

Uso:
    ros2 run colmibot_camara decisiones peligros foto.jpg
    ros2 run colmibot_camara decisiones maquina foto.jpg
    ros2 run colmibot_camara decisiones peligros "http://<IP>:8080/snapshot?topic=/image_raw"

La llave de la API se lee de la variable GEMINI_API_KEY o del archivo
~/.gemini_key. No se imprime ni se pasa como argumento.
"""
import base64
import json
import os
import stat
import sys
import time
import urllib.error
import urllib.request

URL = 'https://generativelanguage.googleapis.com/v1beta/decisions'
MODELO = 'gemini-decision-1'
ARCHIVO_LLAVE = os.path.expanduser('~/.gemini_key')
CONFIANZA_MIN = 0.7  # debajo de esto la respuesta se marca DUDOSO
RESOLUCION = 'medium'  # low, medium, high o ultra_high


def si_no(pregunta, si, no):
    # Pregunta de si o no, con lo que significa cada respuesta
    return {'type': 'noul', 'instructions': pregunta,
            'criteria': {'true_description': si, 'false_description': no}}


# Las preguntas van en ingles porque asi estan los ejemplos de Google.
# Cada una debe ser completa: el modelo no ve el nombre de la clave.
PELIGROS = {
    'humo': si_no(
        'Is there visible smoke, fumes or haze coming from a machine or '
        'from anywhere in the scene?',
        'Smoke or fumes are clearly visible.',
        'The air looks clear, no smoke.'),
    'llamas': si_no(
        'Are there flames or sparks visible anywhere in the scene?',
        'Flames or sparks are visible.',
        'No flames and no sparks.'),
    'persona': si_no(
        'Is there a person standing or walking in front of the camera, '
        'close enough that a small robot should stop?',
        'A person is in the way or very close.',
        'No person, or a person far away.'),
    'obstaculo': si_no(
        'Is something solid, such as a box, a bag or a person, filling a '
        'large part of the camera view, close in front of it?',
        'A solid object or a person fills much of the view.',
        'No solid object or person fills the view.'),
    'derrame': si_no(
        'Is there a liquid spill or puddle on the floor in front of the '
        'camera?',
        'A liquid spill or puddle is visible.',
        'The floor is dry.'),
    'pieza': si_no(
        'Is there a loose screw, bolt, nut or other small metal part '
        'lying on the surface in front of the camera?',
        'A small loose metal part is lying on the surface.',
        'No loose small metal parts on the surface.'),
}

MAQUINA = {
    'luz': {
        'type': 'choice',
        'instructions': 'What color is the main indicator light of the '
                        'machine in front of the camera?',
        'criteria': {
            'verde': 'A green light is on.',
            'amarilla': 'A yellow or orange light is on.',
            'roja': 'A red light is on.',
            'apagada': 'The machine has an indicator but no light is on.',
            'otra': 'No indicator light is visible or the color is '
                    'unclear.',
        },
    },
    'alarma': si_no(
        'Does a screen or panel on the machine show an alarm or an error '
        'message?',
        'An alarm or error is shown.',
        'The screen shows normal information or is off.'),
    'proteccion': si_no(
        'Is a door, cover or safety guard of the machine open?',
        'A door, cover or guard is open.',
        'Everything is closed.'),
    'fuga': si_no(
        'Is there oil, grease or another fluid leaking from the machine?',
        'A leak is visible.',
        'No leak is visible.'),
}

JUEGOS = {'peligros': PELIGROS, 'maquina': MAQUINA}


def leer_llave():
    # Primero la variable de entorno, despues el archivo
    llave = os.environ.get('GEMINI_API_KEY', '').strip()
    if llave:
        return llave
    if os.path.exists(ARCHIVO_LLAVE):
        permisos = os.stat(ARCHIVO_LLAVE).st_mode
        if permisos & (stat.S_IRWXG | stat.S_IRWXO):
            print(f'Aviso: {ARCHIVO_LLAVE} lo pueden leer otros usuarios. '
                  f'Corregir con: chmod 600 {ARCHIVO_LLAVE}')
        with open(ARCHIVO_LLAVE, encoding='utf-8') as f:
            return f.read().strip()
    return ''


def leer_imagen(origen):
    # Un archivo o una direccion http (por ejemplo la camara del robot)
    if origen.startswith('http'):
        with urllib.request.urlopen(origen, timeout=10) as r:
            return r.read()
    with open(origen, 'rb') as f:
        return f.read()


def tipo_de_imagen(datos):
    # La API rechaza tipos genericos: hay que decir el formato real
    if datos[:3] == b'\xff\xd8\xff':
        return 'image/jpeg'
    if datos[:8] == b'\x89PNG\r\n\x1a\n':
        return 'image/png'
    return None


def preguntar(llave, imagen, tipo, preguntas):
    cuerpo = {
        'model': MODELO,
        'input': [
            {'type': 'text', 'text': 'Photo from the camera of a small '
                                     'robot that patrols a factory.'},
            {'type': 'image',
             'data': base64.b64encode(imagen).decode('utf-8'),
             'mime_type': tipo,
             'resolution': RESOLUCION},
        ],
        'questions': preguntas,
    }
    peticion = urllib.request.Request(
        URL, data=json.dumps(cuerpo).encode('utf-8'),
        headers={'x-goog-api-key': llave,
                 'Content-Type': 'application/json'})
    with urllib.request.urlopen(peticion, timeout=30) as r:
        return json.loads(r.read())


def mostrar(respuestas):
    # Imprime cada respuesta y devuelve las que levantan una alerta
    alertas = []
    dudosas = []
    for nombre, r in respuestas.items():
        confianza = r['confidence']
        if r['type'] == 'noul':
            texto = f"P(si)={r['noul']:.2f}"
            veredicto = 'SI' if r['noul'] >= 0.5 else 'NO'
        else:
            texto = f"{r['choice']} ({r['probabilities'][r['choice']]:.2f})"
            veredicto = r['choice']
        if confianza < CONFIANZA_MIN:
            veredicto = 'DUDOSO'
            dudosas.append(nombre)
        elif veredicto in ('SI', 'roja'):
            alertas.append(nombre)
        print(f'{nombre:11} {texto:22} confianza={confianza:.2f}  '
              f'-> {veredicto}')
    return alertas, dudosas


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in JUEGOS:
        print(__doc__)
        return 1
    juego = sys.argv[1]
    llave = leer_llave()
    if not llave:
        print('No hay llave. Poner GEMINI_API_KEY o guardarla en '
              f'{ARCHIVO_LLAVE} (con chmod 600).')
        return 1

    try:
        imagen = leer_imagen(sys.argv[2])
    except (OSError, urllib.error.URLError) as error:
        print(f'No pude leer la imagen: {error}')
        return 1
    tipo = tipo_de_imagen(imagen)
    if tipo is None:
        print('La imagen no es JPEG ni PNG.')
        return 1
    print(f'Imagen: {len(imagen) / 1024:.0f} KB ({tipo}), '
          f'preguntas: {juego}')

    inicio = time.time()
    try:
        respuesta = preguntar(llave, imagen, tipo, JUEGOS[juego])
    except urllib.error.HTTPError as error:
        # Google explica el motivo en el cuerpo del error
        try:
            motivo = json.loads(error.read())['error']['message']
        except (ValueError, KeyError):
            motivo = error.reason
        print(f'Google rechazo la peticion (HTTP {error.code}): {motivo}')
        return 1
    except urllib.error.URLError as error:
        print(f'Sin conexion con Google: {error.reason}')
        return 1
    espera = time.time() - inicio

    print(f'Tardo {espera:.2f} s\n')
    alertas, dudosas = mostrar(respuesta['answers'])
    print()
    if alertas:
        print('ALERTA: ' + ', '.join(alertas))
    else:
        print('Sin alertas')
    if dudosas:
        print('Revisar a mano: ' + ', '.join(dudosas))
    return 0


if __name__ == '__main__':
    sys.exit(main())
