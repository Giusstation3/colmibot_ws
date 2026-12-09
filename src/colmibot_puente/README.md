# colmibot_puente

Movimiento de COLMIBOT: puente con la ESP32, arbitraje de velocidad, grabación y seguimiento de la ruta y odometría con giroscopio.

## Nodos

| Ejecutable | Qué hace |
|---|---|
| `puente_esp32` | Manda `/cmd_vel` a la ESP32 por serial y publica `/odom`, `/joint_states`, `/imu/data_raw` y `/tof/*` con lo que ella envía |
| `arbitro` | Publica `/cmd_vel` a 20 Hz: manual mientras se mantiene L1, automático si no. El círculo activa o libera el paro |
| `grabar_ruta` | Guarda la ruta en `rutas/ronda.csv` mientras se maneja el robot |
| `seguir_ruta` | Repite la ruta, se ancla en cada máquina, evita obstáculos y detecta choques |
| `odometria_giro` | Publica `/odom_giro`: rumbo del giroscopio y distancia de las ruedas |

El firmware del repositorio (`esp32_puente/esp32_puente.ino`) por ahora solo mueve los motores: no envía encoders, IMU ni ToF.

Tópicos propios: `/maquina_objetivo` (orden: `RONDA` o el código de una máquina), `/llegada` (código de la máquina, una vez al llegar), `/cmd_vel_manual` y `/cmd_vel_auto` (entradas de `arbitro`).

## Ronda en simulación

Antes de lanzar, cerrar la ventana de Gazebo anterior y comprobar que no queden procesos viejos (este comando no debe imprimir nada). Un nodo huérfano puede publicar un `/odom_giro` falso.

~~~bash
pgrep -af "gz sim|ruby.*gz|ros2 topic pub|lib/colmibot"
~~~

La ruta no está en el repositorio: se necesita `rutas/ronda.csv` dentro de la carpeta de datos (`COLMIBOT_DATOS`).

Terminal 1:

~~~bash
cd ~/colmibot_ws
source install/setup.bash
export COLMIBOT_DATOS=~/colmibot_datos_sim
QT_QPA_PLATFORM=xcb LIBGL_ALWAYS_SOFTWARE=1 ros2 launch colmibot_puente ronda_sim.launch.py modo:=grabar
~~~

Terminal 2, cuando salga `Lector listo`:

~~~bash
source ~/colmibot_ws/install/setup.bash
ros2 topic pub --once /maquina_objetivo std_msgs/msg/String "data: 'RONDA'"
~~~

- El launch solo levanta los nodos; la ronda empieza con la orden y termina con `Ronda terminada`.
- Cerrar con Ctrl+C una vez. Reiniciar Gazebo antes de otra ronda: el robot debe estar en el inicio de la ruta.
- La primera ronda con `modo:=grabar` crea `lineas_base`; las siguientes, con la misma carpeta, usan `modo:=detectar`.
- Una orden con una sola máquina (`'M-03'`) mueve el robot pero no abre ronda: no hay fotos ni clips.

| Argumento | Por defecto | Para qué |
|---|---|---|
| `modo` | `grabar` | `grabar` la línea base de sonido o `detectar` |
| `audio` | `normal.wav` | WAV de `colmibot_mundo/audio`; al detectar, cada máquina usa su `anormal_<MAQUINA>.wav` |
| `odom` | `/odom_giro` | Odometría de `seguir_ruta`; con `/odom` vuelve a las ruedas |

## Grabar una ruta

Con el launch de la ronda corriendo, en la terminal 2:

~~~bash
export COLMIBOT_DATOS=~/colmibot_datos_sim
ros2 run colmibot_puente grabar_ruta --ros-args -p topico_odom:=/odom_giro
~~~

Manejar desde el inicio con L1 presionado y detenerse frente a cada máquina hasta que salga `Maquina M-0X`. Terminar con Ctrl+C. **Al arrancar, `grabar_ruta` sobrescribe `rutas/ronda.csv`.**

Para manejar con un script hay que apagar `seguir_ruta` y publicar en `/cmd_vel_auto`: `seguir_ruta` publica ceros ahí a 20 Hz todo el tiempo.

## La cuenta de las ruedas

En Gazebo las ruedas patinan al girar y `/odom` se queda corto, unos 6° por cada giro de 90°. Giros en el lugar contra la pose real de Gazebo (una corrida de cada uno):

| Giro | Real | Giroscopio | `/odom` |
|---|---|---|---|
| 3 s | 51.77° | 51.67° | 48.25° |
| 12 s | 210.25° | 209.79° | 195.83° |

En una ruta de 10 paradas el error final fue de 0.65 m y 12.2° con `/odom`, contra 0.03 m y 0.3° con `/odom_giro`. Con `/odom` el robot se atoraba en el pasillo de los barriles después de M-02.

**La ruta se graba y se sigue con el mismo tópico:** una grabada con `/odom` no sirve con `/odom_giro` y al revés.

## Anclaje, obstáculos y choques

- **Anclaje:** en cada máquina `seguir_ruta` repite las lecturas de ToF grabadas y corrige la odometría. El ángulo solo se corrige si las dos diagonales ven la máquina. A los 15 s se rinde (`ANCLAJE_FALLIDO`).
- **Obstáculo** a menos de 0.25 m al frente o de 0.15 m en las diagonales: se detiene (`OBSTACULO`), a los 3 s intenta rodearlo (`RODEAR`) y, si no puede, avisa para tomar el control con L1 (`OBSTACULO_ATORADO`).
- **Rampa:** acelera y frena poco a poco (`acel_lineal` 0.5 m/s², `acel_angular` 3.0 rad/s²). La rampa y los 0.15 m no están confirmados en el robot real.
- **Choque:** si la aceleración se aleja de la gravedad más de `umbral_choque` (5 m/s²), registra `CHOQUE`, termina la ronda y queda quieto hasta una orden nueva.

## Silencio al terminar la ronda

Al terminar queda el archivo `ronda_terminada.txt` en la carpeta de datos, y `detector_sonido` y `consulta_mantenimiento` ignoran los códigos hasta que `seguir_ruta` arranque o reciba una orden válida. Para probarlos sueltos con `ros2 run` después de una ronda, hay que borrarlo:

~~~bash
rm -f "${COLMIBOT_DATOS:-$HOME/colmibot_datos}/ronda_terminada.txt"
~~~

## Control por Bluetooth (robot real)

El control se empareja con la Raspberry **una sola vez**. Queda como confiable y después se reconecta solo cada vez que se enciende; `joy_node` (lo lanza `ronda_real.launch.py`) lo lee sin cambiar código.

1. Poner el control en modo de emparejar. **Xbox:** encenderlo y mantener el botón pequeño junto al puerto USB hasta que el logo parpadee rápido (de los Xbox One, solo el modelo 1708 y posteriores tienen Bluetooth; el modelo está bajo la tapa de las pilas). **PS5:** mantener Create + PS hasta que la luz parpadee rápido.
2. En la Raspberry, desde la carpeta del repositorio:

~~~bash
bash src/joystick_teleop/scripts/conectar_control.sh            # control de Xbox
bash src/joystick_teleop/scripts/conectar_control.sh DualSense  # control de PS5
~~~

El script enciende el Bluetooth, busca el control, lo empareja, lo marca como confiable y lo conecta. Debe terminar con `LISTO` y mostrar `/dev/input/js0`. Pide la contraseña de la Raspberry para encender el Bluetooth.

**Botones del árbitro.** `arbitro` usa los índices de `/joy`: `boton_mando` (se mantiene para manejar a mano, 4 por defecto, L1 del control de PS5) y `boton_paro` (activa o libera el paro, 1 por defecto, círculo). Cada control numera distinto sus botones; se revisan con `ros2 run joy joy_node` en una terminal y `ros2 topic echo /joy --field buttons` en otra, y se pasan al lanzar, sin tocar el código:

~~~bash
ros2 launch colmibot_puente ronda_real.launch.py modo:=grabar boton_mando:=<indice> boton_paro:=<indice>
~~~

El script todavía no se ha probado en la Raspberry con el control real.

## Robot real (pendiente)

`ros2 launch colmibot_puente ronda_real.launch.py modo:=grabar` (o `detectar`). No se ha probado en el robot. Falta:

- Firmware que envíe encoders, IMU y ToF. Sin `/odom`, `seguir_ruta` ignora las órdenes.
- `ronda_real` sigue con `/odom`. Antes de usar `odometria_giro` hay que medir en el BMI270 el eje, el signo y el sesgo del giro (`puente_esp32` lo publica en bruto; `odometria_giro` tiene `signo_giro`, pero no quita el sesgo).
- Ajustar `umbral_choque`.
