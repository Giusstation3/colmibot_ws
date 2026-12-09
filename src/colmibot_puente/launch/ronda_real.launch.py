"""Ronda completa en el robot real: ESP32, joystick, arbitro y modulos."""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration

from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    pkg_share = get_package_share_directory('robot_description')
    urdf_file = os.path.join(pkg_share, 'urdf', 'colmibot.urdf')
    with open(urdf_file, 'r') as f:
        robot_description = f.read()
    return LaunchDescription([
        # Primera ronda grabar, siguientes detectar
        DeclareLaunchArgument('modo', default_value='grabar'),
        # Botones del control para el arbitro (indices de /joy)
        DeclareLaunchArgument('boton_mando', default_value='4',
                              description='Se mantiene para manejar a mano'),
        DeclareLaunchArgument('boton_paro', default_value='1',
                              description='Activa o libera el paro'),
        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            parameters=[{'robot_description': robot_description}],
            output='screen'
        ),
        # Manda /cmd_vel a la ESP32 y publica sus sensores
        Node(package='colmibot_puente', executable='puente_esp32',
             name='puente_esp32', output='screen'),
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
             name='arbitro', output='screen',
             parameters=[{
                 # En el robot real arranca en paro: B lo libera
                 'paro_inicial': True,
                 # Sin control, solo se mueve con el panel abierto
                 'vigilar_panel': True,
                 'boton_mando': ParameterValue(
                     LaunchConfiguration('boton_mando'), value_type=int),
                 'boton_paro': ParameterValue(
                     LaunchConfiguration('boton_paro'), value_type=int)}]),
        Node(package='colmibot_puente', executable='seguir_ruta',
             name='seguir_ruta', output='screen',
             parameters=[{
                 # Se coloca el robot en el inicio y Y empieza desde ahi
                 'alinear_inicio': True,
                 # Como el control manual: con menos, los motores no arrancan
                 # (sin confirmar: ajustar con el robot)
                 'vel_lineal': 0.30,
                 'vel_angular': 1.2}]),
        # Graba la ruta con el boton X del control
        Node(package='colmibot_puente', executable='grabar_ruta',
             name='grabar_ruta', output='screen'),
        # Camara, lector, fotos y video web
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(get_package_share_directory('colmibot_camara'),
                             'launch', 'camara.launch.py')),
            # La foto se toma al llegar a la maquina
            launch_arguments={'topico_foto': '/llegada'}.items()
        ),
        Node(package='colmibot_datos', executable='consulta_mantenimiento',
             name='consulta_mantenimiento', output='screen'),
        # Microfono; escucha al llegar el codigo de cada maquina
        Node(package='colmibot_datos', executable='detector_sonido',
             name='detector_sonido', output='screen',
             parameters=[{'modo': LaunchConfiguration('modo')}]),
    ])
