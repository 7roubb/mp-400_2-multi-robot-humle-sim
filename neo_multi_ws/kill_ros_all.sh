#!/usr/bin/env bash
set +e

echo "[kill] killing ros2 daemons / gazebo / nav2 / rviz..."

# ros2 cli daemon (أحيانًا يعلق ويسبب xmlrpc fault)
pkill -f ros2daemon 2>/dev/null
pkill -f ros2cli_daemon 2>/dev/null
pkill -f "ros2 daemon" 2>/dev/null

# gazebo + rviz + nav2 + localization + robot_state_publisher
pkill -f gzserver 2>/dev/null
pkill -f gzclient 2>/dev/null
pkill -f rviz2 2>/dev/null
pkill -f nav2_ 2>/dev/null
pkill -f controller_server 2>/dev/null
pkill -f planner_server 2>/dev/null
pkill -f bt_navigator 2>/dev/null
pkill -f behavior_server 2>/dev/null
pkill -f waypoint_follower 2>/dev/null
pkill -f lifecycle_manager 2>/dev/null
pkill -f neo_localization_node 2>/dev/null
pkill -f robot_state_publisher 2>/dev/null
pkill -f spawn_entity.py 2>/dev/null
pkill -f gazebo_ros 2>/dev/null

# امسح ملفات daemon القديمة
rm -rf ~/.ros/ros2cli* ~/.ros/ros2daemon* 2>/dev/null

echo "[kill] done."
