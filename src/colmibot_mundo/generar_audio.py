#!/usr/bin/env python3
"""Genera los audios de simulacion de R4 en audio/ (16 kHz, 16 bits, mono).

  ambiente.wav : 30 s de ruido de fondo, sirve para la linea base
  normal.wav   : 20 s del mismo ruido de fondo (no debe dar alertas)
  anormal.wav  : 20 s con un pitido a los 8 s y un golpe a los 14 s
  anormal_M-01.wav : 20 s con un pitido de 2 kHz entre los 4 y 6 s
  anormal_M-02.wav : 20 s con un golpe de ruido suave a los 5 s
  anormal_M-03.wav : 20 s con un chirrido de 6 kHz entre los 3 y 7 s
(el detector solo escucha los primeros 10 s de cada archivo)

Uso:  python3 generar_audio.py
"""
import os
import wave

import numpy as np

FS = 16000
AQUI = os.path.dirname(os.path.abspath(__file__))
SALIDA = os.path.join(AQUI, 'audio')


def fondo(segundos, semilla):
    rng = np.random.default_rng(semilla)
    n = int(segundos * FS)
    t = np.arange(n) / FS
    ruido = rng.normal(0.0, 0.02, n)
    zumbido = 0.01 * np.sin(2 * np.pi * 120 * t)
    return ruido + zumbido, t


def guardar(nombre, senal):
    datos = (np.clip(senal, -1.0, 1.0) * 32767).astype(np.int16)
    ruta = os.path.join(SALIDA, nombre)
    with wave.open(ruta, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(FS)
        w.writeframes(datos.tobytes())
    print('Escrito', ruta)


os.makedirs(SALIDA, exist_ok=True)

ambiente, _ = fondo(30, 1)
normal, _ = fondo(20, 2)
anormal, t = fondo(20, 3)

# Pitido de 2 kHz entre los segundos 8 y 9
pitido = (t >= 8) & (t < 9)
anormal[pitido] += 0.3 * np.sin(2 * np.pi * 2000 * t[pitido])

# Golpe de ruido fuerte (0.3 s) a partir del segundo 14
inicio = 14 * FS
rng = np.random.default_rng(4)
anormal[inicio:inicio + 4800] += rng.normal(0.0, 0.4, 4800)

# Un anormal distinto por maquina, dentro de los primeros 10 s
anormal_1, t = fondo(20, 11)
sonando = (t >= 4) & (t < 6)
anormal_1[sonando] += 0.3 * np.sin(2 * np.pi * 2000 * t[sonando])

anormal_2, t = fondo(20, 12)
rng = np.random.default_rng(9)
anormal_2[5 * FS:5 * FS + 12800] += rng.normal(0.0, 0.15, 12800)

anormal_3, t = fondo(20, 13)
sonando = (t >= 3) & (t < 7)
anormal_3[sonando] += 0.2 * np.sin(2 * np.pi * 6000 * t[sonando])

guardar('ambiente.wav', ambiente)
guardar('normal.wav', normal)
guardar('anormal.wav', anormal)
guardar('anormal_M-01.wav', anormal_1)
guardar('anormal_M-02.wav', anormal_2)
guardar('anormal_M-03.wav', anormal_3)
