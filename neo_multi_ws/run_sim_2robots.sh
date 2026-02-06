#!/usr/bin/env bash
set -e

# تنظيف
pkill -f rviz2 || true
pkill -f gzserver || true
pkill -f gzclient || true
pkill -f spawn_entity.py || true
pkill -f robot_state_publisher || true
pkill -f topic_tools/relay || true
pkill -f static_transform_publisher || true
sleep 1

# Build
cd ~/neo_multi_ws
colcon build --symlink-install

# Source
source /opt/ros/humble/setup.bash
source ~/neobotix_workspace/install/setup.bash
source ~/neo_multi_ws/install/setup.bash
source /usr/share/gazebo/setup.bash || true

# Gazebo env (مهم)
export GAZEBO_PLUGIN_PATH="$(ros2 pkg prefix gazebo_ros)/lib:$(ros2 pkg prefix gazebo_plugins)/lib:${GAZEBO_PLUGIN_PATH}"
export GAZEBO_MODEL_DATABASE_URI=""

# Multi-robot env (مهم)
export NEO_XACRO_FILE="$HOME/neo_multi_ws/src/neo_simulation2/robots/mp_400/mp_400.urdf.xacro"
export Number_of_Robots=2
export MAP_NAME=neo_workshop

echo "=== ENV CHECK ==="
echo "NEO_XACRO_FILE=$NEO_XACRO_FILE"
echo "Number_of_Robots=$Number_of_Robots"
echo "MAP_NAME=$MAP_NAME"
test -f "$NEO_XACRO_FILE" && echo "XACRO OK" || (echo "XACRO NOT FOUND!!" && exit 1)

echo "=== PLUGINS CHECK ==="
ls "$(ros2 pkg prefix gazebo_ros)/lib" | egrep "libgazebo_ros_(factory|init)\.so" || true
ls "$(ros2 pkg prefix gazebo_plugins)/lib" | egrep "libgazebo_ros_(diff_drive|ray_sensor|laser)\.so" || true

echo "=== LAUNCH SIM ==="
ros2 launch neo_simulation2 multi_robot_simulation.launch.py headless:=true spawn_delay:=10.0
