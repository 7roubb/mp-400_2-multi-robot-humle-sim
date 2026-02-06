#!/usr/bin/env python3
import math

import rclpy
from rclpy.node import Node

from geometry_msgs.msg import PoseWithCovarianceStamped, PoseStamped
from std_msgs.msg import Header
from sensor_msgs.msg import PointCloud2

from sensor_msgs_py import point_cloud2


class OtherRobotCloud(Node):
    def __init__(self):
        super().__init__('other_robot_cloud')

        self.declare_parameter('other_ns', '/robot1')
        self.declare_parameter('radius', 0.45)   # زوّدها/قلّلها حسب حجم الروبوت
        self.declare_parameter('points', 36)
        self.declare_parameter('z', 0.05)
        self.declare_parameter('frame', 'map')

        self.other_ns = str(self.get_parameter('other_ns').value).rstrip('/')
        self.radius = float(self.get_parameter('radius').value)
        self.n = int(self.get_parameter('points').value)
        self.z = float(self.get_parameter('z').value)
        self.frame = str(self.get_parameter('frame').value)

        self.last_pose = None

        # نقرأ amcl_pose للروبوت الآخر (مطلق)
        self.pose_sub = self.create_subscription(
            PoseWithCovarianceStamped,
            f'{self.other_ns}/amcl_pose',
            self.cb_pose,
            10
        )

        # ننشر داخل namespace تبع هذا الروبوت
        self.pub_cloud = self.create_publisher(PointCloud2, 'other_robot_cloud', 10)
        self.pub_pose = self.create_publisher(PoseStamped, 'other_robot_pose', 10)

        self.timer = self.create_timer(0.1, self.on_timer)  # 10 Hz

    def cb_pose(self, msg: PoseWithCovarianceStamped):
        self.last_pose = msg

    def on_timer(self):
        if self.last_pose is None:
            return

        # pose للعرض/الديبغ
        ps = PoseStamped()
        ps.header.stamp = self.get_clock().now().to_msg()
        ps.header.frame_id = self.frame  # map
        ps.pose = self.last_pose.pose.pose
        self.pub_pose.publish(ps)

        p = self.last_pose.pose.pose.position

        # دائرة نقاط حول الروبوت الآخر (بتصير obstacle)
        pts = []
        for i in range(self.n):
            a = 2.0 * math.pi * i / self.n
            pts.append((float(p.x + self.radius * math.cos(a)),
                        float(p.y + self.radius * math.sin(a)),
                        float(self.z)))

        header = Header()
        header.stamp = self.get_clock().now().to_msg()
        header.frame_id = self.frame  # map
        cloud = point_cloud2.create_cloud_xyz32(header, pts)
        self.pub_cloud.publish(cloud)


def main():
    rclpy.init()
    node = OtherRobotCloud()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
