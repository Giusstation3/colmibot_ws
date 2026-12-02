"""Prueba sin camara: imagen de archivo -> lector, fotos y video en el navegador."""
from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        Node(package='colmibot_camara', executable='imagen_prueba',
             name='imagen_prueba', output='screen'),
        Node(package='colmibot_camara', executable='lector_codigos',
             name='lector_codigos', output='screen'),
        Node(package='colmibot_camara', executable='fotos_ronda',
             name='fotos_ronda', output='screen'),
        Node(package='web_video_server', executable='web_video_server',
             name='web_video_server', output='screen',
             parameters=[{'port': 8080}]),
    ])
