# Resultados

Evidencia de las rondas de prueba de COLMIBOT. Por ahora solo hay rondas en simulación (Gazebo).

## rondas_gazebo

Una carpeta por ronda (`ronda01` a `ronda10`), copiada tal como la dejó el robot: la carpeta de datos (`COLMIBOT_DATOS`) de cada una.

Qué trae cada carpeta:

| Archivo o carpeta | Qué es |
|---|---|
| `eventos.log` | Bitácora de la ronda, un evento por línea |
| `mantenimiento.csv` | Mantenimiento de cada máquina consultado en la ronda |
| `lineas_base/` | Líneas base de sonido de cada máquina |
| `rutas/ronda.csv` | Ruta que siguió el robot (187 líneas en las diez rondas) |
| `rondas/<fecha>/` | Fotos y clips de cada máquina |
| `ronda_terminada.txt` | Marca de fin de ronda (solo la ronda 10 la conserva) |

Las rutas que aparecen dentro de `eventos.log` empiezan con `/tmp/colmibot_rondaN/`: ahí estaban los datos antes de copiarlos aquí.

## Resumen de las rondas

| Ronda | Inicio | Máquinas | Fotos | Clips | Observaciones |
|---|---|---|---|---|---|
| 01 | 6 dic 20:17 | 2 | 2 | 0 | 5 `OBSTACULO`, 3 `RODEAR`, 1 `OBSTACULO_ATORADO` |
| 02 | 6 dic 20:32 | 2 | 2 | 0 | |
| 03 | 6 dic 20:42 | 3 | 3 | 0 | |
| 04 | 6 dic 21:54 | 3 | 3 | 0 | |
| 05 | 6 dic 22:24 | 3 | 3 | 0 | |
| 06 | 6 dic 22:49 | 3 | 3 | 3 | |
| 07 | 6 dic 22:59 | 3 | 3 | 3 | |
| 08 | 6 dic 23:36 | 3 | 3 | 3 | 3 `SONIDO_ANORMAL` |
| 09 | 7 dic 13:12 | 3 | 3 | 3 | |
| 10 | 7 dic 15:40 | 3 x 3 | 9 | 9 | Tres ejecuciones, ver abajo |

Ninguna ronda tiene `CHOQUE` en su bitácora.

### Ronda 10: tres ejecuciones

La carpeta junta tres ejecuciones, cada una en su subcarpeta de `rondas/`:

| Subcarpeta | Duración | `SONIDO_ANORMAL` |
|---|---|---|
| `2026-12-07_15-40-52` | 4 min 43 s | 3 (M-01, M-02 y M-03) |
| `2026-12-07_15-49-43` | 4 min 46 s | 3 (M-01, M-02 y M-03) |
| `2026-12-08_15-22-15` | 6 min 16 s | 0 |

En las dos primeras, los sonidos anormales fueron los mismos: M-01 en la banda de 2000 a 4000 Hz (puntaje 12.9), M-02 de 500 a 1000 Hz (9.0) y M-03 de 4000 a 8000 Hz (10.0).

## Qué no se debe concluir de esto

- Son rondas en simulación: no validan el robot real.
- El código cambió entre rondas, porque cada una probó el cambio de su fase. No son repeticiones idénticas.
- Las rondas 1 y 2 solo llegaron a 2 de las 3 máquinas.
