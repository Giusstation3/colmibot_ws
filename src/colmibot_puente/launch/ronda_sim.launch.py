"""Ronda completa en Gazebo: mundo planta.sdf, joystick, arbitro y modulos."""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution

from launch_ros.actions import Node


def generate_launch_description():
    mundo_share = get_package_share_directory('colmibot_mundo')
    world = os.path.join(mundo_share, 'worlds', 'planta.sdf')
    audio = os.path.join(mundo_share, 'audio')
    return LaunchDescription([
        # Primera ronda grabar (normal.wav), siguientes detectar
        DeclareLaunchArgument('modo', default_value='grabar'),
        # WAV de colmibot_mundo/audio que se usa en vez del microfono
        DeclareLaunchArgument('audio', default_value='normal.wav'),
        # Odometria de seguir_ruta: /odom_giro (giroscopio) o /odom (ruedas)
        DeclareLaunchArgument('odom', default_value='/odom_giro'),
        # Gazebo en la marca de inicio, sin el joystick que publica en /cmd_vel
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(get_package_share_directory('robot_description'),
                             'launch', 'gazebo.launch.py')),
            launch_arguments={'world': world,
                              'x': '-4.0', 'y': '-2.4', 'z': '0.05',
                              'yaw': '0.0', 'joystick': 'false'}.items()
        ),
        # Joystick -> /cmd_vel_manual
        Node(package='joy', executable='joy_node', name='joy_node',
             parameters=[{'deadzone': 0.05, 'autorepeat_rate': 20.0}]),
        Node(package='joystick_teleop', executable='joy_robot_teleop',
             name='joy_robot_teleop', output='screen',
             parameters=[{'cmd_vel_topic': '/cmd_vel_manual',
                          'scale_linear': 0.3,
                          'scale_angular': 1.5}]),
        # /cmd_vel_manual y /cmd_vel_auto -> /cmd_vel
        Node(package='colmibot_puente', executable='arbitro',
             name='arbitro', output='screen'),
        # /odom_giro: rumbo del giroscopio, distancia de las ruedas
        Node(package='colmibot_puente', executable='odometria_giro',
             name='odometria_giro', output='screen'),
        Node(package='colmibot_puente', executable='seguir_ruta',
             name='seguir_ruta', output='screen',
             parameters=[{'topico_odom': LaunchConfiguration('odom')}]),
        # Graba la ruta con el boton X del control, con la misma odometria
        Node(package='colmibot_puente', executable='grabar_ruta',
             name='grabar_ruta', output='screen',
             parameters=[{'topico_odom': LaunchConfiguration('odom')}]),
        # Lector, fotos y video web con la camara de Gazebo
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(get_package_share_directory('colmibot_camara'),
                             'launch', 'simulacion.launch.py')),
            # La foto se toma al llegar a la maquina
            launch_arguments={'topico_foto': '/llegada'}.items()
        ),
        Node(package='colmibot_datos', executable='consulta_mantenimiento',
             name='consulta_mantenimiento', output='screen'),
        Node(package='colmibot_datos', executable='detector_sonido',
             name='detector_sonido', output='screen',
             parameters=[{'modo': LaunchConfiguration('modo'),
                          'fuente': PathJoinSubstitution(
                              [audio, LaunchConfiguration('audio')]),
                          # Al detectar, cada maquina usa su anormal_<MAQUINA>.wav
                          'carpeta_audio': audio}]),
    ])
