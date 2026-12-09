# panel_colmibot

Panel web para lanzar la simulación y la ronda con botones. Solo se abre desde la misma máquina.

## Uso

```bash
cd ~/colmibot_ws
colcon build
source install/setup.bash
ros2 run panel_colmibot panel
```

Abrir http://localhost:8765. Para salir, Ctrl+C en la terminal.

1. **Revisar procesos viejos.**
2. Elegir **Línea base** o **Detectar** y pulsar **Lanzar simulación**.
3. Con el estado en "Lista", pulsar **Iniciar ronda completa** o una máquina.
4. **Cerrar simulación** al terminar. **Detener todo** corta de inmediato, también si ya se está cerrando; si detecta el robot real, no toca sus procesos.

Ir a una sola máquina no toma foto ni clip. Para otra ronda hay que cerrar y volver a lanzar.

## Datos

Se guardan en `~/colmibot_panel_datos` (se cambia con la variable `COLMIBOT_PANEL_DATOS`).

- Antes de lanzar debe existir `rutas/ronda.csv` en esa carpeta.
- **Detectar** necesita las líneas base de las tres máquinas: hacer antes una ronda en **Línea base**.

## Qué muestra

La foto, el clip, el sonido y el mantenimiento de cada máquina en la última ronda, y sus eventos.

Estado, máquinas visitadas, mapa, cámara (`web_video_server`, puerto 8080) y la salida del launch. El porcentaje es aproximado: se calcula con `/odom_giro` y los puntos de la ruta.
