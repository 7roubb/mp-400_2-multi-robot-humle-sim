#!/usr/bin/env python3
import math
import rclpy
from rclpy.parameter import Parameter
from rclpy.exceptions import ParameterAlreadyDeclaredException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data

from geometry_msgs.msg import PoseWithCovarianceStamped, PoseStamped
from sensor_msgs.msg import PointCloud2, PointField
from std_msgs.msg import Header

class MultiRobotAwareness(Node):
    """
    يأخذ /robot0/amcl_pose و /robot1/amcl_pose
    ويحوّل كل روبوت للثاني إلى:
      - /robot0/other_robot_pose + /robot0/other_robot_cloud
      - /robot1/other_robot_pose + /robot1/other_robot_cloud
    """
    def __init__(self):
        super().__init__('multi_robot_awareness')

        # use_sim_time (تجنب ParameterAlreadyDeclaredException)
        try:
            self.declare_parameter('use_sim_time', True)
        except ParameterAlreadyDeclaredException:
            pass
        self.set_parameters([Parameter('use_sim_time', Parameter.Type.BOOL, True)])

        self.declare_parameter('frame_id', 'map')
        self.declare_parameter('robot_radius', 0.35)   # تقريب جسم الروبوت
        self.declare_parameter('points_per_robot', 24) # كثافة النقاط حول الروبوت

        self.frame_id = self.get_parameter('frame_id').get_parameter_value().string_value
        self.robot_radius = self.get_parameter('robot_radius').get_parameter_value().double_value
        self.points_per_robot = int(self.get_parameter('points_per_robot').get_parameter_value().integer_value)

        self.pose0 = None
        self.pose1 = None

        self.sub0 = self.create_subscription(
            PoseWithCovarianceStamped, '/robot0/amcl_pose', self.cb0, 10
        )
        self.sub1 = self.create_subscription(
            PoseWithCovarianceStamped, '/robot1/amcl_pose', self.cb1, 10
        )

        self.pub0_pose = self.create_publisher(PoseStamped, '/robot0/other_robot_pose', 10)
        self.pub1_pose = self.create_publisher(PoseStamped, '/robot1/other_robot_pose', 10)

        self.pub0_cloud = self.create_publisher(PointCloud2, '/robot0/other_robot_cloud', qos_profile_sensor_data)
        self.pub1_cloud = self.create_publisher(PointCloud2, '/robot1/other_robot_cloud', qos_profile_sensor_data)

        self.timer = self.create_timer(0.1, self.on_timer)  # 10Hz

    def cb0(self, msg: PoseWithCovarianceStamped):
        self.pose0 = msg.pose.pose

    def cb1(self, msg: PoseWithCovarianceStamped):
        self.pose1 = msg.pose.pose

    def on_timer(self):
        if self.pose0 is None or self.pose1 is None:
            return

        # robot0 يرى robot1
        self.publish_other(robot_ns=0, other_pose=self.pose1)
        # robot1 يرى robot0
        self.publish_other(robot_ns=1, other_pose=self.pose0)

    def publish_other(self, robot_ns: int, other_pose):
        now = self.get_clock().now().to_msg()

        # PoseStamped
        ps = PoseStamped()
        ps.header.stamp = now
        ps.header.frame_id = self.frame_id
        ps.pose = other_pose

        # Cloud: نقاط دائرة حول الروبوت الآخر
        pts = []
        cx = other_pose.position.x
        cy = other_pose.position.y
        for k in range(self.points_per_robot):
            ang = 2.0 * math.pi * (k / self.points_per_robot)
            x = cx + self.robot_radius * math.cos(ang)
            y = cy + self.robot_radius * math.sin(ang)
            z = 0.0
            pts.append((x, y, z))

        cloud = self.make_cloud(now, pts)

        if robot_ns == 0:
            self.pub0_pose.publish(ps)
            self.pub0_cloud.publish(cloud)
        else:
            self.pub1_pose.publish(ps)
            self.pub1_cloud.publish(cloud)

    def make_cloud(self, stamp, pts_xyz):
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

        import struct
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

