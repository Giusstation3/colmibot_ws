"""Genera la imagen de codigo de barras (Code128) de cada maquina

El codigo lleva la maquina y la fecha del ultimo mantenimiento:
    M-01|20261130
Uso:
    ros2 run colmibot_datos generar_codigos
    ros2 run colmibot_datos generar_codigos --maquina M-01 --fecha 2026-11-30
    ros2 run colmibot_datos generar_codigos --salida ~/mis_codigos
Sin --fecha se usa la registrada en mantenimiento.csv y, si no hay, la de hoy.
Las imagenes quedan en ~/colmibot_datos/codigos/M-01.png, M-02.png, ...
"""
import argparse
import os
from datetime import date, datetime

from colmibot_datos.maquinas import cargar_maquinas
from colmibot_datos.mantenimiento import consultar
from colmibot_datos.registro import carpeta_datos

OPCIONES = {
    'dpi': 300,
    'module_width': 0.4,    # mm por barra mas angosta
    'module_height': 20.0,  # mm de alto de las barras
    'quiet_zone': 10.0,     # mm de margen blanco a los lados
    'font_size': 12,
    'text_distance': 4.0,
}


def contenido(codigo, fecha):
    """Texto que va en el codigo de barras. fecha en formato AAAA-MM-DD."""
    dia = datetime.strptime(fecha, '%Y-%m-%d')
    return f'{codigo}|{dia:%Y%m%d}'


def generar(carpeta=None, maquina=None, fecha=None):
    """Crea un PNG por maquina y devuelve la lista de rutas."""
    import barcode
    from barcode.writer import ImageWriter

    maquinas = list(cargar_maquinas())
    if maquina:
        maquina = maquina.strip().upper()
        if maquina not in maquinas:
            raise ValueError(f'la maquina {maquina} no existe en maquinas.csv')
        maquinas = [maquina]

    carpeta = carpeta or os.path.join(carpeta_datos(), 'codigos')
    os.makedirs(carpeta, exist_ok=True)
    rutas = []
    for codigo in maquinas:
        dia = fecha or consultar(codigo)[0] or date.today().isoformat()
        imagen = barcode.get('code128', contenido(codigo, dia),
                             writer=ImageWriter())
        base = os.path.join(carpeta, codigo)
        try:
            ruta = imagen.save(base, options=OPCIONES)
        except OSError:  # no hay fuente para el texto: se guarda sin texto
            ruta = imagen.save(base, options=dict(OPCIONES, write_text=False))
        rutas.append(ruta)
    return rutas


def main(argv=None):
    parser = argparse.ArgumentParser(description='Genera codigos de barras')
    parser.add_argument('--salida', help='carpeta de salida')
    parser.add_argument('--maquina', help='solo esta maquina, ej. M-01')
    parser.add_argument('--fecha', help='AAAA-MM-DD del ultimo mantenimiento')
    args = parser.parse_args(argv)
    salida = os.path.expanduser(args.salida) if args.salida else None
    try:
        rutas = generar(salida, args.maquina, args.fecha)
    except ValueError as error:
        print(f'AVISO: {error}')
        return
    for ruta in rutas:
        print(ruta)


if __name__ == '__main__':
    main()
