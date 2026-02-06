#!/usr/bin/env python3
import os
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, TimerAction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory

def generate_launch_description():
    number_of_robots = LaunchConfiguration('number_of_robots')
    spawn_delay = LaunchConfiguration('spawn_delay')
    my_robot = LaunchConfiguration('my_robot')

    declare_number = DeclareLaunchArgument('number_of_robots', default_value='4')
    declare_delay  = DeclareLaunchArgument('spawn_delay', default_value='1.0')
    declare_robot  = DeclareLaunchArgument('my_robot', default_value='mp_400')

    # IMPORTANT:
    # We reuse the same URDF/xacro path that neo_simulation2 already uses internally via robot_state_publisher in your original launch.
    # In most neo_simulation2 setups, robot_description is built from a xacro inside the package.
    #
    # If your original multi_robot_simulation.launch.py already worked, the robot_description here will also work
    # because it's the same package resources. We point to a common xacro location pattern.
    pkg_share = get_package_share_directory('neo_simulation2')

    # Try common xacro path patterns for MP-400 in neo_simulation2
    candidates = [
        os.path.join(pkg_share, 'urdf', 'mp_400.urdf.xacro'),
        os.path.join(pkg_share, 'urdf', 'mp_400', 'mp_400.urdf.xacro'),
        os.path.join(pkg_share, 'robots', 'mp_400.urdf.xacro'),
    ]
    xacro_path = None
    for c in candidates:
        if os.path.exists(c):
            xacro_path = c
            break

    if xacro_path is None:
        # fallback: user likely has different location; still allow launch to run but it will fail clearly
        xacro_path = candidates[0]

    nodes = [declare_number, declare_delay, declare_robot]

    # Spawn positions (simple grid)
    poses = [
        (0.0, 0.0, 0.01),
        (1.0, 0.0, 0.01),
        (0.0, 1.0, 0.01),
        (1.0, 1.0, 0.01),
    ]

    for i in range(4):
        robot = f'robot{i}'
        x, y, z = poses[i]

        rsp = Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            namespace=robot,
            name=f'robot_state_publisher_{robot}',
            parameters=[
                {'use_sim_time': True},
                {'frame_prefix': f'{robot}/'},
                # xacro executed by shell to keep it simple and robust
                {'robot_description': os.popen(f"xacro '{xacro_path}' prefix:={robot}/").read()},
            ],
            output='screen'
        )

        spawner = Node(
            package='gazebo_ros',
            executable='spawn_entity.py',
            name=f'spawn_{robot}',
            arguments=[
                '-entity', robot,
                '-topic', f'/{robot}/robot_description',
                '-x', str(x), '-y', str(y), '-z', str(z)
            ],
            output='screen'
        )

        # Delay spawn a bit so /spawn_entity is ready
        nodes.append(rsp)
        nodes.append(TimerAction(period=float(1.0 + i*0.5), actions=[spawner]))

    return LaunchDescription(nodes)
