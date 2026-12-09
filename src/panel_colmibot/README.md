# panel_colmibot

Panel web con dos pestañas: **Real** (el robot) y **Virtual** (la simulación en Gazebo). Es un solo programa y solo se abre desde la misma máquina.

## Uso

```bash
cd ~/colmibot_ws
colcon build
source install/setup.bash
ros2 run panel_colmibot panel
```

Abrir http://localhost:8765. Para salir, Ctrl+C en la terminal. Abre en **Real** si el robot corre en esa máquina y si no en **Virtual**; `?pestana=real` o `?pestana=virtual` en la dirección elige una. `ros2 run panel_colmibot panel real` solo hace que abra en Real.

| | Real | Virtual |
|---|---|---|
| Red ROS | La del robot (`ROS_DOMAIN_ID` de la terminal) | Siempre dominio 77 y solo localhost, lo fija el panel |
| Se activa | Solo si el robot corre en esa máquina; si no, avisa y no publica nada | Siempre; si el robot corre ahí, no lanza Gazebo |
| Datos | `~/colmibot_datos` (`COLMIBOT_DATOS`) | `~/colmibot_panel_datos` (`COLMIBOT_PANEL_DATOS`) |

Así una simulación nunca habla con el robot, y el panel abierto en una computadora sin robot no le manda órdenes.

## Pestaña Virtual

1. **Revisar procesos viejos.**
2. Elegir **Línea base** o **Detectar** y pulsar **Lanzar simulación**.
3. Con el estado en "Lista", pulsar **Iniciar ronda completa** o una máquina.
4. **Cerrar simulación** al terminar. **Detener todo** corta de inmediato, también si ya se está cerrando; si detecta el robot real, no toca sus procesos.

Ir a una sola máquina no toma foto ni clip. Para otra ronda hay que cerrar y volver a lanzar.

## Pestaña Real

El panel no mueve el robot ni arranca sus nodos. Muestra qué nodos están encendidos, la grabación, la ruta guardada con su mapa a escala, la cámara y la evidencia. Usa los datos del robot (`~/colmibot_datos`, o la variable `COLMIBOT_DATOS`) y debe correr en la misma máquina que los nodos.

Usa el `grabar_ruta` que ya trae `ronda_real`; el panel no abre otro. El estado de la grabación sale de `/grabando`, el de la ronda de `/en_ronda` (si no llega, de `eventos.log`: una ronda cortada por un apagón sale como "interrumpida"), y "Control" indica si llega `/joy`. Durante una ronda no se graba.

Para grabar con el control: **B** libera el paro (el paro también bloquea LB) → **X** → mantener **LB** y manejar → **X**. Si se graba con el paro activo, el panel lo avisa.

| | Con control | Sin control |
|---|---|---|
| **Grabar ruta** (`/orden_grabar`) | X o el botón | Bloqueado: no se puede manejar |
| **Iniciar ronda** (`RONDA` en `/maquina_objetivo` y `liberar` en `/orden_paro`) | Y o el botón | El botón, con confirmación |
| **Detener** (`parar` en `/orden_paro`) | B o el botón | El botón |

**Hombre muerto.** Mientras la página consulta el estado, el panel publica `/panel_vivo`. Con `vigilar_panel` (lo pone `ronda_real`), `arbitro` activa el paro si no llega `/joy` ni `/panel_vivo`: si se cierra la página, se cae el túnel o el panel, el robot se detiene en unos 2 s (medido en simulación: la página consulta cada 0.5 s, el panel deja de latir a 1 s y `arbitro` espera 0.75 s). Al volver la página el paro sigue activo. **Detener no es un paro de emergencia físico**; con control, B. Si `arbitro` no publica `/paro` (versión vieja), el panel no inicia la ronda ni detiene.

**Reiniciar ronda.** A media ronda el botón amarillo dice **Reiniciar ronda** (Y del control ahí no hace nada). Manda otra vez `RONDA`: `seguir_ruta` cierra la ronda actual, abre una nueva y el robot regresa al inicio de la ruta para recorrerla completa. Sirve si se quedó atorado (`OBSTACULO_ATORADO`), pero si un ToF sigue viendo el obstáculo se vuelve a detener ahí: primero hay que quitarlo. Al desaparecer el obstáculo el robot sigue solo, sin reiniciar.

**Peligros.** El panel escucha `/peligro` (`std_msgs/String`, por ejemplo `persona P=0.93`) y muestra una franja roja arriba de la pestaña Real con los avisos del último minuto. Lo debe publicar `decisiones_vision` (Gemini); como el tópico viaja por la red, el aviso llega al panel de la Raspberry aunque el nodo corra en la VM. Es solo un aviso: no detiene el robot.

`grabar_ruta` guarda la ruta anterior como `rutas/ronda_FECHA.csv` (para recuperarla, copiarla sobre `ronda.csv`). No graba si no llega `/odom`. Para marcar máquinas debe estar encendido `lector_codigos`. Salir del panel no detiene la grabación.

### Desde otra computadora

Entrar con un túnel y, en esa sesión, arrancar el panel (en la Raspberry abre en **Real**):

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
