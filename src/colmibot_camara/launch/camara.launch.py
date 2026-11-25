"""Camara real: v4l2_camera -> lector, fotos y video en el navegador (puerto 8080)."""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    dispositivo = LaunchConfiguration('dispositivo')
    return LaunchDescription([
        DeclareLaunchArgument('dispositivo', default_value='/dev/video0',
                              description='Camara a usar'),
        Node(package='v4l2_camera', executable='v4l2_camera_node',
             name='camara', output='screen',
             parameters=[{'video_device': dispositivo,
                          'image_size': [640, 480],
                          'output_encoding': 'rgb8'}]),
        Node(package='colmibot_camara', executable='lector_codigos',
             name='lector_codigos', output='screen'),
        Node(package='colmibot_camara', executable='fotos_ronda',
             name='fotos_ronda', output='screen'),
        Node(package='web_video_server', executable='web_video_server',
             name='web_video_server', output='screen',
             parameters=[{'port': 8080}]),
    ])
