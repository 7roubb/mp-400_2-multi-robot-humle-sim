#!/usr/bin/env python3
import math
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import PoseWithCovarianceStamped, PoseStamped
from sensor_msgs.msg import PointCloud2, PointField
from std_msgs.msg import Header
import struct

def make_pointcloud(points, frame_id="map"):
    fields = [
        PointField(name="x", offset=0, datatype=PointField.FLOAT32, count=1),
        PointField(name="y", offset=4, datatype=PointField.FLOAT32, count=1),
        PointField(name="z", offset=8, datatype=PointField.FLOAT32, count=1),
    ]
    data = b"".join([struct.pack("fff", *p) for p in points])
    msg = PointCloud2()
    msg.header = Header()
    msg.header.stamp = rclpy.time.Time().to_msg()
    msg.header.frame_id = frame_id
    msg.height = 1
    msg.width = len(points)
    msg.fields = fields
    msg.is_bigendian = False
    msg.point_step = 12
    msg.row_step = msg.point_step * msg.width
    msg.data = data
    msg.is_dense = True
    return msg

class MultiRobotAwareness(Node):
    def __init__(self):
        super().__init__("multi_robot_awareness")

        self.robot0_pose = None
        self.robot1_pose = None

        self.create_subscription(PoseWithCovarianceStamped, "/robot0/amcl_pose", self.cb0, 10)
        self.create_subscription(PoseWithCovarianceStamped, "/robot1/amcl_pose", self.cb1, 10)

        self.pub_cloud0 = self.create_publisher(PointCloud2, "/robot0/other_robot_cloud", 10)
        self.pub_cloud1 = self.create_publisher(PointCloud2, "/robot1/other_robot_cloud", 10)

        self.pub_pose0 = self.create_publisher(PoseStamped, "/robot0/other_robot_pose", 10)
        self.pub_pose1 = self.create_publisher(PoseStamped, "/robot1/other_robot_pose", 10)

        self.declare_parameter("radius", 0.55)
        self.declare_parameter("num_points", 30)
        self.declare_parameter("frame_id", "map")

        self.timer = self.create_timer(0.1, self.tick)
        self.get_logger().info("multi_robot_awareness started")

    def cb0(self, msg):
        self.robot0_pose = msg.pose.pose

    def cb1(self, msg):
        self.robot1_pose = msg.pose.pose

    def ring_points(self, cx, cy, r, n):
        pts = []
        for i in range(n):
            a = 2.0 * math.pi * i / float(n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a), 0.15))
        return pts

    def tick(self):
        if self.robot0_pose is None or self.robot1_pose is None:
            return

        radius = float(self.get_parameter("radius").value)
        n = int(self.get_parameter("num_points").value)
        frame_id = str(self.get_parameter("frame_id").value)

        # Robot0 sees Robot1
        x1 = self.robot1_pose.position.x
        y1 = self.robot1_pose.position.y
        cloud0 = make_pointcloud(self.ring_points(x1, y1, radius, n), frame_id)
        cloud0.header.stamp = self.get_clock().now().to_msg()
        self.pub_cloud0.publish(cloud0)

        pose0 = PoseStamped()
        pose0.header.stamp = self.get_clock().now().to_msg()
        pose0.header.frame_id = frame_id
        pose0.pose = self.robot1_pose
        self.pub_pose0.publish(pose0)

        # Robot1 sees Robot0
        x0 = self.robot0_pose.position.x
        y0 = self.robot0_pose.position.y
        cloud1 = make_pointcloud(self.ring_points(x0, y0, radius, n), frame_id)
        cloud1.header.stamp = self.get_clock().now().to_msg()
        self.pub_cloud1.publish(cloud1)

        pose1 = PoseStamped()
        pose1.header.stamp = self.get_clock().now().to_msg()
        pose1.header.frame_id = frame_id
        pose1.pose = self.robot0_pose
        self.pub_pose1.publish(pose1)

def main():
    rclpy.init()
    node = MultiRobotAwareness()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.shutdown()

if __name__ == "__main__":
    main()
