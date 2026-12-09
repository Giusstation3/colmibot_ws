# colmibot_puente

Movimiento de COLMIBOT: puente con la ESP32, arbitraje de velocidad, grabación y seguimiento de la ruta y odometría con giroscopio.

## Nodos

| Ejecutable | Qué hace |
|---|---|
| `puente_esp32` | Manda `/cmd_vel` a la ESP32 por serial y publica `/odom`, `/joint_states`, `/imu/data_raw` y `/tof/*` con lo que ella envía |
| `arbitro` | Publica `/cmd_vel` a 20 Hz: manual mientras se mantiene L1, automático si no. El círculo (B en Xbox) o `/orden_paro` activan o liberan el paro; lo avisa en `/paro`. Con `vigilar_panel`, sin control ni `/panel_vivo` activa el paro |
| `grabar_ruta` | Guarda la ruta en `rutas/ronda.csv` mientras se maneja el robot. Empieza y termina con X o con `/orden_grabar` |
| `seguir_ruta` | Repite la ruta, se ancla en cada máquina, evita obstáculos y detecta choques |
| `odometria_giro` | Publica `/odom_giro`: rumbo del giroscopio y distancia de las ruedas |

El firmware del repositorio (`esp32_puente/esp32_puente.ino`) mueve los motores y envía encoders (50 Hz), IMU (50 Hz) y ToF (10 Hz). Ver [Robot real](#robot-real).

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

`ronda_real` y `ronda_sim` ya traen `grabar_ruta`; no hay que abrir otro. Está quieto hasta que se presiona **X** (`boton_grabar`, 2) o llega `empezar` por `/orden_grabar` (lo manda el panel cuando no hay control). Otra vez X, o `terminar`, guarda la ruta. Avisa por `/grabando` (true o false, cada 0.5 s). **No empieza mientras va una RONDA** (`/en_ronda`, lo publica `seguir_ruta`): un X a media ronda no sobrescribe la ruta.

En el robot real `arbitro` arranca en paro y el paro también bloquea LB. Para grabar: **B** libera el paro → **X** empieza → mantener **LB** y manejar → **X** termina.

Manejar desde el inicio con L1 presionado y detenerse frente a cada máquina hasta que salga `Maquina M-0X`. **Al empezar, `grabar_ruta` sobrescribe `rutas/ronda.csv`**; antes guarda la anterior como `rutas/ronda_FECHA.csv` si tenía varios puntos. Sin `/odom` no empieza.

**Iniciar la ronda.** Con **Y** (`boton_iniciar` de `seguir_ruta`, 3) o con `RONDA` en `/maquina_objetivo`. Y se ignora mientras se graba o si ya va una ronda. `seguir_ruta` avisa por `/en_ronda` (true o false, cada 0.5 s y al cambiar). En el robot real, `arbitro` arranca en paro (`paro_inicial`): B o `liberar` en `/orden_paro` lo liberan. Con `vigilar_panel` (solo `ronda_real`), si no llega `/joy` ni `/panel_vivo` durante `tiempo_panel` (0.75 s) activa el paro: sin control, el robot solo se mueve con la página del panel abierta.

**Dónde debe estar el robot al empezar.** La ruta se guarda en las coordenadas de la odometría, y la odometría no se entera si el robot se carga a mano. En el robot real, `ronda_real` pone `alinear_inicio`: al pedir la ronda completa, `seguir_ruta` toma que el robot **está en el primer punto de la ruta** y ajusta la odometría a eso. Hay que **colocarlo a mano en el inicio, orientado como al grabar**, y presionar Y; no hace falta reiniciar el servicio. Sin esto, el robot cree que sigue donde terminó la grabación y vuelve al inicio recorriendo la ruta al revés, o gira en su lugar buscándola. Una orden a una sola máquina (`M-03`) no se alinea: necesita saber dónde está. Tampoco se alinea si ya iba una ronda (el botón **Reiniciar ronda** del panel manda `RONDA` a media ruta): el robot no está en el inicio, así que conserva su posición y vuelve al inicio por la ruta. En la simulación el parámetro está apagado, porque el robot ya empieza en el inicio.

En el robot real, `seguir_ruta` usa `vel_lineal` 0.30 m/s y `vel_angular` 1.2 rad/s (en el launch), cerca de lo que manda el control manual. Con 0.15 y 0.8, el PWM era demasiado bajo y las ruedas arrancaban muy lento. Son valores sin confirmar: ajustarlos con el robot.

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

**Control de Xbox Series (Bluetooth LE).** Con la configuración por defecto de BlueZ, el control se empareja pero se cae a los 70 s o antes y su luz parpadea sin parar (se reconecta y se vuelve a caer). Pasa porque BlueZ no le entrega su identidad y el control da por incompleto el emparejado. Se arregla en la Raspberry agregando esto a `/etc/bluetooth/main.conf` (guardar una copia antes):

~~~ini
[General]
Privacy = device
JustWorksRepairing = confirm

[LE]
MinConnectionInterval = 7
MaxConnectionInterval = 9
ConnectionLatency = 0
ConnectionSupervisionTimeout = 200
~~~

Después:

~~~bash
sudo systemctl restart bluetooth
bluetoothctl remove <MAC del control>
bash src/joystick_teleop/scripts/conectar_control.sh
~~~

Poner el control en modo de emparejar justo antes de correr el script: ese modo dura poco y, si el script tarda en encontrarlo, falla con `ConnectionAttemptFailed`. Con esto el control aguantó 150 s conectado y `/joy` llegó a ~11 Hz. `Privacy = device` puede impedir emparejar otros dispositivos Bluetooth; si pasa, se quita esa línea. El driver `xpadneo` no hizo falta para arreglar la caída.

El usuario de la Raspberry tiene que estar en el grupo `input` (`sudo usermod -aG input $USER` y volver a entrar), si no `joy_node` no puede leer el control. Con un control de Xbox, A es el botón 0, B el 1 y LB el 4, así que los valores por defecto de `arbitro` sirven: LB se mantiene para manejar y B activa el paro.

## Puesta en marcha en la Raspberry

Así llegamos a tener el robot real hablando con ROS.

**Conexión.** La computadora y la Raspberry se unen con un cable USB LAN y la conexión de red en modo compartido (NetworkManager). La Raspberry queda en `10.42.0.x` y se encuentra como `colmibot-desk.local`. Para entrar: `ssh colmibot@colmibot-desk.local`; con `ssh-copy-id` ya no pide la contraseña cada vez. Si la Raspberry se apaga, el enlace tarda uno o dos minutos en volver.

**Orden de las pruebas.** Una cosa a la vez, con las ruedas en el aire para los motores: motores, encoders, `/odom`, ToF, IMU, cámara y control.
**Cosas que nos pasaron:**

| Qué se veía | Qué era |
|---|---|
| Los motores no se movían | El cable de tierra del driver estaba en la fila V de la placa de expansión y no en la G |
| Avanzar giraba las ruedas hacia atrás | El sentido estaba al revés; se corrige con `NIVEL_ADELANTE` |
| `/odom` retrocedía al avanzar | El encoder derecho cuenta al revés; se corrige con `SIGNO_ENC_DER` |
| Dos ToF contestaban en la misma dirección | Hay que cambiar la dirección de cada uno antes de iniciarlo, con los demás apagados por XSHUT |
| Un ToF se veía muerto al arrancar | A veces solo se leía demasiado pronto; se valida con una lectura antes de darlo por bueno |
| `joy_node` no recibía nada | Al usuario le faltaba el grupo `input` |
| La cámara no abría | Al usuario le faltaba el grupo `video` |

**Respaldo.** La ESP32 ya traía un programa cargado. Antes de reemplazarlo lo guardamos con `esptool read_flash` (a 230400, a 460800 falló) para poder devolverlo. El `esptool` de apt estaba roto; el oficial va en un entorno virtual.

## Robot real

`ros2 launch colmibot_puente ronda_real.launch.py modo:=grabar` (o `detectar`).

**Firmware.** Se compila y se carga desde la Raspberry (el robot lleva la ESP32 conectada por USB):

~~~bash
arduino-cli compile --fqbn esp32:esp32:esp32doit-devkit-v1 --build-path ~/esp32_build src/colmibot_puente/esp32_puente
arduino-cli upload  --fqbn esp32:esp32:esp32doit-devkit-v1 -p /dev/ttyUSB0 --build-path ~/esp32_build src/colmibot_puente/esp32_puente
~~~

Hace falta el núcleo `esp32:esp32` de arduino-cli y las librerías `VL53L0X` (Pololu) y `SparkFun BMI270 Arduino Library`. El usuario debe estar en los grupos `dialout` (puerto USB), `video` (cámara) e `input` (control). Antes de cargar conviene guardar el firmware que traía la ESP32 con `esptool read_flash`.

Qué envía la ESP32 por serial a 115200: `E,izq,der` (cuentas de los encoders, 50 Hz), `T,izq,frontal,der` en mm (10 Hz), `I,ax,ay,az,gx,gy,gz` en m/s² y rad/s (50 Hz). Recibe `M,izq,der` (PWM de -255 a 255) y `Z` (recalibrar el sesgo del giroscopio con el robot quieto). El giroscopio se calibra al arrancar, así que el robot debe estar quieto al encenderlo o al abrir el puerto serie.

**Probado en el robot (8 dic).**

| Parte | Resultado |
|---|---|
| Motores | Giran en el sentido correcto (`NIVEL_ADELANTE`) |
| Encoders | 1920 cuentas por vuelta; el derecho cuenta al revés y se corrige con `SIGNO_ENC_DER` |
| `/odom` | Llega a ~47 Hz |
| ToF frontal | Mide bien. El izquierdo y el derecho no responden y se reportan como 8190 (fuera de alcance) |
| IMU | Un giro de 90° a mano integró +88.6°; deriva en reposo de ~1.5°/min |
| Cámara | C920 en `/image_raw`, 640x480 a ~15 fps; el video web sale por el puerto 8080 |
| Control Bluetooth | Estable con la configuración de arriba |

**Pendiente.**

- **ToF laterales.** Sin el izquierdo y el derecho, el anclaje de dos diagonales, el freno diagonal y el paso de lado no funcionan; el robot solo ve al frente.
- **Ruta.** `ronda.csv` no está grabada en el robot real: el primer intento casi no se movió. Hay que enseñarla de nuevo (la de Gazebo no sirve porque se grabó con otra odometría).
- **`odometria_giro`.** `ronda_real` sigue con `/odom`. Falta probar `/odom_giro` en el robot y recalibrar el giroscopio con `Z` antes de cada ronda, porque deriva.
- **Voltaje de los encoders.** Falta revisar si se alimentan con 3.3 V o con 5 V.
- **Lector de códigos y micrófono.** En la Raspberry falta instalar `pyzbar` (sin él `lector_codigos` se cierra) y no hay micrófono conectado, así que `detector_sonido` no oye nada.
- **`umbral_choque`.** Ajustarlo con choques reales.
