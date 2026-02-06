set -e

echo "=== TIME ==="; date
echo "=== ENV ==="
env | egrep 'ROS_DOMAIN_ID|ROS_NAMESPACE|RMW_IMPLEMENTATION|ROS2CLI_DISABLE_DAEMON|CYCLONEDDS|FASTRTPS' || true

echo "=== TOPICS (tf/odom/scan/map) ==="
ros2 topic list --no-daemon --spin-time 3 | egrep '^/tf$|^/tf_static$|^/map$|^/robot[01]/(tf|tf_static|odom|scan|cmd_vel)$' | sort || true

echo "=== NODES (robot1 + relays) ==="
ros2 node list | egrep 'robot1|relay_robot1' | sort || true

echo "=== PARAMS neo_localization2 (robot0/robot1) ==="
for r in robot0 robot1; do
  echo "--- $r ---"
  ros2 param get /$r/neo_localization2_node base_frame 2>/dev/null || true
  ros2 param get /$r/neo_localization2_node odom_frame 2>/dev/null || true
  ros2 param get /$r/neo_localization2_node global_frame 2>/dev/null || true
  ros2 param get /$r/neo_localization2_node tf_prefix 2>/dev/null || true
done

echo "=== TF CHECK robot1 odom->base (on /tf) ==="
timeout 3 ros2 run tf2_ros tf2_echo robot1/odom robot1/base_footprint --ros-args -r /tf:=/tf || true

echo "=== TF CHECK robot1 odom->base (on /robot1/tf) ==="
timeout 3 ros2 run tf2_ros tf2_echo robot1/odom robot1/base_footprint --ros-args -r /tf:=/robot1/tf || true

echo "=== Find launch_params for robot1 neo_localization ==="
P=$(ps -ef | grep neo_localization_node | grep robot1 | grep -v grep | sed -n 's/.*--params-file \([^ ]*\).*/\1/p' | head -n 1)
echo "PARAMS_FILE=$P"
if [ -n "$P" ] && [ -f "$P" ]; then
  echo "=== GREP in $P ==="
  grep -nE 'neo_localization2_node|base_frame|odom_frame|tf_prefix|global_frame|robot1' "$P" | head -n 160 || true
fi
