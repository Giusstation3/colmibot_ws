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

## Robot real

```bash
ros2 run panel_colmibot panel real
```

El panel no mueve el robot ni arranca sus nodos. Muestra qué nodos están encendidos, la grabación, la ruta guardada con su mapa a escala, la cámara y la evidencia. Usa los datos del robot (`~/colmibot_datos`, o la variable `COLMIBOT_DATOS`) y debe correr en la misma máquina que los nodos.

**Grabar ruta** lanza `grabar_ruta`; el robot se maneja con el control (mantener LB; B es el paro). Antes de empezar guarda una copia de la ruta anterior (`rutas/ronda_FECHA.csv`; para recuperarla, copiarla sobre `ronda.csv`). No graba si no llega `/odom`. Para marcar máquinas debe estar encendido `lector_codigos`. **Terminar grabación** cierra el nodo; salir del panel también.

### Desde otra computadora

Todavía sin probar en la Raspberry. Entrar con un túnel y, en esa sesión, arrancar el panel:

```bash
ssh -L 8765:localhost:8765 -L 8080:localhost:8080 colmibot@colmibot-desk.local
```

Abrir http://localhost:8765 en la computadora. El panel no queda abierto a la red; el video del puerto 8080 sí se ve en la red de la Raspberry, por `camara.launch.py`.

## Datos

Se guardan en `~/colmibot_panel_datos` (se cambia con la variable `COLMIBOT_PANEL_DATOS`).

- Antes de lanzar debe existir `rutas/ronda.csv` en esa carpeta.
- **Detectar** necesita las líneas base de las tres máquinas: hacer antes una ronda en **Línea base**.

## Qué muestra

La foto, el clip, el sonido y el mantenimiento de cada máquina en la última ronda, y sus eventos.

Estado, máquinas visitadas, mapa, cámara (`web_video_server`, puerto 8080) y la salida del launch. El porcentaje es aproximado: se calcula con `/odom_giro` (`/odom` con el robot real) y los puntos de la ruta.
