from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    description = Path(get_package_share_directory('virtual_robot_description')) / 'urdf/virtual_robot.urdf'
    config = str(Path(get_package_share_directory('robot_bringup')) / 'config/robot.yaml')
    return LaunchDescription([
        DeclareLaunchArgument('server_host', default_value='127.0.0.1'),
        DeclareLaunchArgument('server_port', default_value='8765'),
        DeclareLaunchArgument('participant_name', default_value='docente01'),
        Node(package='virtual_robot_bridge', executable='bridge', name='virtual_robot_bridge',
             parameters=[config, {'server_host': LaunchConfiguration('server_host'),
                                  'server_port': ParameterValue(LaunchConfiguration('server_port'), value_type=int),
                                  'participant_name': LaunchConfiguration('participant_name'),
                                  'use_sim_time': True}]),
        Node(package='virtual_robot_odometry', executable='odometry', name='virtual_robot_odometry',
             parameters=[config, {'use_sim_time': True}]),
        Node(package='robot_state_publisher', executable='robot_state_publisher',
             name='robot_state_publisher',
             parameters=[{'robot_description': description.read_text(encoding='utf-8'),
                          'use_sim_time': True}]),
    ])
