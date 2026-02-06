#!/usr/bin/env bash
set -e

source ~/neo_multi_ws/env_multi.sh

export Number_of_Robots=2
export MAP_NAME=neo_workshop
export MY_ROBOT=mp_400

ros2 launch neo_simulation2 multi_robot_navigation.launch.py
