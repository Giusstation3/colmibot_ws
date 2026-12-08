"""Evidencia de la ultima ronda (solo lee los archivos de datos)."""
import json
import os
import re
from urllib.parse import parse_qs, urlsplit

from ament_index_python.packages import get_package_share_directory

MAQUINAS = ('M-01', 'M-02', 'M-03')
TIPOS = {'.jpg': 'image/jpeg', '.mp4': 'video/mp4', '.wav': 'audio/wav'}


def ultima_ronda(datos):
    """Resume eventos.log desde el ultimo INICIO_RONDA."""
    try:
        with open(os.path.join(datos, 'eventos.log'), encoding='utf-8',
                  errors='replace') as f:
            lineas = f.read().splitlines()
    except FileNotFoundError:
        lineas = []
    carpeta, fin, eventos, maquinas = '', False, [], {}
    for linea in lineas:
        partes = linea.split(' | ', 2)
        if len(partes) != 3:
            continue
        fecha, tipo, detalle = partes
        if tipo == 'INICIO_RONDA':
            carpeta, fin, eventos = detalle, False, []
            maquinas = {m: {} for m in MAQUINAS}
        # Tras FIN_RONDA solo cuenta lo que se guarda en la carpeta (clips)
        if not carpeta or (fin and carpeta + '/' not in detalle):
            continue
        fin = fin or tipo == 'FIN_RONDA'
        eventos.append([fecha[11:], tipo, detalle.replace(carpeta + '/', '')])
        codigo = re.match(r'(M-\d+):? (.*)', detalle)
        if not codigo or codigo.group(1) not in maquinas:
            continue
        maquina, resto = maquinas[codigo.group(1)], codigo.group(2)
        if tipo == 'LLEGADA':
            maquina['llegada'] = fecha[11:]
        elif tipo == 'SONIDO_ANORMAL':
            maquina['sonido'] = resto
        elif tipo == 'MANTENIMIENTO':
            maquina['mantenimiento'] = resto
        elif tipo in ('FOTO', 'CLIP'):
            rel = os.path.join('rondas', os.path.basename(carpeta),
                               os.path.basename(resto))
            if archivo(datos, rel):
                maquina[tipo.lower()] = rel
    return {'ronda': os.path.basename(carpeta), 'terminada': fin,
            'maquinas': maquinas, 'eventos': eventos[-100:]}


def archivo(datos, rel):
    """Ruta completa de una foto o clip; None si no esta dentro de rondas/."""
    base = os.path.realpath(os.path.join(datos, 'rondas'))
    ruta = os.path.realpath(os.path.join(datos, rel))
    if (ruta.startswith(base + os.sep) and os.path.splitext(ruta)[1] in TIPOS
            and os.path.isfile(ruta)):
        return ruta
    return None


def audio(maquina):
    """WAV que escucha el detector en simulacion; None si no existe."""
    if maquina not in MAQUINAS:
        return None
    try:
        carpeta = get_package_share_directory('colmibot_mundo')
    except LookupError:
        return None
    ruta = os.path.join(carpeta, 'audio', f'anormal_{maquina}.wav')
    return ruta if os.path.isfile(ruta) else None


def atender(manejador, datos):
    """Responde /evidencia y /archivo. Devuelve False si no es ninguno."""
    url = urlsplit(manejador.path)
    if url.path == '/evidencia':
        manejador.responder(200, 'application/json',
                            json.dumps(ultima_ronda(datos)).encode())
        return True
    if url.path not in ('/archivo', '/audio'):
        return False
    valor = parse_qs(url.query).get('ruta', [''])[0]
    ruta = audio(valor) if url.path == '/audio' else archivo(datos, valor)
    if not ruta:
        return False
    with open(ruta, 'rb') as f:
        cuerpo = f.read()
    total, inicio, final = len(cuerpo), 0, len(cuerpo) - 1
    # El reproductor del navegador pide el video por partes (Range)
    parte = re.match(r'bytes=(\d+)-(\d*)$',
                     manejador.headers.get('Range', ''))
    if parte and int(parte.group(1)) < total:
        inicio = int(parte.group(1))
        final = min(int(parte.group(2) or final), final)
        manejador.send_response(206)
        manejador.send_header('Content-Range',
                              f'bytes {inicio}-{final}/{total}')
    else:
        manejador.send_response(200)
    manejador.send_header('Content-Type', TIPOS[os.path.splitext(ruta)[1]])
    manejador.send_header('Accept-Ranges', 'bytes')
    manejador.send_header('Content-Length', str(final - inicio + 1))
    manejador.end_headers()
    manejador.wfile.write(cuerpo[inicio:final + 1])
    return True
