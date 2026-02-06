import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

def generate_launch_description():
    ld = LaunchDescription()

    # Declare arguments
    # Defaulting to 4 as per user setup
    ld.add_action(DeclareLaunchArgument('number_of_robots', default_value='4'))
    ld.add_action(DeclareLaunchArgument('use_sim_time', default_value='true'))
    
    # Awareness Node (Publishes other_robot_cloud for Nav2 costmaps)
    awareness_node = Node(
        package='neo_fleet_safety',
        executable='multi_robot_awareness',
        name='multi_robot_awareness',
        output='screen',
        parameters=[{
            'number_of_robots': LaunchConfiguration('number_of_robots'),
            'use_sim_time': LaunchConfiguration('use_sim_time'),
            'robot_radius': 0.35, # Tune if needed
        }]
    )

    # Speed Limit Yielding Node (Publishes speed_limit for conflict resolution)
    yield_node = Node(
        package='neo_fleet_safety',
        executable='fleet_speed_limit',
        name='fleet_speed_limit',
        output='screen',
        parameters=[{
            'number_of_robots': LaunchConfiguration('number_of_robots'),
            'use_sim_time': LaunchConfiguration('use_sim_time'),
            'stop_dist': 1.2,
            'slow_dist': 2.5,
        }]
    )

    ld.add_action(awareness_node)
    ld.add_action(yield_node)

    return ld
