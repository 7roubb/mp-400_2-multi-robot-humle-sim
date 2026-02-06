#!/usr/bin/env python3
import os

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, OpaqueFunction
from launch.conditions import IfCondition, UnlessCondition
from launch.substitutions import LaunchConfiguration, Command, PythonExpression
from launch_ros.actions import Node


def _setup(context, *args, **kwargs):
    ns = LaunchConfiguration("namespace").perform(context).strip().strip("/")
    if not ns:
        ns = "robot0"

    use_sim_time = LaunchConfiguration("use_sim_time")
    gui = LaunchConfiguration("gui")
    use_multi = LaunchConfiguration("use_multi_robots")

    world = LaunchConfiguration("world").perform(context)
    x = LaunchConfiguration("x").perform(context)
    y = LaunchConfiguration("y").perform(context)
    z = LaunchConfiguration("z").perform(context)
    yaw = LaunchConfiguration("yaw").perform(context)

    # xacro path: from launch arg OR env var
    xacro_file = LaunchConfiguration("xacro_file").perform(context).strip()
    if not xacro_file:
        xacro_file = os.environ.get("NEO_XACRO_FILE", "").strip()

    if (not xacro_file) or (not os.path.isfile(xacro_file)):
        raise RuntimeError(
            "\n[FATAL] NEO_XACRO_FILE is not set or file does not exist.\n"
            "Fix it like this:\n"
            "  export NEO_XACRO_FILE=/ABS/PATH/TO/mp_400.urdf.xacro\n"
            "Then re-run.\n"
        )

    robot_description = {"robot_description": Command(["xacro", " ", xacro_file])}

    actions = []

    # Start Gazebo ONLY when single-robot mode
    actions.append(
        ExecuteProcess(
            cmd=[
                "gzserver",
                world,
                "--verbose",
                "-s", "libgazebo_ros_init.so",
                "-s", "libgazebo_ros_factory.so",
            ],
            output="screen",
            condition=UnlessCondition(use_multi),
        )
    )

    actions.append(
        ExecuteProcess(
            cmd=["gzclient"],
            output="screen",
            condition=IfCondition(gui),
        )
    )

    # Unique node name per robot (avoids duplicates)
    actions.append(
        Node(
            package="robot_state_publisher",
            executable="robot_state_publisher",
            name=f"robot_state_publisher_{ns}",
            namespace=ns,
            output="screen",
            parameters=[
                {"use_sim_time": use_sim_time, "frame_prefix": f"{ns}/"},
                robot_description,
            ],
        )
    )

    actions.append(
        Node(
            package="gazebo_ros",
            executable="spawn_entity.py",
            name=f"spawn_{ns}",
            output="screen",
            arguments=[
                "-entity", ns,
                "-topic", f"/{ns}/robot_description",
                "-x", x, "-y", y, "-z", z,
                "-Y", yaw,
            ],
        )
    )

    # Relay TF into global /tf and /tf_static
    actions.append(
        Node(
            package="topic_tools",
            executable="relay",
            name=f"relay_tf_{ns}",
            output="screen",
            arguments=[f"/{ns}/tf", "/tf"],
        )
    )
    actions.append(
        Node(
            package="topic_tools",
            executable="relay",
            name=f"relay_tf_static_{ns}",
            output="screen",
            arguments=[f"/{ns}/tf_static", "/tf_static"],
        )
    )

    return actions


def generate_launch_description():
    sim_share = get_package_share_directory("neo_simulation2")
    default_world = os.path.join(sim_share, "worlds", "neo_workshop.world")

    return LaunchDescription([
        DeclareLaunchArgument("namespace", default_value="robot0"),
        DeclareLaunchArgument("use_sim_time", default_value="true"),
        DeclareLaunchArgument("use_multi_robots", default_value="false"),
        DeclareLaunchArgument("gui", default_value="false"),

        DeclareLaunchArgument("world", default_value=default_world),
        DeclareLaunchArgument("xacro_file", default_value=""),

        DeclareLaunchArgument("x", default_value="0.0"),
        DeclareLaunchArgument("y", default_value="0.0"),
        DeclareLaunchArgument("z", default_value="0.01"),
        DeclareLaunchArgument("yaw", default_value="0.0"),

        OpaqueFunction(function=_setup),
    ])

