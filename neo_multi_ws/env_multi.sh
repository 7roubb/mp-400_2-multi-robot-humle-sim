#!/usr/bin/env bash
# Multi-robot clean env (Humble + overlays)

export ROS_DOMAIN_ID=0

# مهم جدًا لحل مشكلة ros2 node list / topic list (تعطيل daemon)
export ROS2CLI_DISABLE_DAEMON=1

# لمنع FastDDS SHM errors (fastrtps_port... open_and_lock_file)
export FASTDDS_SHM_TRANSPORT=0

# Source ROS + workspaces (رتبهم بهذا الشكل)
source /opt/ros/humble/setup.bash
source ~/neobotix_workspace/install/setup.bash
source ~/neo_multi_ws/install/setup.bash

# اختياري: اطبع تحقق سريع
echo "[env_multi] ROS_DOMAIN_ID=$ROS_DOMAIN_ID  ROS2CLI_DISABLE_DAEMON=$ROS2CLI_DISABLE_DAEMON  FASTDDS_SHM_TRANSPORT=$FASTDDS_SHM_TRANSPORT"
