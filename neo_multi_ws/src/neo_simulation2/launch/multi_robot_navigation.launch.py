# Neobotix GmbH (patched: multi-robot navigation bringup with proper launch args)

import os
from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, TimerAction, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration


def _launch_setup(context, *args, **kwargs):
    ld_actions = []

    neo_robot = LaunchConfiguration('neo_robot').perform(context)
    map_name = LaunchConfiguration('map_name').perform(context)
    map_arg = LaunchConfiguration('map').perform(context)
    n_robots = int(LaunchConfiguration('number_of_robots').perform(context))
    use_sim_time = LaunchConfiguration('use_sim_time').perform(context)
    use_multi_robots = LaunchConfiguration('use_multi_robots').perform(context)

    if n_robots > 5:
        print("Warn: Having more than 5 robots is not a good idea - too much overhead")
        n_robots = 5

    neo_sim_launch_file_dir = os.path.join(get_package_share_directory('neo_simulation2'), 'launch')
    
    # Determine map file
    # Priority: 'map' arg > 'map_name' arg
    target_map = map_arg if map_arg else map_name

    if os.path.isabs(target_map) and os.path.exists(target_map):
        map_yaml = target_map
    else:
        # Fallback to maps dir
        fname = target_map if target_map.endswith('.yaml') else f"{target_map}.yaml"
        map_yaml = os.path.join(
            get_package_share_directory('neo_simulation2'),
            'maps',
            fname
        )

    if not os.path.exists(map_yaml):
         print(f"Warning: Map file not found at {map_yaml}. Nav2 might fail.")

    # Map server once
    ld_actions.append(
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource([neo_sim_launch_file_dir, '/neo_map_server.launch.py']),
            launch_arguments={
                'map': map_yaml,
                'use_sim_time': use_sim_time,
            }.items(),
        )
    )

    # Nav2 bringup per robot (staggered)
    for i in range(0, n_robots):
        params_file = os.path.join(
            get_package_share_directory('neo_simulation2'),
            'configs',
            neo_robot,
            'navigation_' + str(i) + '.yaml'
        )

        ld_actions.append(
            TimerAction(
                period=3.0 * i,
                actions=[
                    IncludeLaunchDescription(
                        PythonLaunchDescriptionSource([neo_sim_launch_file_dir, '/navigation.launch.py']),
                        launch_arguments={
                            'use_namespace': 'True',
                            'namespace': "robot" + str(i),
                            'map': map_yaml,
                            'use_sim_time': use_sim_time,
                            'use_multi_robots': use_multi_robots,
                            'params_file': params_file,
                        }.items(),
                    )
                ]
            )
        )

    return ld_actions


def generate_launch_description():
    ld = LaunchDescription()

    # defaults from env (backward compatible)
    default_robot = os.environ.get('MY_ROBOT', 'mp_400')
    default_map = os.environ.get('MAP_NAME', 'neo_workshop')
    default_n = os.environ.get('Number_of_Robots', '1')

    ld.add_action(DeclareLaunchArgument('neo_robot', default_value=default_robot))
    ld.add_action(DeclareLaunchArgument('map_name', default_value=default_map))
    ld.add_action(DeclareLaunchArgument('map', default_value='', description='Absolute path to map yaml or name in maps dir'))
    ld.add_action(DeclareLaunchArgument('number_of_robots', default_value=str(default_n)))
    ld.add_action(DeclareLaunchArgument('use_sim_time', default_value='true'))
    ld.add_action(DeclareLaunchArgument('use_multi_robots', default_value='True'))

    ld.add_action(OpaqueFunction(function=_launch_setup))
    return ld

