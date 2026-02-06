#!/usr/bin/env python3
import os
import ast

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, OpaqueFunction, SetEnvironmentVariable
from launch.substitutions import LaunchConfiguration, Command
from launch_ros.actions import Node


def _str2bool(v: str) -> bool:
    return str(v).strip().lower() in ("1", "true", "yes", "y", "on")


def _parse_list(s: str):
    # Parse a list like:
    #   - "[0, 1, 2]"
    #   - "0,1,2"
    #   - ""  -> None
    # Returns: list[float] or None
    s = (s or "").strip()
    if not s:
        return None
    try:
        if not (s.startswith("[") or s.startswith("(")):
            s = "[" + s + "]"
        vals = ast.literal_eval(s)
        return [float(x) for x in vals]
    except Exception:
        raise ValueError(f"Invalid list format: {s!r}. Example: '[0,1,2]' or '0,1,2'")


def _parse_poses(s: str):
    # Parse poses string:
    #   "x,y,yaw; x,y,yaw; ..."
    #   "x,y; x,y"  (yaw defaults 0)
    # Returns: list[tuple(x,y,yaw)] or None
    s = (s or "").strip()
    if not s:
        return None
    poses = []
    for chunk in s.split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        parts = [p.strip() for p in chunk.split(",") if p.strip() != ""]
        if len(parts) < 2:
            raise ValueError(f"Invalid pose chunk: {chunk!r}. Need at least 'x,y' (yaw optional).")
        x = float(parts[0])
        y = float(parts[1])
        yaw = float(parts[2]) if len(parts) >= 3 else 0.0
        poses.append((x, y, yaw))
    return poses if poses else None


def _default_pose(i: int, origin_x: float, origin_y: float, dx: float, dy: float):
    # Default pattern (diagonal line) if user doesn't pass positions
    return (origin_x + i * dx, origin_y + i * dy, 0.0)


def _launch_setup(context, *args, **kwargs):
    headless = _str2bool(LaunchConfiguration("headless").perform(context))
    spawn_delay = float(LaunchConfiguration("spawn_delay").perform(context))
    num_robots = int(LaunchConfiguration("number_of_robots").perform(context))
    map_name = LaunchConfiguration("map").perform(context)
    world_name = LaunchConfiguration("world").perform(context)

    # Spawn config (terminal-selectable)
    spawn_poses = _parse_poses(LaunchConfiguration("spawn_poses").perform(context))
    spawn_x = _parse_list(LaunchConfiguration("spawn_x").perform(context))
    spawn_y = _parse_list(LaunchConfiguration("spawn_y").perform(context))
    spawn_yaw = _parse_list(LaunchConfiguration("spawn_yaw").perform(context))
    spawn_z = float(LaunchConfiguration("spawn_z").perform(context))
    origin_x = float(LaunchConfiguration("spawn_origin_x").perform(context))
    origin_y = float(LaunchConfiguration("spawn_origin_y").perform(context))
    dx = float(LaunchConfiguration("spawn_spacing_x").perform(context))
    dy = float(LaunchConfiguration("spawn_spacing_y").perform(context))

    # Xacro file path: can be overridden by env var
    xacro_file = os.environ.get("NEO_XACRO_FILE", "").strip()
    if not xacro_file:
        pkg_share = get_package_share_directory("neo_simulation2")
        xacro_file = os.path.join(pkg_share, "robots", "mp_400", "mp_400.urdf.xacro")

    pkg_share = get_package_share_directory("neo_simulation2")

    # Determine world file
    # Priority:
    # 1. 'world' argument (if provided)
    # 2. 'map' argument (backward compatibility)
    
    if world_name:
         # If world_name is absolute, use it
        if os.path.isabs(world_name) and os.path.exists(world_name):
             world_file = world_name
        # If it doesn't have .world extension, add it
        elif os.path.isabs(world_name) and os.path.exists(world_name + ".world"):
             world_file = world_name + ".world"
        else:
             # Assume it's in the maps/worlds folder of specific package or this package
             # For now, implementing as per request: simple path or package search
             # If just a name, look in worlds folder
             world_basename = world_name if world_name.endswith(".world") else f"{world_name}.world"
             world_file = os.path.join(pkg_share, "worlds", world_basename)
    else:
        # map_name can be:
        # 1) world name like: neo_workshop  -> from package worlds
        # 2) absolute path
        if os.path.isabs(map_name) and os.path.exists(map_name):
            world_file = map_name
        elif os.path.isabs(map_name) and os.path.exists(map_name + ".world"):
            world_file = map_name + ".world"
        else:
            world_basename = map_name if map_name.endswith(".world") else f"{map_name}.world"
            world_file = os.path.join(pkg_share, "worlds", world_basename)

    if not os.path.exists(world_file):
        raise FileNotFoundError(f"World file not found: {world_file}")

    actions = []

    # Gazebo (server always; client only if not headless)
    actions.append(
        ExecuteProcess(
            cmd=[
                "gzserver",
                world_file,
                "--verbose",
                "-s", "libgazebo_ros_init.so",
                "-s", "libgazebo_ros_factory.so",
            ],
            output="screen",
        )
    )

    if not headless:
        actions.append(ExecuteProcess(cmd=["gzclient"], output="screen"))

    # Helper: pose priority = spawn_poses > lists > default
    def pose_for(i: int):
        if spawn_poses is not None:
            if i >= len(spawn_poses):
                raise ValueError(
                    f"spawn_poses has {len(spawn_poses)} entries but number_of_robots={num_robots}. "
                    f"Add more poses or reduce number_of_robots."
                )
            return spawn_poses[i]

        if spawn_x is not None or spawn_y is not None or spawn_yaw is not None:
            if spawn_x is None or spawn_y is None:
                raise ValueError("If you use spawn_x/spawn_y/spawn_yaw lists, you must provide BOTH spawn_x and spawn_y.")
            x = spawn_x[i] if i < len(spawn_x) else spawn_x[-1]
            y = spawn_y[i] if i < len(spawn_y) else spawn_y[-1]
            yaw = 0.0
            if spawn_yaw is not None:
                yaw = spawn_yaw[i] if i < len(spawn_yaw) else spawn_yaw[-1]
            return (x, y, yaw)

        return _default_pose(i, origin_x, origin_y, dx, dy)

    # Spawn robots
    for i in range(num_robots):
        ns = f"robot{i}"
        prefix = f"{ns}/"  # TF frames: robot0/base_link, ...

        delay = i * spawn_delay

        robot_description = Command(
            [
                "xacro ",
                xacro_file,
                " robot_names:=",
                prefix,
                " name_robot:=",
                ns,
            ]
        )

        rsp = Node(
            package="robot_state_publisher",
            executable="robot_state_publisher",
            namespace=ns,
            name=f"robot_state_publisher_{ns}",
            output="screen",
            parameters=[
                {
                    "use_sim_time": True,
                    "frame_prefix": prefix,
                    "robot_description": robot_description,
                }
            ],
        )

        x, y, yaw = pose_for(i)

        spawn = Node(
            package="gazebo_ros",
            executable="spawn_entity.py",
            name=f"spawn_{ns}",
            output="screen",
            arguments=[
                "-entity", ns,
                "-topic", f"/{ns}/robot_description",
                "-x", f"{x}",
                "-y", f"{y}",
                "-z", f"{spawn_z}",
                "-Y", f"{yaw}",
            ],
        )

        relay_tf = Node(
            package="topic_tools",
            executable="relay",
            name=f"relay_{ns}_tf",
            output="screen",
            arguments=[f"/{ns}/tf", "/tf"],
        )
        relay_tf_static = Node(
            package="topic_tools",
            executable="relay",
            name=f"relay_{ns}_tf_static",
            output="screen",
            arguments=[f"/{ns}/tf_static", "/tf_static"],
        )
                # -------------------------
        monitor_node = Node(
            package="warebot_robot_bridge",
            executable="robot_monitor_mqtt",
            name=f"{ns}_monitor",
            output="screen",
            parameters=[
                {"robot_name": ns},
                {"mqtt_host": LaunchConfiguration("mqtt_host")},
                {"mqtt_port": LaunchConfiguration("mqtt_port")},
                {"mqtt_username": LaunchConfiguration("mqtt_username")},
                {"mqtt_password": LaunchConfiguration("mqtt_password")},
                {"pose_topic": f"/{ns}/amcl_pose"},  # robot-specific AMCL topic
                {"pose_type": "amcl"},
                {"publish_rate_hz": LaunchConfiguration("publish_rate_hz")},
            ],
        )
        if delay <= 0.0:
            actions += [rsp, spawn, relay_tf, relay_tf_static,monitor_node]
        else:
            from launch.actions import TimerAction
            actions.append(TimerAction(period=delay, actions=[rsp, spawn, relay_tf, relay_tf_static,monitor_node]))

    return actions


def generate_launch_description():
    env_num = os.environ.get("Number_of_Robots", "2")
    env_map = os.environ.get("MAP_NAME", "neo_workshop")

    return LaunchDescription(
        [
            DeclareLaunchArgument("headless", default_value="true"),
            DeclareLaunchArgument("spawn_delay", default_value="10.0"),
            DeclareLaunchArgument("number_of_robots", default_value=str(env_num)),
            DeclareLaunchArgument("map", default_value=str(env_map), description="Name of the world/map or path (legacy)"),
            DeclareLaunchArgument("world", default_value="", description="Absolute path to world file or name of world file in worlds package"),

            # NEW: terminal-selectable spawn positions
            DeclareLaunchArgument("spawn_poses", default_value=""),   # "x,y,yaw; x,y,yaw; ..."
            DeclareLaunchArgument("spawn_x", default_value=""),       # list: "[0,1,2]" or "0,1,2"
            DeclareLaunchArgument("spawn_y", default_value=""),       # list
            DeclareLaunchArgument("spawn_yaw", default_value=""),     # list (optional)
            DeclareLaunchArgument("spawn_z", default_value="0.01"),   # constant z for all robots

            # Default pattern if you don't pass positions:
            DeclareLaunchArgument("spawn_origin_x", default_value="0.0"),
            DeclareLaunchArgument("spawn_origin_y", default_value="0.0"),
            DeclareLaunchArgument("spawn_spacing_x", default_value="1.3"),
            DeclareLaunchArgument("spawn_spacing_y", default_value="1.0"),

            # keep your behavior: don't download models online
            SetEnvironmentVariable("GAZEBO_MODEL_DATABASE_URI", ""),

            OpaqueFunction(function=_launch_setup),
        ]
    )
