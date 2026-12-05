#!/usr/bin/env python3
"""Genera worlds/planta.sdf: el mundo de la planta de COLMIBOT.

Uso:  python3 generar_mundo.py
Las medidas estan en metros. Cambia las constantes de arriba y vuelve a correrlo.
"""
import os

PANEL_ANCHO = 0.454  # ancho del panel del codigo de barras
PANEL_ALTO = 0.164   # alto del panel (la imagen mide 921x332 px, 0.454 / 2.774)
PANEL_Z = 0.14       # altura del centro del panel (la C920 va a ~0.12 m)

AQUI = os.path.dirname(os.path.abspath(__file__))
SALIDA = os.path.join(AQUI, 'worlds', 'planta.sdf')

MODELOS = []


def color(rgb):
    r, g, b = rgb
    return (f'<material><ambient>{r} {g} {b} 1</ambient>'
            f'<diffuse>{r} {g} {b} 1</diffuse></material>')


def forma(tipo, d):
    if tipo == 'caja':
        return f'<box><size>{d[0]} {d[1]} {d[2]}</size></box>'
    return f'<cylinder><radius>{d[0]}</radius><length>{d[1]}</length></cylinder>'


def solido(nombre, tipo, pose, dim, rgb):
    g = forma(tipo, dim)
    x, y, z = pose
    MODELOS.append(
        f'<model name="{nombre}"><static>true</static><pose>{x} {y} {z} 0 0 0</pose>'
        f'<link name="l"><collision name="c"><geometry>{g}</geometry></collision>'
        f'<visual name="v"><geometry>{g}</geometry>{color(rgb)}</visual></link></model>')


def panel(nombre, x, y, codigo):
    textura = f'../textures/{codigo}.png'
    g = forma('caja', (PANEL_ANCHO, 0.01, PANEL_ALTO))
    mat = ('<material><ambient>1 1 1 1</ambient><diffuse>1 1 1 1</diffuse>'
           f'<pbr><metal><albedo_map>{textura}</albedo_map></metal></pbr></material>')
    MODELOS.append(
        f'<model name="{nombre}"><static>true</static><pose>{x} {y} {PANEL_Z} 0 0 0</pose>'
        f'<link name="l"><visual name="v"><geometry>{g}</geometry>{mat}</visual></link></model>')


GRIS, GRIS2, AMARILLO = (0.8, 0.8, 0.8), (0.55, 0.55, 0.6), (0.9, 0.75, 0.1)

# Paredes exteriores (planta de 10 x 7 m)
solido('pared_norte', 'caja', (0, 3.55, 0.5), (10.2, 0.1, 1.0), GRIS)
solido('pared_sur', 'caja', (0, -3.55, 0.5), (10.2, 0.1, 1.0), GRIS)
solido('pared_este', 'caja', (5.05, 0, 0.5), (0.1, 7.0, 1.0), GRIS)
solido('pared_oeste', 'caja', (-5.05, 0, 0.5), (0.1, 7.0, 1.0), GRIS)

# Islas: dejan el pasillo central entre ellas (x de -0.6 a 0.6)
solido('isla_oeste', 'caja', (-2.1, 0, 0.5), (3.0, 3.6, 1.0), GRIS2)
solido('isla_este', 'caja', (2.1, 0, 0.5), (3.0, 3.6, 1.0), GRIS2)

# Maquinas (M-01 y M-02 miran al norte, M-03 mira al sur) y su codigo
solido('M-01', 'caja', (-2.5, -3.25, 0.5), (0.8, 0.5, 1.0), (0.2, 0.4, 0.8))
solido('M-02', 'caja', (2.5, -3.25, 0.5), (0.8, 0.5, 1.0), (0.9, 0.5, 0.1))
solido('M-03', 'caja', (2.5, 3.25, 0.5), (0.8, 0.5, 1.0), (0.2, 0.65, 0.3))
panel('codigo_M-01', -2.5, -2.995, 'M-01')
panel('codigo_M-02', 2.5, -2.995, 'M-02')
panel('codigo_M-03', 2.5, 2.995, 'M-03')

# Obstaculos
solido('tarima_O1', 'caja', (-4.4, 0, 0.2), (0.5, 0.5, 0.4), AMARILLO)
solido('barril_c1', 'cilindro', (4.1, 1.0, 0.4), (0.2, 0.8), AMARILLO)
solido('barril_c2', 'cilindro', (4.5, -0.8, 0.4), (0.2, 0.8), AMARILLO)
solido('estrecho_izq', 'caja', (-0.45, 0, 0.25), (0.3, 0.3, 0.5), AMARILLO)
solido('estrecho_der', 'caja', (0.45, 0, 0.25), (0.3, 0.3, 0.5), AMARILLO)
solido('pilar_P', 'caja', (-4.3, 2.7, 0.5), (0.3, 0.3, 1.0), AMARILLO)

# Marca del punto de salida del robot (solo visual): (-4.0, -2.4) mirando al este
MODELOS.append(
    '<model name="marca_inicio"><static>true</static><pose>-4.0 -2.4 0.001 0 0 0</pose>'
    '<link name="l"><visual name="v"><geometry><box><size>0.4 0.4 0.002</size></box>'
    '</geometry><material><ambient>0.1 0.7 0.2 1</ambient><diffuse>0.1 0.7 0.2 1</diffuse>'
    '</material></visual></link></model>')

ENCABEZADO = '''<?xml version="1.0" ?>
<sdf version="1.9">
  <world name="planta">
    <physics name="fisica" type="ignored">
      <max_step_size>0.004</max_step_size>
      <real_time_factor>1.0</real_time_factor>
    </physics>
    <plugin filename="gz-sim-physics-system" name="gz::sim::systems::Physics"/>
    <plugin filename="gz-sim-user-commands-system" name="gz::sim::systems::UserCommands"/>
    <plugin filename="gz-sim-scene-broadcaster-system" name="gz::sim::systems::SceneBroadcaster"/>
    <plugin filename="gz-sim-sensors-system" name="gz::sim::systems::Sensors">
      <render_engine>ogre</render_engine>
    </plugin>
    <plugin filename="gz-sim-imu-system" name="gz::sim::systems::Imu"/>
    <scene><ambient>0.6 0.6 0.6 1</ambient><background>0.8 0.85 0.9 1</background></scene>
    <light type="directional" name="sol">
      <cast_shadows>false</cast_shadows>
      <pose>0 0 10 0 0 0</pose>
      <diffuse>0.9 0.9 0.9 1</diffuse>
      <specular>0.2 0.2 0.2 1</specular>
      <direction>-0.3 0.2 -1</direction>
    </light>
    <model name="piso"><static>true</static>
      <link name="l">
        <collision name="c"><geometry><plane><normal>0 0 1</normal><size>30 30</size></plane></geometry></collision>
        <visual name="v"><geometry><plane><normal>0 0 1</normal><size>30 30</size></plane></geometry>
          <material><ambient>0.75 0.75 0.72 1</ambient><diffuse>0.75 0.75 0.72 1</diffuse></material></visual>
      </link>
    </model>
'''

os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
with open(SALIDA, 'w', encoding='utf-8') as f:
    f.write(ENCABEZADO)
    for m in MODELOS:
        f.write('    ' + m + '\n')
    f.write('  </world>\n</sdf>\n')
print('Mundo generado en', SALIDA)
