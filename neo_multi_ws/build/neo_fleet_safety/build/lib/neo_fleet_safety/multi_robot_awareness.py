#!/usr/bin/env python3
import math
import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import qos_profile_sensor_data

from geometry_msgs.msg import PoseWithCovarianceStamped, PoseStamped
from sensor_msgs.msg import PointCloud2, PointField
from std_msgs.msg import Header

import struct

class MultiRobotAwareness(Node):
    """
    Subscribes to /robotX/amcl_pose for N robots.
    Publishes /robotX/other_robot_cloud (PointCloud2) for each robot X,
    containing the positions of ALL other robots (Y, Z, ...).
    
    This cloud is used by the local/global costmaps to treat other robots as obstacles,
    triggering replanning/avoidance.
    """
    def __init__(self):
        super().__init__('multi_robot_awareness')

        self.declare_parameter('use_sim_time', True)
        self.declare_parameter('frame_id', 'map')
        self.declare_parameter('robot_radius', 0.35)
        self.declare_parameter('points_per_robot', 24)
        
        # Determine number of robots to handle
        self.declare_parameter('number_of_robots', 4)  # Default to 4 as per user request
        
        self.n_robots = self.get_parameter('number_of_robots').value
        self.frame_id = self.get_parameter('frame_id').value
        self.robot_radius = self.get_parameter('robot_radius').value
        self.points_per_robot = self.get_parameter('points_per_robot').value

        self.get_logger().info(f"Awareness Node: Handling {self.n_robots} robots.")

        self.poses = {}  # {0: pose0, 1: pose1, ...}
        self.pose_subs = []
        self.cloud_pubs = []
        self.pose_pubs = []

        for i in range(self.n_robots):
            self.poses[i] = None
            
            # Subscribe to AMCL pose
            # We use a lambda to capture the index 'i' correctly
            topic_name = f'/robot{i}/amcl_pose'
            sub = self.create_subscription(
                PoseWithCovarianceStamped, 
                topic_name, 
                lambda msg, idx=i: self.pose_callback(msg, idx), 
                10
            )
            self.pose_subs.append(sub)

            # Publish Other Robot Cloud (for Costmap)
            cloud_topic = f'/robot{i}/other_robot_cloud'
            pub_cloud = self.create_publisher(PointCloud2, cloud_topic, qos_profile_sensor_data)
            self.cloud_pubs.append(pub_cloud)

            self.get_logger().info(f"Configured Robot {i}: Sub={topic_name}, Pub={cloud_topic}")

        # Timer to publish clouds
        self.create_timer(0.1, self.publish_clouds)

    def pose_callback(self, msg, robot_index):
        self.poses[robot_index] = msg.pose.pose

    def publish_clouds(self):
        now = self.get_clock().now().to_msg()

        for target_robot_id in range(self.n_robots):
            # We want to build a cloud for target_robot_id containing ALL other robots
            other_robot_points = []
            
            for other_robot_id in range(self.n_robots):
                if target_robot_id == other_robot_id:
                    continue
                
                pose = self.poses.get(other_robot_id)
                if pose is None:
                    continue
                
                # Generate circle points for this other robot
                cx = pose.position.x
                cy = pose.position.y
                
                for k in range(self.points_per_robot):
                    ang = 2.0 * math.pi * (k / self.points_per_robot)
                    x = cx + self.robot_radius * math.cos(ang)
                    y = cy + self.robot_radius * math.sin(ang)
                    z = 0.0
                    other_robot_points.append((x, y, z))

            # If we see any other robots, publish the cloud
            # Even if empty, we might want to publish to clear old obstacles? 
            # Nav2 usually clears per observation, but publishing empty is safer for update.
            cloud = self.create_cloud(now, other_robot_points)
            self.cloud_pubs[target_robot_id].publish(cloud)

    def create_cloud(self, stamp, pts_xyz):
        cloud = PointCloud2()
        cloud.header = Header()
        cloud.header.stamp = stamp
        cloud.header.frame_id = self.frame_id
        
        cloud.height = 1
        cloud.width = len(pts_xyz)
        
        cloud.fields = [
            PointField(name='x', offset=0, datatype=PointField.FLOAT32, count=1),
            PointField(name='y', offset=4, datatype=PointField.FLOAT32, count=1),
            PointField(name='z', offset=8, datatype=PointField.FLOAT32, count=1),
        ]
        cloud.is_bigendian = False
        cloud.point_step = 12
        cloud.row_step = cloud.point_step * cloud.width
        cloud.is_dense = True

        buf = b''.join([struct.pack('fff', x, y, z) for (x, y, z) in pts_xyz])
        cloud.data = buf
        return cloud

def main():
    rclpy.init()
    node = MultiRobotAwareness()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()
