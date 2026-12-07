import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (AppendEnvironmentVariable, DeclareLaunchArgument,
                            IncludeLaunchDescription)
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration

from launch_ros.actions import Node


def generate_launch_description():
    ros_gz_sim = get_package_share_directory('ros_gz_sim')
    pkg_share = get_package_share_directory('robot_description')
    urdf_file = os.path.join(pkg_share, 'urdf', 'colmibot.urdf')
    with open(urdf_file, 'r') as f:
        robot_description = f.read()
    return LaunchDescription([
        # Mundo y pose inicial del robot (por defecto, igual que antes)
        DeclareLaunchArgument('world', default_value='empty.sdf'),
        DeclareLaunchArgument('x', default_value='0.0'),
        DeclareLaunchArgument('y', default_value='0.0'),
        DeclareLaunchArgument('z', default_value='0.5'),
        DeclareLaunchArgument('yaw', default_value='0.0'),
        # false si otro launch levanta el joystick
        DeclareLaunchArgument('joystick', default_value='true'),
        # Para que Gazebo encuentre las mallas package://robot_description/...
        AppendEnvironmentVariable(
            'GZ_SIM_RESOURCE_PATH', os.path.dirname(pkg_share)),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(ros_gz_sim, 'launch', 'gz_sim.launch.py')),
            launch_arguments={'gz_args': [LaunchConfiguration('world'),
                                          ' -r --render-engine ogre']}.items()
        ),
        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            parameters=[{'robot_description': robot_description,
                         'use_sim_time': True}],
            output='screen'
        ),
        Node(
            package='ros_gz_sim',
            executable='create',
            arguments=['-topic', 'robot_description',
                       '-name', 'colmibot',
                       '-x', LaunchConfiguration('x'),
                       '-y', LaunchConfiguration('y'),
                       '-z', LaunchConfiguration('z'),
                       '-Y', LaunchConfiguration('yaw')],
            output='screen'
        ),
        # Puente: /cmd_vel de ROS (joystick) -> cmd_vel de Gazebo (ruedas)
        Node(
            package='ros_gz_bridge',
            executable='parameter_bridge',
            arguments=['/cmd_vel@geometry_msgs/msg/Twist]gz.msgs.Twist',
                       '/image_raw@sensor_msgs/msg/Image[gz.msgs.Image',
                       '/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock',
                       '/odom@nav_msgs/msg/Odometry[gz.msgs.Odometry',
                       '/tf@tf2_msgs/msg/TFMessage[gz.msgs.Pose_V',
                       '/joint_states@sensor_msgs/msg/JointState[gz.msgs.Model',
                       '/imu@sensor_msgs/msg/Imu[gz.msgs.IMU',
                       '/tof/izquierdo@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan',
                       '/tof/frontal@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan',
                       '/tof/derecho@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan'],
            remappings=[('/imu', '/imu/data_raw')],
            output='screen'
        ),
        # Joystick -> /cmd_vel
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(get_package_share_directory('joystick_teleop'),
                             'launch', 'joy_robot_teleop.launch.py')),
            condition=IfCondition(LaunchConfiguration('joystick'))
        ),
    ])
