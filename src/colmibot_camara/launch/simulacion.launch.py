"""Simulacion: la imagen la publica la camara de Gazebo en /image_raw.

Levanta lector, fotos y video web; no lanza camara_opencv.
"""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        # Que dispara la foto: por defecto el codigo que ve la camara;
        # las rondas usan /llegada (foto al llegar a la maquina)
        DeclareLaunchArgument('topico_foto',
                              default_value='/codigo_detectado'),
        Node(package='colmibot_camara', executable='lector_codigos',
             name='lector_codigos', output='screen'),
        Node(package='colmibot_camara', executable='fotos_ronda',
             name='fotos_ronda', output='screen',
             parameters=[{
                 'topico_codigo': LaunchConfiguration('topico_foto')}]),
        Node(package='colmibot_camara', executable='clips_ronda',
             name='clips_ronda', output='screen'),
        Node(package='web_video_server', executable='web_video_server',
             name='web_video_server', output='screen',
             parameters=[{'port': 8080}]),
    ])
