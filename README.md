# colmibot_ws - COLMIBOT

Repositorio del equipo para el Seminario de Titulación (ITAM). Contiene los paquetes de ROS 2 Jazzy (Ubuntu 24.04) desarrollados para el robot móvil diferencial COLMIBOT: control con joystick, representación virtual en RViz y simulación en Gazebo.

**Integrantes:** Juan Pablo Cano Rubio, Giuseppe Valencia Carrillo y Xóchitl Axalli López Chavarría.

## Contenido

1. [Estructura del repositorio](#estructura-del-repositorio)
2. [Proyecto final - Módulos del sistema de inspección](#proyecto-final---módulos-del-sistema-de-inspección)
3. [Actividad 10 - Gemelo digital: COLMIBOT en Gazebo con joystick](#actividad-10---gemelo-digital-colmibot-en-gazebo-con-joystick)
4. [Actividad 9 - Representación virtual del robot en RViz](#actividad-9---representación-virtual-del-robot-en-rviz)

## Estructura del repositorio

    colmibot_ws/
    ├── README.md
    ├── docs/
    │   └── datos_fisicos.csv              # masas, centros de masa e inercias medidos en SolidWorks
    └── src/
        ├── colmibot_camara/               # cámara: códigos, fotos y video web (Axalli)
        │   ├── colmibot_camara/           # camara_opencv, lector_codigos, fotos_ronda, imagen_prueba,
        │   │                              # decisiones y decisiones_vision (Gemini Decisions API)
        │   └── launch/                    # camara, prueba_sin_camara y simulacion (.launch.py)
        ├── colmibot_datos/                # datos, registros y audio (JuanPa)
        │   ├── colmibot_datos/            # maquinas, registro, mantenimiento, consulta_mantenimiento,
        │   │                              # generador, sonido, detector_sonido
        │   └── datos/maquinas.csv
        ├── colmibot_mundo/                # mundo de Gazebo y audios de prueba (JuanPa)
        │   ├── audio/                     # normal, anormal, anormal_M-01..03 y ambiente (.wav), base_sim.json
        │   ├── textures/                  # códigos de barras de los paneles (M-01, M-02, M-03)
        │   ├── worlds/planta.sdf          # mundo generado por generar_mundo.py
        │   └── generar_mundo.py, generar_audio.py
        ├── colmibot_puente/               # puente con la ESP32 y ruta (Giuseppe)
        │   ├── colmibot_puente/           # puente_esp32, arbitro, grabar_ruta, seguir_ruta, odometria_giro
        │   ├── launch/                    # ronda_sim y ronda_real (.launch.py)
        │   ├── esp32_puente/              # firmware esp32_puente.ino
        │   └── README.md                  # nodos, ronda en simulación y pendientes
        ├── joystick_teleop/               # control con joystick
        │   ├── joystick_teleop/
        │   │   ├── joy_turtle_teleop.py   # control de Turtlesim
        │   │   └── joy_robot_teleop.py    # control del robot (publica /cmd_vel)
        │   ├── launch/
        │   │   ├── joy_turtle_teleop.launch.py
        │   │   └── joy_robot_teleop.launch.py
        │   ├── scripts/conectar_control.sh  # empareja el control por Bluetooth
        │   ├── package.xml
        │   └── setup.py
        ├── panel_colmibot/                # panel web de la simulación (JuanPa)
        │   ├── panel_colmibot/            # panel, avance, evidencia
        │   ├── web/index.html             # la página
        │   └── README.md                  # cómo usarlo
        └── robot_description/             # modelo del robot
            ├── launch/
            │   ├── display.launch.py      # RViz + sliders de las ruedas
            │   └── gazebo.launch.py       # simulación completa en Gazebo con joystick
            ├── meshes/                    # chasis, ruedas, rueda loca, cámara, IMU y ToF (.stl)
            ├── rviz/
            │   └── display.rviz
            ├── urdf/
            │   └── colmibot.urdf
            ├── package.xml
            └── setup.py

---

## Proyecto final - Módulos del sistema de inspección

Módulos del sistema de rondas de inspección autónomas de COLMIBOT. Cada integrante desarrolla sus módulos en un paquete propio; se comunican por tópicos de ROS 2 y por las funciones del paquete `colmibot_datos`.

### Distribución del trabajo

| Integrante | Módulos | Paquete |
|---|---|---|
| Giuseppe | Puente Pi ↔ ESP32, evasión de obstáculos (R1), IMU (R2), navegación a la máquina indicada (R5), control manual e integración (R8) | Por documentar |
| Axalli | Fotos de la ronda (R3), lectura de códigos de barras (R5) y video en vivo (R6) | `colmibot_camara` |
| JuanPa | Catálogo de máquinas, bitácora de eventos, guardado de fotos, registro de mantenimiento (R7), generador de códigos de barras y detección de sonidos anormales (R4) | `colmibot_datos` |

### Interfaces entre módulos

| Interfaz | Tipo | Quién la produce | Quién la usa |
|---|---|---|---|
| `/codigo_detectado` | `std_msgs/String`, solo el código (por ejemplo `"M-03"`) | `lector_codigos` (Axalli) | Navegación (Giuseppe) y `fotos_ronda` (Axalli) |
| `/codigo_completo` | `std_msgs/String`, texto completo del código (por ejemplo `"M-03\|20261130"`) | `lector_codigos` (Axalli) | `consulta_mantenimiento` (JuanPa) |
| `/maquina_objetivo` | `std_msgs/String`, un código de máquina o `RONDA` | Comando del técnico | `seguir_ruta` (Giuseppe) |
| `/alerta_sonido` | `std_msgs/String`, descripción del sonido anormal | `detector_sonido` (JuanPa) | — |
| `/image_raw` | `sensor_msgs/Image` | `camara_opencv` o la cámara de Gazebo | `lector_codigos` y `fotos_ronda` (Axalli) |
| `/cmd_vel_manual` y `/cmd_vel_auto` | `geometry_msgs/Twist` | Joystick y `seguir_ruta` | `arbitro` (Giuseppe), que publica `/cmd_vel` |
| `/odom` | `nav_msgs/Odometry` | `puente_esp32` o Gazebo | `grabar_ruta` y `seguir_ruta` (Giuseppe) |
| `datos/maquinas.csv` | CSV `codigo,nombre,ubicacion` | JuanPa | Todos |
| `registrar_evento(tipo, detalle)` | Función de Python | JuanPa | Giuseppe, JuanPa y Axalli |
| `guardar_foto(imagen, maquina)` | Función de Python | JuanPa | Axalli |

Para indicar la máquina destino en una demostración:

~~~bash
ros2 topic pub /maquina_objetivo std_msgs/msg/String "data: 'M-03'"
~~~

### Cámara y máquina indicada (`colmibot_camara`) - Axalli

#### Qué hace

| Nodo | Requisito | Qué hace |
|---|---|---|
| `camara_opencv` (nodo `camara`) | — | Lee la cámara con OpenCV y publica cada imagen en `/image_raw` (`sensor_msgs/Image`) |
| `lector_codigos` | R5 | Se suscribe a `/image_raw`, busca códigos Code 128 con `pyzbar` y publica la máquina en `/codigo_detectado`; si el código trae fecha (`M-01\|20261130`), publica además el texto completo en `/codigo_completo`. Ignora códigos que no estén en `maquinas.csv` y no repite el mismo código antes de 2 s |
| `fotos_ronda` | R3 | Cuando llega un código a `/codigo_detectado` durante una ronda activa (`iniciar_ronda()` ... `finalizar_ronda()`), guarda la imagen más reciente con `guardar_foto(imagen, maquina)` y registra el evento `FOTO` con `registrar_evento`. Toma una sola foto por máquina en cada ronda y no toma fotos fuera de una ronda |
| `clips_ronda` | R6 | Cuando llega una máquina a `/llegada` durante una ronda activa, graba `duracion_s` segundos (10 por defecto) de `/image_raw` y guarda `AAAA-MM-DD_HH-MM-SS_MAQUINA.mp4` en la carpeta de la ronda, junto a las fotos; registra el evento `CLIP` |
| `web_video_server` (paquete `web_video_server`) | R6 | Sirve el video de `/image_raw` en una página web, en el puerto 8080 |
| `imagen_prueba` | Pruebas | Publica una imagen de archivo en `/image_raw`, para probar el sistema sin cámara |

#### Arquitectura de comunicación

    Cámara → camara_opencv → /image_raw ─┬→ lector_codigos → /codigo_detectado ("M-03")
                                         ├→ fotos_ronda → guardar_foto() + registrar_evento('FOTO')
                                         ├→ clips_ronda (con /llegada) → clip .mp4 + registrar_evento('CLIP')
                                         └→ web_video_server → http://<IP>:8080/stream?topic=/image_raw

#### Dependencias

~~~bash
sudo apt install python3-pyzbar python3-opencv ros-jazzy-web-video-server ros-jazzy-cv-bridge v4l-utils
~~~

| Librería | La usa | Instalación |
|---|---|---|
| pyzbar (y libzbar) | `lector_codigos` | apt: `python3-pyzbar` (instala `libzbar0t64`) |
| cv_bridge | Conversión entre imágenes de ROS y OpenCV | apt: `ros-jazzy-cv-bridge` |
| OpenCV | `camara_opencv`, lectura de la cámara | apt: `python3-opencv` |
| web_video_server | Video en vivo (R6) | apt: `ros-jazzy-web-video-server` |
| colmibot_datos | `guardar_foto`, `registrar_evento`, `cargar_maquinas` | Paquete de este repositorio |

#### Compilar

~~~bash
cd ~/colmibot_ws
colcon build --packages-select colmibot_datos colmibot_camara
source install/setup.bash
~~~

#### Ejecutar con la cámara

~~~bash
ros2 launch colmibot_camara camara.launch.py
ros2 launch colmibot_camara camara.launch.py dispositivo:=/dev/video2
~~~

Por defecto usa `/dev/video0`; con `dispositivo:=` se elige otra cámara. Las cámaras conectadas se ven con `v4l2-ctl --list-devices`.

#### Ejecutar sin cámara (prueba)

~~~bash
ros2 run colmibot_datos generar_codigos
ros2 launch colmibot_camara prueba_sin_camara.launch.py
~~~

Publica `~/colmibot_datos/codigos/M-01.png` como si fuera la cámara. Para simular que el robot llega a otra máquina, en otra terminal:

~~~bash
ros2 param set /imagen_prueba ruta ~/colmibot_datos/codigos/M-03.png
~~~

#### Ejecutar en simulación (Gazebo)

En simulación la imagen la publica la cámara de Gazebo en `/image_raw`, así que no se lanza `camara_opencv`.

~~~bash
# Terminal 1: Gazebo con el mundo de la planta
cd ~/colmibot_ws && source /opt/ros/jazzy/setup.bash && source install/setup.bash
WORLD=$(ros2 pkg prefix colmibot_mundo)/share/colmibot_mundo/worlds/planta.sdf
QT_QPA_PLATFORM=xcb LIBGL_ALWAYS_SOFTWARE=1 ros2 launch robot_description gazebo.launch.py world:=$WORLD x:=-4.0 y:=-2.4 z:=0.05

# Terminal 2: lector, fotos y video web (esperar a que salga "Lector listo")
ros2 launch colmibot_camara simulacion.launch.py
~~~

Las fotos solo se toman con una ronda activa:

~~~bash
python3 -c "from colmibot_datos.registro import iniciar_ronda; print(iniciar_ronda())"
# ... el robot pasa frente a las máquinas ...
python3 -c "from colmibot_datos.registro import finalizar_ronda; finalizar_ronda()"
~~~

Para colocar el robot frente a una máquina sin manejarlo (por ejemplo, frente a M-01, mirando al sur):

~~~bash
gz service -s /world/planta/set_pose --reqtype gz.msgs.Pose --reptype gz.msgs.Boolean --timeout 10000 --req "name: 'colmibot', position: {x: -2.5, y: -2.4, z: 0.05}, orientation: {x: 0, y: 0, z: -0.7071, w: 0.7071}"
~~~

| Máquina | Panel del código | Posición del robot (x, y) | Orientación (z, w) |
|---|---|---|---|
| M-01 | (-2.5, -3.0), mira al norte | (-2.5, -2.4) | (-0.7071, 0.7071), mira al sur |
| M-02 | (2.5, -3.0), mira al norte | (2.5, -2.4) | (-0.7071, 0.7071), mira al sur |
| M-03 | (2.5, 3.0), mira al sur | (2.5, 2.4) | (0.7071, 0.7071), mira al norte |

#### Video al llegar (R6)

La ruta del video en las rondas es el clip al llegar: `seguir_ruta` publica la máquina en `/llegada` y `clips_ronda` graba `duracion_s` segundos (10, lo que el robot espera en cada máquina) en la carpeta de la ronda, como `AAAA-MM-DD_HH-MM-SS_MAQUINA.mp4`, y registra el evento `CLIP`. Los cuadros por segundo del archivo se calculan con las imágenes que llegaron, así que el clip dura lo que la espera aunque la simulación vaya lenta. Solo graba con una ronda activa y un clip a la vez. El del último punto puede registrarse justo después de `FIN_RONDA`.

#### Video en vivo (R6)

Es solo para ver la cámara mientras se prueba; no guarda nada.

En la misma computadora: `http://localhost:8080/stream?topic=/image_raw`. Desde otra computadora de la misma red: `http://<IP del robot>:8080/stream?topic=/image_raw` (la IP se ve con `hostname -I`).

#### Comprobaciones

~~~bash
ros2 topic echo /codigo_detectado
find ~/colmibot_datos/rondas -name "*.jpg" | sort | tail -5
tail -5 ~/colmibot_datos/eventos.log
~~~

#### Parámetros

| Nodo | Parámetro | Valor por defecto | Descripción |
|---|---|---|---|
| `lector_codigos` | `topico_imagen` / `topico_codigo` | `/image_raw` / `/codigo_detectado` | Tópicos de entrada y salida |
| `lector_codigos` | `topico_completo` | `/codigo_completo` | Tópico para el texto completo (máquina y fecha) |
| `lector_codigos` | `intervalo_repeticion` | `2.0` | Segundos mínimos para volver a publicar el mismo código |
| `lector_codigos` | `solo_maquinas_conocidas` | `true` | Ignora códigos que no estén en `maquinas.csv` |
| `fotos_ronda` | `solo_durante_ronda` | `true` | Solo toma fotos mientras hay una ronda activa |
| `fotos_ronda` | `una_por_maquina` | `true` | Una sola foto por máquina en cada ronda |
| `fotos_ronda` | `intervalo_misma_maquina` | `10.0` | Segundos mínimos entre dos fotos de la misma máquina (si `una_por_maquina` es `false`) |
| `clips_ronda` | `topico_imagen` / `topico_llegada` | `/image_raw` / `/llegada` | Tópicos de entrada |
| `clips_ronda` | `duracion_s` | `10.0` | Segundos que dura cada clip |
| `clips_ronda` | `max_cuadros` | `600` | Tope de cuadros en memoria por clip |
| `imagen_prueba` | `ruta` / `frecuencia` | `~/colmibot_datos/codigos/M-01.png` / `5.0` | Imagen publicada y veces por segundo |
| `camara` (`camara_opencv`) | `dispositivo` | `/dev/video0` | Cámara a usar |
| `camara` (`camara_opencv`) | `ancho` / `alto` / `fps` | `640` / `480` / `15.0` | Resolución e imágenes por segundo |

#### Pruebas realizadas

- `pyzbar` leyó correctamente los tres códigos generados por `generar_codigos` (`M-01`, `M-02` y `M-03`, tipo `CODE128`).
- Con `prueba_sin_camara.launch.py`: `lector_codigos` publicó `M-01` en `/codigo_detectado` y, al cambiar la imagen, `M-03`; `fotos_ronda` guardó las fotos en la carpeta de la ronda con el nombre `AAAA-MM-DD_HH-MM-SS_MAQUINA.jpg` y registró los eventos `FOTO` en `eventos.log`.
- El video se vio en Firefox en `http://localhost:8080/stream?topic=/image_raw`.
- Con la cámara Logitech C920 del robot conectada por USB a la máquina virtual, `camara.launch.py` leyó el código `M-02` mostrado en pantalla y `fotos_ronda` guardó la foto tomada por la cámara.
- **Pendiente:** montar el sistema en la Raspberry Pi 5 del robot, ver el video desde otra computadora de la red y la prueba de lectura de códigos impresos a la distancia de trabajo (9 de 10 intentos).

#### Hoja de pruebas con la cámara real

Fecha: 2026-12-03. Equipo: laptop Lenovo IdeaPad, Ubuntu 24.04 en máquina virtual (VirtualBox 7.2.22), cámara C920 en modo Webcam (por USB directo la imagen salía corrupta; en modo Webcam llegaron unas 2 a 3 imágenes por segundo y a veces se detenía). Distancia de trabajo: 20 cm (medida con el código en pantalla).

| Prueba | Requisito | Procedimiento | Criterio | Resultado | ¿Pasa? |
|---|---|---|---|---|---|
| P1 | R5 | 10 intentos por código impreso (M-01, M-02, M-03) | ≥ 9 de 10 | 10 de 10 con el código impreso de M-02 (verificado en vivo; no se guardó registro). M-01 y M-03 impresos no se probaron (en pantalla sí se leyeron) | Sí, con M-02 |
| P2 | R5 | Código que no está en maquinas.csv | No se publica | Con una botella de agua no se publicó nada; después M-01 sí se leyó | Sí |
| P3 | R3 | Ronda con M-01, M-02 y M-03 (códigos en pantalla) | Carpeta con fotos bien nombradas y eventos FOTO | Ronda 2026-12-03_17-17-00 con fotos de las tres máquinas y eventos INICIO_RONDA, FOTO y FIN_RONDA | Sí |
| P4 | R6 | Video en la misma computadora | Se ve en vivo | Se vio en Firefox, con pocas imágenes por segundo | Sí |
| P5 | R6 | Video desde otra computadora de la red | Se ve en vivo | Se vio en vivo desde otra computadora de la red | Sí |

#### Hoja de pruebas en simulación

Fecha: 2026-12-05. Equipo: Ubuntu 24.04 en máquina virtual VMware (sin GPU), Gazebo Sim 8.15, mundo `planta.sdf`, `simulacion.launch.py`. El robot se colocó frente a cada panel, a 0.6 m, con el servicio `set_pose` de Gazebo; esta prueba no valida el manejo ni la navegación.

| Prueba | Requisito | Procedimiento | Criterio | Resultado | ¿Pasa? |
|---|---|---|---|---|---|
| S1 | R5 | Robot frente a M-01, M-02 y M-03 | Se publica el código correcto en `/codigo_detectado` | Se publicaron `M-01`, `M-02` y `M-03`, cada uno frente a su máquina | Sí |
| S2 | R3 | Ronda `2026-12-05_14-18-06` pasando por las tres máquinas | Una foto por máquina en la carpeta de la ronda, con eventos `FOTO` | 3 fotos (`M-01`, `M-02`, `M-03`) y eventos `INICIO_RONDA`, 3 `FOTO` y `FIN_RONDA` | Sí |
| S3 | R3 | Robot frente a M-03 durante 15 s después de `FIN_RONDA` | No se toman fotos ni se crean carpetas | `fotos_ronda` respondió "no hay ronda activa: no se toma foto" y no se creó ninguna carpeta | Sí |
| S4 | R6 | Video en Firefox: `http://localhost:8080/stream?topic=/image_raw` | Se ve la cámara simulada | Se vieron los paneles de M-01, M-02 y M-03 con su código, con pocas imágenes por segundo | Sí |

#### Problemas encontrados y soluciones

| Problema | Causa | Solución |
|---|---|---|
| `apt` no encontraba `libzbar0` | En Ubuntu 24.04 el paquete se llama `libzbar0t64` | Se instala solo como dependencia de `python3-pyzbar` |
| `pip: orden no encontrada` al instalar `python-barcode` | `pip` no venía instalado en la máquina virtual | `sudo apt install python3-pip` |
| `No module named 'barcode'` al generar los códigos | `python-barcode` no está en los repositorios de Ubuntu | `pip install --break-system-packages python-barcode` |
| La cámara no mandaba imágenes a la máquina virtual (`Failed mapping device memory`, `select() timeout`) | El controlador USB de la máquina virtual estaba en USB 2.0 | Con la máquina virtual apagada, **VM → Settings → USB Controller → USB 3.1**; después **VM → Removable Devices → (cámara) → Connect** |
| `v4l2_camera_node` se cerraba al arrancar: `parameter 'white_balance_temperature' ... doesn't comply with integer range` | `v4l2_camera` intenta configurar un valor de balance de blancos que la C920 no acepta | Se creó el nodo `camara_opencv`, que lee la cámara con OpenCV y publica en `/image_raw`; el resto del sistema no cambió |
| `Todavia no llega ninguna imagen` al arrancar | `lector_codigos` publicó el primer código antes de que `fotos_ronda` recibiera una imagen | No requiere cambios: la siguiente detección, 2 s después, ya toma la foto |
| `Could not resolve host: github.com` | La red NAT de VMware se queda sin conexión | Reiniciar la máquina virtual o los servicios **VMware NAT Service** y **VMware DHCP Service** en Windows |
| En simulación, `set_pose` respondió `Service call timed out` y el robot llegó a M-03 después de `FIN_RONDA` | La máquina virtual sin GPU es lenta; además los nodos tardaron cerca de un minuto en arrancar | Esperar a que salga `Lector listo` antes de iniciar la ronda, `--timeout 10000` en `set_pose` y 20 s frente a cada máquina |
| Con el robot quieto frente a una máquina se tomaba una foto cada 10 s, y después de `FIN_RONDA` se creaba otra carpeta de ronda | `fotos_ronda` tomaba fotos sin revisar si había ronda activa, y `guardar_foto` crea una ronda nueva si no hay ninguna | `fotos_ronda` ahora solo toma fotos con una ronda activa y una por máquina en cada ronda (parámetros `solo_durante_ronda` y `una_por_maquina`) |

#### Gemini Decisions API

Usa la API Gemini Decisions de Google para que el robot detecte peligros en lo que ve la cámara (humo, llamas, personas, obstáculos, derrames y piezas sueltas) y revise el estado de una máquina al llegar a ella. Son dos cosas: `decisiones`, un comando que se corre a mano con una foto, y `decisiones_vision`, un nodo que vigila la cámara durante la ronda y avisa. Ninguno mueve ni frena el robot.

##### Qué es la API

Decisions (modelo `gemini-decision-1`) responde preguntas de opción cerrada sobre una imagen, un audio o un video. No escribe texto: para cada pregunta devuelve una probabilidad. Usamos dos tipos de pregunta: sí o no (`noul`), que devuelve la probabilidad de sí, y elegir una opción (`choice`), que devuelve una probabilidad por opción. Cada respuesta trae también una **confianza**, que es el valor más alto entre la probabilidad de sí y la de no.

Se pueden mandar hasta 1000 preguntas en una sola llamada y la espera casi no crece con su número. Solo se cobra lo que se manda (la imagen y el texto), no la respuesta.

##### El comando `decisiones`

`decisiones` (`colmibot_camara/decisiones.py`) toma una foto, manda un juego de preguntas **en una sola llamada** y muestra, para cada una, la respuesta, la confianza y un veredicto. Usa solo la librería estándar de Python, así que no hay nada que instalar.

| Juego | Para qué | Preguntas |
|---|---|---|
| `peligros` | Mientras el robot patrulla | humo, llamas, persona, obstáculo, derrame y pieza suelta |
| `maquina` | Al llegar a una máquina | luz indicadora (verde, amarilla, roja, apagada u otra), alarma en pantalla, protección abierta y fuga |

~~~bash
ros2 run colmibot_camara decisiones peligros foto.jpg
ros2 run colmibot_camara decisiones maquina foto.jpg
ros2 run colmibot_camara decisiones peligros "http://<IP del robot>:8080/snapshot?topic=/image_raw"
~~~

La imagen tiene que ser JPEG o PNG. La última forma toma una foto del video web del robot en ese momento. Cómo decide:

- Una pregunta de sí o no da **SI** si la probabilidad es de 0.5 o más, y **NO** si es menor.
- Si la confianza es menor a **0.7**, el veredicto es **DUDOSO** y el script pide revisarla a mano. Una respuesta dudosa nunca cuenta como alerta. Ese valor está al inicio del script (`CONFIANZA_MIN`).
- Se levanta una **ALERTA** por cada pregunta con SI y cuando la luz de la máquina es roja.

##### El nodo `decisiones_vision`

Toma el último cuadro de `/image_raw` cada `intervalo_s` segundos y le hace a Google las seis preguntas de `peligros` en una sola llamada. Cuando ve un peligro lo avisa igual que un choque: con un aviso en la terminal y con un evento `PELIGRO` en `eventos.log`. El panel muestra los eventos de la ronda y marca los `PELIGRO` en rojo, así que ahí también se ven. Solo aparecen mientras hay una ronda en curso.

~~~bash
ros2 run colmibot_camara decisiones_vision
~~~

~~~
[WARN] [decisiones_vision]: Peligro: persona (P=0.93, confianza 0.93)
~~~

~~~
2026-12-09 09:48:02 | PELIGRO | persona P=0.93
~~~

- Solo cuenta una respuesta con confianza de 0.7 o más. Las dudosas solo salen como información en la terminal y no se registran.
- Un peligro se avisa cuando aparece. Si sigue ahí, se vuelve a avisar cada `enfriamiento_s` segundos, y si desaparece y vuelve, se avisa de nuevo enseguida.
- Por defecto solo vigila mientras hay una ronda activa, igual que `fotos_ronda`.
- La pregunta tarda alrededor de un segundo y va en otro hilo, así que el nodo no se detiene. Si Google no responde, avisa en la terminal y sigue intentando.
- Si no hay llave, no arranca y lo dice.

| Parámetro | Valor por defecto | Descripción |
|---|---|---|
| `topico_imagen` | `/image_raw` | Imagen a revisar |
| `intervalo_s` | `5.0` | Segundos entre una revisión y la siguiente |
| `enfriamiento_s` | `30.0` | Segundos para repetir el aviso de un peligro que sigue ahí |
| `solo_durante_ronda` | `true` | Solo vigila mientras hay una ronda activa |
| `confianza_min` | `0.7` | Confianza mínima para contar una respuesta |

Cada revisión es una llamada a Google, así que con `intervalo_s` de 5 son unas 12 por minuto. Como la llave solo está en la máquina virtual, el nodo corre ahí y lee la cámara por la red.

##### La llave de la API

El script la busca primero en la variable `GEMINI_API_KEY` y después en el archivo `~/.gemini_key`, que solo debe poder leer su dueño (`chmod 600 ~/.gemini_key`; el script avisa si los permisos están abiertos). No se imprime ni se pasa como argumento, para que no quede en el historial de la terminal.

Cada quien necesita su propia llave. Nunca va en el repositorio ni en la Raspberry Pi mientras no tenga firewall y una contraseña nueva, porque quien entre a la Pi podría leerla.

##### Cómo están escritas las preguntas

Van en inglés, porque así son los ejemplos de Google, y cada una se escribe completa porque el modelo no ve el nombre con que la identificamos en el script. La redacción importa más que la resolución de la imagen:

- Con "un tornillo en el *piso*" el modelo fallaba (0.18) cuando el tornillo estaba sobre una mesa, porque al fondo se veía el piso de verdad. Con "en la *superficie*" acertó (0.95). Subir la resolución no cambió nada.
- "Obstáculo" se reescribió varias veces. Con la primera versión, una mochila pegada a la lente daba solo 0.42. La versión actual pregunta si algo sólido, como una caja, una mochila o una persona, llena gran parte de la vista cerca de la cámara. Una persona también cuenta como obstáculo, por decisión del equipo.

Si se agrega una pregunta nueva, conviene probarla con fotos donde sí y donde no esté lo que se busca.

##### Resultados con la cámara del robot

Pruebas con la C920 y unas pocas fotos por caso, así que son un indicio y no una validación. Cada respuesta tardó entre 0.4 y 1.2 segundos, contando la red.

| Peligro | Con el peligro | Sin el peligro |
|---|---|---|
| obstáculo | 0.89 a 0.91 (una mochila, una persona) | 0.08 a 0.14 |
| persona | 0.93 | 0.08 a 0.11 |
| pieza suelta | 0.94 y 0.95 (un tornillo a 20 y a unos 40 cm) | 0.11 a 0.18 |
| derrame | 0.94 (un charco en el piso) | 0.10 a 0.14 |
| llamas | 0.85 (video de fuego en un celular) | 0.06 a 0.10 |
| humo | sin confirmar (0.67, dudoso) | 0.06 a 0.14 |

Falta probar:

- **Humo.** La primera foto no mostraba humo y la segunda tenía reflejos en la pantalla del celular y dedos sosteniéndolo. Hay que repetirla con un video de humo denso y sin fuego, con el celular apoyado.
- **El juego `maquina`**, con una máquina o una luz de color de verdad.
- **Derrame con otros líquidos** y **piezas distintas** a un tornillo.

##### Para qué sirve y para qué no

Se pensó como supervisor, no para manejar: tarda alrededor de un segundo por foto y no planea trayectorias, así que la distancia a los objetos sigue siendo trabajo de los ToF. La cámara aporta lo que los ToF no ven: personas, líquidos, piezas sueltas, humo y el estado de una máquina. En humo y llamas un falso negativo cuesta mucho más que una falsa alarma, así que si se usa en el robot conviene un umbral más bajo (alrededor de 0.5 o 0.6) para esas dos.

Por ahora el nodo solo avisa. Lo que no está hecho: que publique un tópico como `/alerta_vision`, que mande un alto al árbitro cuando haya un peligro y que haga las preguntas de la máquina cuando llegue `/llegada`. Cada foto que se manda sale de la red hacia Google.

### Datos, registros y audio (`colmibot_datos`) - JuanPa

Reúne el catálogo de máquinas, la bitácora de eventos, el guardado de fotos, el registro de mantenimiento (R7), el generador de códigos de barras y la detección de sonidos anormales (R4).

#### Instalación

~~~bash
cd ~/colmibot_ws
colcon build --symlink-install --packages-select colmibot_datos
source install/setup.bash
~~~

#### Dependencias

En una máquina limpia hay que instalarlas antes de compilar:

~~~bash
sudo apt install python3-numpy python3-opencv python3-pil libportaudio2
pip install --break-system-packages python-barcode sounddevice
~~~

| Librería | La usa | Instalación |
|---|---|---|
| numpy | `sonido.py`, `detector_sonido.py` | apt: `python3-numpy` |
| opencv | `guardar_foto` (`registro.py`) | apt: `python3-opencv` |
| python-barcode (y Pillow) | `generar_codigos` | pip: `python-barcode`; apt: `python3-pil` |
| sounddevice (y libportaudio2) | R4 con micrófono | pip: `sounddevice`; apt: `libportaudio2` |

#### Dónde se guardan los datos

Los archivos que se generan al ejecutar quedan en `~/colmibot_datos/` (fuera del repositorio). Se puede cambiar la carpeta con la variable de entorno `COLMIBOT_DATOS`.

| Archivo | Contenido |
|---|---|
| `eventos.log` | Bitácora de eventos |
| `rondas/AAAA-MM-DD_HH-MM-SS/` | Fotos de cada ronda |
| `mantenimiento.csv` | Última fecha de mantenimiento por máquina |
| `codigos/` | Imágenes de los códigos de barras |
| `linea_base_audio.json` | Línea base del ambiente para el detector de sonidos |

#### Catálogo de máquinas

`datos/maquinas.csv` lista las máquinas del área de pruebas. `maquinas.py` lo lee con `cargar_maquinas()`, y lo usan el registro de mantenimiento y el generador de códigos.

~~~csv
codigo,nombre,ubicacion
M-01,Torno CNC,Pasillo A
~~~

#### Bitácora de eventos

~~~python
from colmibot_datos.registro import registrar_evento

registrar_evento('CHOQUE', 'Golpe frontal a 0.3 m/s')
~~~

Agrega una línea a `eventos.log` con este formato:

~~~
2026-11-18 13:05:22 | CHOQUE | Golpe frontal a 0.3 m/s
~~~

Los tipos se escriben en mayúsculas:

| Tipo | Lo registra | Cuándo |
|---|---|---|
| `INICIO_RONDA` y `FIN_RONDA` | `iniciar_ronda()` y `finalizar_ronda()` | Al empezar y terminar una ronda |
| `FOTO` | `fotos_ronda` (R3) | Al guardar la foto de una máquina |
| `CLIP` | `clips_ronda` (R6) | Al guardar el clip de video de una máquina (unos 10 s después de `LLEGADA`) |
| `MANTENIMIENTO` | `consulta_mantenimiento` (R7) | Una vez por visita: la consulta y la fecha que trae el código |
| `SONIDO_ANORMAL` | `detector_sonido` (R4) | Cuando una ventana de audio se aleja de la línea base |
| `LLEGADA` y `CODIGO_CONFIRMADO` | `seguir_ruta` | Al llegar a una máquina y al leer su código ahí |
| `CHOQUE` | `seguir_ruta` (R2) | Cuando la aceleración se aleja de la gravedad más de `umbral_choque`; termina la ronda |
| `OBSTACULO`, `RODEAR` y `OBSTACULO_ATORADO` | `seguir_ruta` (R2) | Al detenerse por un obstáculo, al rodearlo y al no poder pasar |
| `ANCLAJE` y `ANCLAJE_FALLIDO` | `seguir_ruta` | Al corregir la odometría frente a una máquina o al rendirse a los 15 s |

Para ver un ejemplo con tres líneas:

~~~bash
ros2 run colmibot_datos ejemplo_registro
~~~

#### Fotos y rondas

~~~python
from colmibot_datos.registro import iniciar_ronda, guardar_foto, finalizar_ronda

iniciar_ronda()                    # crea la carpeta de la ronda y registra INICIO_RONDA
ruta = guardar_foto(imagen, 'M-01')
finalizar_ronda()                  # registra FIN_RONDA
~~~

- `guardar_foto(imagen, maquina)` recibe la imagen como arreglo de OpenCV, la guarda en la carpeta de la ronda como `2026-11-18_13-05-22_M-01.jpg` y devuelve la ruta completa del archivo.
- Si dos fotos de la misma máquina caen en el mismo segundo, la segunda lleva el sufijo `_2`.
- La ronda en curso se guarda en un archivo, así que nodos distintos comparten la misma carpeta. Si no hay ninguna ronda en curso, `guardar_foto` crea una.

#### Registro de mantenimiento (R7)

~~~bash
ros2 run colmibot_datos mantenimiento registrar M-01
ros2 run colmibot_datos mantenimiento registrar M-01 --fecha 2026-11-18
ros2 run colmibot_datos mantenimiento consultar M-01
~~~

- Sin `--fecha`, `registrar` guarda la fecha de hoy.
- Las fechas van en formato `AAAA-MM-DD`.
- Si el código no existe en `maquinas.csv`, o la fecha no es válida, el programa avisa y no se detiene.

Formato de `mantenimiento.csv`:

~~~csv
codigo,ultima_fecha
M-01,2026-11-18
~~~

#### Códigos de barras

Cada código lleva la máquina y la fecha de su último mantenimiento, con el formato `MAQUINA|AAAAMMDD` (por ejemplo `M-01|20261130`). `/codigo_detectado` sigue llevando solo la máquina (`M-01`); el texto completo va en `/codigo_completo`.

~~~bash
ros2 run colmibot_datos generar_codigos --maquina M-01 --fecha 2026-11-30
~~~

Sin `--fecha` se usa la registrada en `mantenimiento.csv` y, si no hay, la de hoy.

~~~bash
ros2 run colmibot_datos generar_codigos
ros2 run colmibot_datos generar_codigos --salida ~/mis_codigos
~~~

Genera una imagen PNG por máquina del catálogo, en `~/colmibot_datos/codigos/` (`M-01.png`, `M-02.png`, ...). Los códigos son Code 128 a 300 dpi, listos para imprimir. Se leen con librerías como `pyzbar` o `zxing-cpp`; el lector de códigos de barras de OpenCV (`cv2.barcode`) solo reconoce EAN y UPC.

#### Mantenimiento durante la ronda (`consulta_mantenimiento`)

Al ver una máquina registra en la bitácora una sola vez por visita: primero la consulta del último mantenimiento y después la fecha que trae el código. Cuenta como visita nueva si la máquina se deja de ver 10 s (`intervalo_misma_maquina`), si empieza otra ronda o, para el registro, si cambia la fecha del código.

Prueba en Gazebo (5 de diciembre de 2026, ronda con `seguir_ruta` hasta M-01): la bitácora recibió dos líneas `MANTENIMIENTO` en ese orden, además de inicio de ronda, foto, llegada, código confirmado, sonido anormal y fin de ronda. La foto y el mantenimiento quedan antes de la llegada porque el código se lee mientras el robot termina de girar.

#### Detección de sonidos anormales (R4)

Línea base por máquina: en el primer recorrido se corre `detector_sonido` con `modo:=grabar` y en las rondas siguientes con `modo:=detectar`. Al llegar un código en `/codigo_detectado`, escucha 10 s (`duracion_s`) y usa `lineas_base/<maquina>.json`. En estos modos solo escucha en los puntos de control. Sin `modo` funciona con una sola línea base.

Audio de simulación por máquina: `generar_audio.py` (en `colmibot_mundo`) crea `anormal_M-01.wav` (pitido de 2 kHz), `anormal_M-02.wav` (golpe suave) y `anormal_M-03.wav` (chirrido de 6 kHz), todos dentro de los primeros 10 s, que es lo que se escucha en cada máquina. Con `carpeta_audio` y `modo:=detectar`, cada máquina usa su archivo `anormal_<MAQUINA>.wav` y, si no existe, el de `fuente`. La línea base se graba con `normal.wav`.

~~~bash
AUDIO=$(ros2 pkg prefix colmibot_mundo)/share/colmibot_mundo/audio
ros2 run colmibot_datos detector_sonido --ros-args -p modo:=grabar -p fuente:=$AUDIO/normal.wav
ros2 run colmibot_datos detector_sonido --ros-args -p modo:=detectar -p fuente:=$AUDIO/normal.wav -p carpeta_audio:=$AUDIO
~~~

En la ronda completa (`ronda_sim.launch.py`) el launch pasa `modo` (por defecto `grabar`), `fuente` (el WAV del argumento `audio`, `normal.wav`) y `carpeta_audio` (la carpeta de audios de `colmibot_mundo`). La primera ronda va con `modo:=grabar` y guarda las líneas base en `COLMIBOT_DATOS`; la siguiente, con el mismo `COLMIBOT_DATOS`, va con `modo:=detectar` y cada máquina usa su `anormal_<MAQUINA>.wav`. En `ronda_real.launch.py` solo se pasa `modo`: el audio sale del micrófono.

Prueba en Gazebo (5 de diciembre de 2026, robot colocado frente a cada máquina): las tres líneas base se grabaron con `normal.wav` y al detectar salió una alerta por máquina con puntajes distintos: M-01 12.9 (2000-4000 Hz), M-02 9.0 (500-1000 Hz) y M-03 10.0 (4000-8000 Hz). Un audio normal no dio alertas en una prueba aparte fuera de ROS. Los audios son archivos y no prueban el micrófono real.

~~~bash
ros2 run colmibot_datos detector_sonido --ros-args -p modo:=grabar
ros2 run colmibot_datos detector_sonido --ros-args -p modo:=detectar
~~~

El audio se analiza en ventanas de 0.5 s. De cada ventana se miden el volumen y la energía en 6 bandas de frecuencia, y se comparan con una línea base del ambiente normal.

1. Grabar la línea base:

   ~~~bash
   ros2 run colmibot_datos grabar_linea_base --segundos 30
   ros2 run colmibot_datos grabar_linea_base --archivo ambiente.wav
   ~~~

   Con `--dispositivo` se elige el micrófono por nombre o número. Los archivos WAV deben ser de 16 bits a 16 kHz.

2. Ejecutar el detector:

   ~~~bash
   ros2 run colmibot_datos detector_sonido
   ros2 run colmibot_datos detector_sonido --ros-args -p fuente:=prueba.wav
   ~~~

Cuando una ventana se aleja de la línea base más que el umbral, el nodo publica la alerta en `/alerta_sonido` (`std_msgs/String`) y la registra con `registrar_evento('SONIDO_ANORMAL', ...)`.

| Parámetro | Valor por defecto | Descripción |
|---|---|---|
| `fuente` | `micro` | `micro` o la ruta de un archivo WAV |
| `dispositivo` | vacío | Micrófono (nombre o número) |
| `linea_base` | `~/colmibot_datos/linea_base_audio.json` | Archivo de la línea base |
| `umbral` | `4.0` | Desviaciones a partir de las cuales un sonido es anormal |
| `enfriamiento_s` | `5.0` | Segundos mínimos entre dos alertas |

#### Simulación en Gazebo con cámara simulada

El robot tiene una cámara simulada que publica en `/image_raw`, así que `lector_codigos` y `fotos_ronda` funcionan sin cambios. En simulación no se lanza `camara_opencv`.

~~~bash
cd ~/colmibot_ws && source /opt/ros/jazzy/setup.bash && source install/setup.bash
WORLD=$(ros2 pkg prefix colmibot_mundo)/share/colmibot_mundo/worlds/planta.sdf
QT_QPA_PLATFORM=xcb LIBGL_ALWAYS_SOFTWARE=1 ros2 launch robot_description gazebo.launch.py world:=$WORLD x:=-4.0 y:=-2.4 z:=0.05
~~~

Prueba del 3 de diciembre de 2026 (máquina virtual sin GPU):

| Prueba | Resultado |
|---|---|
| Colisión del chasis | El robot se detuvo contra la pared oeste en x = -4.90 |
| Cámara simulada | Cerca de 1.9 imágenes por segundo |
| Lectura de códigos | Se leyeron M-01, M-02 y M-03 |
| Ronda con fotos | Fotos de las tres máquinas y eventos FOTO y FIN_RONDA |

El robot se reposicionó con un comando de Gazebo, por lo que esta ronda no valida manejo ni navegación. El campo de visión de la cámara simulada es aproximado.

#### Ronda en Gazebo con ruta grabada (5 de diciembre de 2026)

Ruta grabada con `grabar_ruta` desde el inicio hasta M-01 y repetida con `seguir_ruta` (orden `RONDA`, `espera:=12.0` para cubrir los 10 s de escucha). Junto con ellos corrieron `arbitro`, `lector_codigos`, `fotos_ronda`, `consulta_mantenimiento` y `detector_sonido`. Gazebo se reinició entre rondas.

| Ronda | Modo y audio | Resultado |
|---|---|---|
| 1 | `grabar`, `normal.wav` | Llegada y código confirmado en M-01, foto, mantenimiento registrado y línea base de M-01 guardada |
| 2 | `detectar`, `anormal.wav` | La bitácora recibió inicio de ronda, mantenimiento, foto, llegada, código confirmado, `SONIDO_ANORMAL` en M-01 (banda 2000-4000 Hz, puntaje 12.9) y fin de ronda |
| 3 | `detectar`, `normal.wav` | La misma bitácora, sin `SONIDO_ANORMAL` |

Límites de la prueba: solo la máquina M-01; el audio sale de archivos WAV y no de un micrófono; `normal.wav` es el mismo audio de la línea base, así que no mide falsas alarmas con otro ruido; no se probaron choque ni obstáculos; los nodos se arrancaron con un launch temporal que no está en el repositorio.

---

## Actividad 10 - Gemelo digital: COLMIBOT en Gazebo con joystick

### Video de demostración

https://drive.google.com/drive/folders/1LXp7g6m840I4MAt03XXF4Ll71zE0mhmG?usp=sharing

### Descripción

Se cargó el modelo del robot (paquete `robot_description` de la actividad anterior) en Gazebo, se le agregó lo necesario para que se comporte como un robot diferencial real (masas, inercias, colisiones, fricción y el plugin de tracción diferencial) y se controla con un joystick comercial mediante ROS 2. Todo el sistema se inicia con un solo archivo launch.

### Distribución del trabajo

| Integrante | Parte |
|---|---|
| Axalli | Nodo `joy_robot_teleop` y su launch: convierte el joystick en comandos de velocidad en `/cmd_vel` |
| JuanPa | Datos físicos medidos en SolidWorks (`docs/datos_fisicos.csv`) y URDF para Gazebo |
| Giuseppe | Integración: `gazebo.launch.py` y puente ROS 2 - Gazebo |

### Herramientas utilizadas

| Herramienta | Uso |
|---|---|
| ROS 2 Jazzy sobre Ubuntu 24.04 | Entorno de trabajo, en máquinas virtuales (VMware y Parallels) |
| Gazebo Sim 8.15 (Harmonic) | Simulador físico |
| `ros_gz_sim` | Abre Gazebo e inserta el robot en el mundo (`create`) |
| `ros_gz_bridge` | Puente que pasa `/cmd_vel` de ROS 2 a Gazebo |
| `robot_state_publisher` | Publica el modelo del robot en `robot_description` |
| `joy` (`joy_node`) | Lee el control de Xbox (probado con Xbox 360 y Xbox Series X) |
| SolidWorks | Obtención de masas, centros de masa e inercias |

Instalación de dependencias:

    sudo apt update
    sudo apt install ros-jazzy-ros-gz ros-jazzy-joy ros-jazzy-robot-state-publisher

### Modificaciones al modelo (`src/robot_description/urdf/colmibot.urdf`)

El URDF de la actividad 9 solo tenía parte visual. Para Gazebo se agregó:

- **Inercia (`<inertial>`) en todos los links:** masa, centro de masa y tensor de inercia reales, medidos en SolidWorks (tabla completa en `docs/datos_fisicos.csv`).

| Link | Masa (kg) |
|---|---|
| `chasis_link` | 1.8204 |
| `rueda_izquierda_link` | 0.0194 |
| `rueda_derecha_link` | 0.0194 |
| `rueda_loca_link` | 0.1238 |
| `camara_link` | 0.3019 |
| `tof_link` | 0.0178 |
| `imu_link` | 0.0030 |
| **Total** | **2.3056** |

- **Colisiones (`<collision>`):** un cilindro por cada rueda motriz (radio 0.030 m, ancho 0.012 m) y dos esferas de radio 0.0135 m para la rueda loca, una adelante y otra atrás (a 0.080 m del centro). Las medidas salen de las mallas STL.
- **Fricción:** ruedas motrices con `mu1 = mu2 = 1.0`; rueda loca con `mu1 = mu2 = 0`, para que deslice sin frenar al robot.
- **Juntas de las ruedas:** tipo `continuous`, con amortiguamiento de 0.01.
- **Plugin `DiffDrive`** (`gz-sim-diff-drive-system`), que convierte `cmd_vel` en el giro de cada rueda:

| Parámetro | Valor |
|---|---|
| `left_joint` / `right_joint` | `rueda_izquierda_joint` / `rueda_derecha_joint` |
| `wheel_separation` | 0.174 m |
| `wheel_radius` | 0.030 m |
| `topic` | `cmd_vel` |
| `odom_topic` / `tf_topic` | `odom` / `/tf` |
| `frame_id` / `child_frame_id` | `odom` / `base_link` |
| `odom_publish_frequency` | 30 Hz |

- **Plugin `JointStatePublisher`** (`gz-sim-joint-state-publisher-system`): publica el ángulo de las ruedas en `joint_states`.
- **Etiqueta `preserveFixedJoint`** en `chasis_to_rueda_loca`, para que Gazebo conserve la rueda loca como link separado y le aplique su fricción.

**Convención de ejes:** en `base_link`, X es el frente del robot, Y la izquierda y Z arriba. El CAD tiene el eje vertical en Y, por eso la junta `base_to_chasis` tiene la rotación `rpy="1.5708 0 -1.5708"`.

**Valores que no salen del CAD (supuestos):** fricción de las ruedas (1.0), amortiguamiento de las juntas (0.01) y radio de las esferas de la rueda loca (0.0135 m, aproximado).

### Arquitectura de comunicación

    Control Xbox → joy_node → /joy → joy_robot_teleop → /cmd_vel → ros_gz_bridge → cmd_vel (Gazebo) → DiffDrive → ruedas

| Componente | Qué hace | Mensaje |
|---|---|---|
| `joy_node` | Lee el control y publica `/joy` | `sensor_msgs/msg/Joy` |
| `joy_robot_teleop` | Se suscribe a `/joy` y publica velocidades en `/cmd_vel` | `geometry_msgs/msg/Twist` |
| `ros_gz_bridge` (`parameter_bridge`) | Traduce `/cmd_vel` de ROS 2 al mensaje de Gazebo, en un solo sentido (ROS 2 → Gazebo) | `gz.msgs.Twist` |
| Plugin `DiffDrive` | Calcula la velocidad de cada rueda a partir de la velocidad lineal y angular | — |
| `robot_state_publisher` | Publica el modelo en `robot_description` | — |
| `ros_gz_sim create` | Inserta el robot `colmibot` en el mundo a 0.5 m de altura, leyendo `robot_description` | — |

**Controles del joystick:**

| Entrada | Efecto |
|---|---|
| Palanca izquierda arriba/abajo | Avanzar o retroceder (`linear.x`, máximo 0.3 m/s) |
| Palanca izquierda izquierda/derecha | Girar (`angular.z`, máximo 1.5 rad/s) |
| Botón 10 (RB / R1) | Turbo: multiplica las velocidades por 1.5 |

**Parámetros de `joy_robot_teleop`** (se cambian en `src/joystick_teleop/launch/joy_robot_teleop.launch.py`, sin modificar el código):

| Parámetro | Valor | Significado |
|---|---|---|
| `cmd_vel_topic` | `/cmd_vel` | Tópico donde se publican las velocidades |
| `scale_linear` | 0.3 | Velocidad lineal máxima (m/s) |
| `scale_angular` | 1.5 | Velocidad angular máxima (rad/s) |
| `axis_linear` / `axis_angular` | 1 / 0 | Ejes de la palanca izquierda |
| `button_turbo` / `turbo_factor` | 10 / 1.5 | Botón y factor del turbo |
| `deadzone` | 0.1 | Zona muerta: valores menores se toman como 0 |
| `button_enable` | -1 | -1 = siempre activo; otro número = solo se mueve con ese botón presionado |

### Cómo ejecutarlo

1. Conectar el control a la máquina virtual (en VMware: **VM → Removable Devices → (control) → Connect**) y comprobar que existe con `ls /dev/input/js*`.
2. Compilar y lanzar:

        cd ~/colmibot_ws
        colcon build
        source install/setup.bash
        QT_QPA_PLATFORM=xcb LIBGL_ALWAYS_SOFTWARE=1 ros2 launch robot_description gazebo.launch.py

`gazebo.launch.py` inicia: Gazebo con un mundo vacío (`empty.sdf`, en ejecución y con el motor gráfico `ogre`), `robot_state_publisher`, la inserción del robot, el puente de `/cmd_vel` y el launch del joystick. También agrega la carpeta de los paquetes a `GZ_SIM_RESOURCE_PATH` para que Gazebo encuentre las mallas.

Las variables `QT_QPA_PLATFORM=xcb` y `LIBGL_ALWAYS_SOFTWARE=1` son necesarias en la máquina virtual; en una computadora con gráficos normales pueden no hacer falta.

Para cerrar: `Ctrl+C` en la terminal del launch y comprobar que no quedaron procesos con `pgrep -af "gz sim"` (si quedan, `pkill -f "gz sim"`).

**Comprobaciones útiles** (en otra terminal, después de `source install/setup.bash`):

    ros2 node list                    # nodos activos
    ros2 topic echo /joy              # lo que lee el control
    ros2 topic echo /cmd_vel          # velocidades que manda el joystick
    gz topic -e -t /cmd_vel           # lo que llega a Gazebo
    ros2 topic pub --rate 10 /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.1}, angular: {z: 0.0}}"   # mover sin joystick

Para probar solo el joystick, sin Gazebo:

    ros2 launch joystick_teleop joy_robot_teleop.launch.py

### Modificaciones posibles

Después de cualquier cambio hay que volver a compilar (`colcon build`), porque los launch y el URDF se ejecutan desde la carpeta `install`.

| Cambio | Dónde | Efecto |
|---|---|---|
| Velocidad máxima de avance | `scale_linear` en `joy_robot_teleop.launch.py` | El robot avanza más lento o más rápido con la palanca al fondo |
| Velocidad máxima de giro | `scale_angular` en `joy_robot_teleop.launch.py` | El robot gira más lento o más rápido |
| Altura de aparición | `-z` en `gazebo.launch.py` | El robot aparece más alto o más bajo antes de caer al piso |
| Fricción de las ruedas | `mu1` y `mu2` en `colmibot.urdf` | Con menos fricción las ruedas patinan |
| Separación o radio de las ruedas | `wheel_separation` / `wheel_radius` del plugin `DiffDrive` (y las `<collision>` de las ruedas) | Cambia cuánto gira y avanza el robot para el mismo comando |

### Problemas encontrados y soluciones

| Problema | Causa | Solución |
|---|---|---|
| Gazebo se cerraba con `Segmentation fault` | El motor `ogre2` falla con el driver gráfico de la máquina virtual (Mesa/EGL) | Usar `--render-engine ogre` (ya está en el launch) y `QT_QPA_PLATFORM=xcb` |
| `package 'joystick_teleop' not found` | `build/` e `install/` se habían subido al repositorio con rutas de otra computadora | Borrar `build/joystick_teleop` e `install/joystick_teleop` y recompilar; `build/`, `install/` y `log/` ahora están en `.gitignore` |
| `link[base_link] has no <inertial>` / `A model must...` | Gazebo descarta un link raíz sin masa y todo lo que cuelga de él | Agregar inercias reales al chasis y a los demás links |
| La rueda loca frenaba al robot | Las `<collision>` con atributo `name` impedían que se aplicara la fricción 0 | Quitar el atributo `name`; se comprobó con `gz sdf -p` que el SDF resultante trae `mu = 0` |
| `Entity creation successful`, pero el robot no se veía | Procesos `gz server` de ejecuciones anteriores seguían vivos y atendían la creación | Cerrar con `Ctrl+C`, revisar con `pgrep -af "gz sim"` y limpiar con `pkill -f "gz sim"` |
| Gazebo no encontraba las mallas `package://...` | Gazebo no conoce las rutas de los paquetes de ROS 2 | El launch agrega esa ruta a `GZ_SIM_RESOURCE_PATH` |
| Error 404 de `protobuf` al instalar Gazebo | Lista de paquetes desactualizada | `sudo apt update` y volver a instalar |
| `joy_node` arrancaba pero no salían datos en `/joy` ni en `/cmd_vel` | VMware dejó el control conectado a Windows y no a la máquina virtual | **VM → Removable Devices → Microsoft Controller → Connect**; después `joy_node` muestra `Opened joystick` |

### Archivos nuevos o modificados

- `src/robot_description/urdf/colmibot.urdf`: inercias, colisiones, fricción y plugins de Gazebo.
- `src/robot_description/launch/gazebo.launch.py`: abre Gazebo, publica el modelo, inserta el robot, crea el puente de `/cmd_vel` e incluye el launch del joystick.
- `src/joystick_teleop/joystick_teleop/joy_robot_teleop.py`, `src/joystick_teleop/launch/joy_robot_teleop.launch.py` y `src/joystick_teleop/setup.py`: nodo y launch para controlar el robot.
- `docs/datos_fisicos.csv`: masas, centros de masa e inercias.

---

## Actividad 9 - Representación virtual del robot en RViz

Paquete `robot_description`: describe el robot con un archivo URDF y permite visualizarlo en RViz.

### Video de demostración

https://itam2-my.sharepoint.com/:v:/g/personal/giuseppe_valencia_itam_mx/IQA6RDZHgcXLRbB0pzQmZXHjAe6-heASYnYVZENMbeIJN4Q?nav=eyJyZWZlcnJhbEluZm8iOnsicmVmZXJyYWxBcHAiOiJPbmVEcml2ZUZvckJ1c2luZXNzIiwicmVmZXJyYWxBcHBQbGF0Zm9ybSI6IldlYiIsInJlZmVycmFsTW9kZSI6InZpZXciLCJyZWZlcnJhbFZpZXciOiJNeUZpbGVzTGlua0NvcHkifX0&e=er9nI1

### Procedimiento

1. **Exportar el CAD.** Los archivos del robot están hechos en SolidWorks; los abrimos y convertimos con **eDrawings** (ver "Archivos de CAD y conversión a STL"). A partir del ensamble `CLM-EnsambleColmibot.SLDASM` exportamos un STL por cada elemento que queremos ver: chasis, rueda izquierda, rueda derecha, rueda loca, cámara, IMU y sensores ToF. Cada STL conserva las coordenadas del ensamble, así que cada pieza ya está en su posición correcta respecto al origen.
2. **Crear el paquete** con `ros2 pkg create --build-type ament_python robot_description`, igual que los paquetes de actividades anteriores. Los STL se colocan en `meshes/`.
3. **Escribir el URDF a mano** (`urdf/colmibot.urdf`): cada elemento es un `<link>` con su malla STL y un `<joint>` que lo une al chasis.
4. **Crear un launch** (`display.launch.py`) que abre `joint_state_publisher_gui` y RViz con la configuración guardada.
5. **Publicar el modelo** con `robot_state_publisher` mediante `ros2 run`, pasándole el URDF como parámetro.
6. **Configurar RViz** (Fixed Frame, RobotModel y TF) y guardar la configuración en `rviz/display.rviz`.
7. **Verificar** con `check_urdf` (valida el árbol del URDF) y visualmente en RViz: orientación, frente del robot y giro de las ruedas.

### Herramientas y recursos

| Herramienta | Uso |
|---|---|
| SolidWorks | Programa en el que están hechos los archivos CAD (`.SLDPRT` y `.SLDASM`) |
| eDrawings | Visor de SolidWorks; lo usamos para abrir el ensamble, ocultar piezas y exportar los STL |
| ROS 2 Jazzy | Entorno de trabajo |
| URDF | Formato de descripción del robot |
| `robot_state_publisher` | Publica las transformadas del robot |
| `joint_state_publisher_gui` | Sliders para mover las juntas de las ruedas |
| RViz2 | Visualización del modelo |
| `check_urdf` | Validación del URDF |
| `colcon` | Compilación del workspace |

### Archivos de CAD y conversión a STL

**Archivos originales (SolidWorks).** 5 ensambles (`.SLDASM`, el principal es `CLM-EnsambleColmibot`), 22 piezas (`.SLDPRT`) como `CLM-Base`, `CLM-Body`, `CLM-Plato` y `CLM-Llanta60mmD`, y el `BOM.xlsx`. Algunas piezas (por ejemplo `CLM-RuedaLoca` y `Motorreductor 37D con encoder`) no están como archivo suelto, pero sí dentro del ensamble principal.

**Por qué fue necesario usar STL:**

- ROS 2 y RViz no pueden leer los formatos de SolidWorks (`.SLDPRT` y `.SLDASM`); un URDF solo carga mallas en formatos abiertos como STL.
- Un solo STL del ensamble completo sería una única malla fija; las ruedas necesitan ser links aparte para poder girar con una junta `continuous`.

**Cómo lo hicimos con eDrawings:**

1. Abrimos `CLM-EnsambleColmibot.SLDASM` (en `File > Open` hubo que cambiar el filtro de tipo de archivo a *SOLIDWORKS Files* o *All Files*; con el filtro por defecto no mostraba nada).
2. Abrimos el panel **Components** (abajo a la derecha) para ver el árbol de piezas del ensamble.
3. Con clic derecho sobre una pieza usamos **Hide**, **Hide Others** y **Show All** para dejar visible solo el grupo de piezas que queríamos exportar.
4. Con solo ese grupo visible, fuimos a `File > Save As` y elegimos el tipo **STL**.
5. Repetimos el proceso por cada grupo. Exportar desde el ensamble, y no desde cada `.SLDPRT` por separado, hace que cada STL conserve su posición respecto al origen del ensamble.

### Decisiones de diseño y simplificaciones

- **URDF plano, sin xacro.** Con 7 links no hacía falta.
- **Un STL por elemento, no por cada pieza del ensamble.** El ensamble tiene muchos componentes pequeños; agrupamos en 7 links los que se ven desde fuera.
- **Chasis simplificado.** Se quitaron las piezas internas, que no se ven y no afectan la visualización.
- **Solo geometría visual.** En esta actividad el URDF solo incluía `<visual>`, porque el objetivo era visualizarlo en RViz. Las inercias y colisiones se agregaron en la actividad 10.
- **Rueda loca, cámara, IMU y ToF como juntas `fixed`.** No necesitan moverse.
- **Ruedas motrices como juntas `continuous`.** Giran sin límite, como las ruedas reales.
- **Marco de referencia.** `base_link` sigue la convención de ROS (X al frente, Z arriba). El eje vertical de SolidWorks es Y, así que la junta `base_to_chasis` aplica `rpy="1.5708 0 -1.5708"` para convertirlo. Los links que cuelgan de `chasis_link` usan las coordenadas del CAD.
- **Ruedas.** La junta de cada rueda está en el centro de la rueda (`x = ±0.087`, `y = 0.0165`, `z = 0`, en coordenadas del CAD) para que gire sobre su propio eje. Como el STL ya viene colocado en el ensamble, el `<visual>` de la rueda lleva el desplazamiento contrario.
- **Colores.** Solo para distinguir las piezas en RViz.

### Cómo ejecutarlo

Requisitos:

    sudo apt install ros-jazzy-joint-state-publisher-gui

Compilar:

    cd ~/colmibot_ws
    colcon build --packages-select robot_description
    source install/setup.bash

Terminal 1, publica el modelo:

    cd ~/colmibot_ws
    source install/setup.bash
    ros2 run robot_state_publisher robot_state_publisher --ros-args -p robot_description:="$(cat src/robot_description/urdf/colmibot.urdf)"

Terminal 2, abre los sliders y RViz con la configuración guardada:

    cd ~/colmibot_ws
    source install/setup.bash
    LIBGL_ALWAYS_SOFTWARE=1 ros2 launch robot_description display.launch.py

`LIBGL_ALWAYS_SOFTWARE=1` solo es necesario en una máquina virtual donde RViz no dibuja; en una computadora normal basta `ros2 launch robot_description display.launch.py`.

En RViz, el Fixed Frame es `base_link`. Al mover los sliders de `rueda_izquierda_joint` y `rueda_derecha_joint` se comprueba que las ruedas giran sobre su centro.

Para validar el URDF:

    check_urdf src/robot_description/urdf/colmibot.urdf

### Problemas encontrados y soluciones

| Problema | Solución |
|---|---|
| No teníamos SolidWorks al inicio, y los archivos `.SLDPRT` no se pueden leer fuera de SolidWorks | Usamos eDrawings, que abre los archivos de SolidWorks y permite exportar a STL con `File > Save As` |
| `ros2 pkg create` falló porque `src/robot_description/` ya existía con los archivos de SolidWorks | Movimos el CAD a una carpeta fuera de `src/` y creamos el paquete limpio |
| Los primeros STL no traían las coordenadas del ensamble, así que no servían para armar el modelo | Los volvimos a exportar desde el ensamble, con sus coordenadas |
| El eje vertical de SolidWorks es Y y el de ROS es Z | Rotación `rpy="1.5708 0 -1.5708"` en la junta `base_to_chasis` |
| RViz mostraba la ventana 3D completamente negra, aunque el URDF cargaba bien | Era un problema de OpenGL en la máquina virtual; se resolvió lanzando con `LIBGL_ALWAYS_SOFTWARE=1` |
| Con `Fixed Frame = map`, RViz marcaba error porque ese marco no existe | Cambiar el Fixed Frame a `base_link` |
| Los ejes de TF eran tan grandes que tapaban el modelo | Bajar el `Marker Scale` del display TF |
| Las ruedas deben girar sobre su centro, pero los STL vienen con las coordenadas del ensamble | Ver "Ruedas" en Decisiones de diseño |
