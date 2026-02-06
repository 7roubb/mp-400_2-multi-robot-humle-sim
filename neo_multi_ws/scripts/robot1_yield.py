#!/usr/bin/env python3
"""
robot1_yield.py — Robot1 always yields to Robot0 (priority) بشكل صحيح (relative frame).

- Subscribes:
  /robot0/amcl_pose  (PoseWithCovarianceStamped)
  /robot1/amcl_pose  (PoseWithCovarianceStamped)

- Publishes:
  /robot1/speed_limit (nav2_msgs/SpeedLimit)

الفكرة:
نحسب متجه robot0 بالنسبة لـ robot1 في إطار robot1 (x للأمام)
وبناء عليه نطبّق slow/stop إذا robot0 قدّامه وبمسافة قريبة.
"""
import math
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import PoseWithCovarianceStamped
from nav2_msgs.msg import SpeedLimit


def yaw_from_quat(q):
    # planar yaw from quaternion
    siny_cosp = 2.0 * (q.w * q.z + q.x * q.y)
    cosy_cosp = 1.0 - 2.0 * (q.y * q.y + q.z * q.z)
    return math.atan2(siny_cosp, cosy_cosp)


class Robot1Yield(Node):
    def __init__(self):
        super().__init__("robot1_yield")

        # === Topics ===
        self.pose0_topic = "/robot0/amcl_pose"
        self.pose1_topic = "/robot1/amcl_pose"
        self.speed_limit_topic = "/robot1/speed_limit"

        # === Distances (اضبطها حسب ما تريد) ===
        self.stop_dist = 0.70   # إذا robot0 قريب جدًا قدّام robot1 -> شبه توقف
        self.slow_dist = 1.50   # إذا ضمنها -> تبطيء

        # === Limits (percentage=True) ===
        # ملاحظة: في SpeedLimit بالـ Nav2، "0.0" غالبًا يعني "إزالة limit"
        # عشان هيك نخلي stop_percent رقم صغير >0 بدل 0.
        self.stop_percent = 2.0     # 2% من السرعة (شبه توقف)
        self.slow_percent = 30.0    # 30% تبطيء
        self.free_percent = 0.0     # إزالة limit

        # فقط إذا robot0 ضمن مخروط أمام robot1
        self.front_cone_deg = 90.0  # +/-45 درجة

        self.pose0 = None
        self.pose1 = None

        self.sub0 = self.create_subscription(PoseWithCovarianceStamped, self.pose0_topic, self.cb0, 10)
        self.sub1 = self.create_subscription(PoseWithCovarianceStamped, self.pose1_topic, self.cb1, 10)
        self.pub = self.create_publisher(SpeedLimit, self.speed_limit_topic, 10)

        self.timer = self.create_timer(0.2, self.on_timer)

        self.get_logger().info(f"Sub: {self.pose0_topic}, {self.pose1_topic}")
        self.get_logger().info(f"Pub: {self.speed_limit_topic}")

    def cb0(self, msg):
        self.pose0 = msg.pose.pose

    def cb1(self, msg):
        self.pose1 = msg.pose.pose

    def publish_limit_percent(self, percent: float):
        msg = SpeedLimit()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = ""
        msg.percentage = True
        msg.speed_limit = float(percent)
        self.pub.publish(msg)

    def on_timer(self):
        if self.pose0 is None or self.pose1 is None:
            self.publish_limit_percent(self.free_percent)
            return

        # positions in map
        x0 = self.pose0.position.x
        y0 = self.pose0.position.y
        x1 = self.pose1.position.x
        y1 = self.pose1.position.y

        dx = x0 - x1
        dy = y0 - y1

        # robot1 yaw in map
        yaw1 = yaw_from_quat(self.pose1.orientation)

        # rotate (dx,dy) from map into robot1 frame: R(-yaw1)
        x_rel = math.cos(yaw1) * dx + math.sin(yaw1) * dy
        y_rel = -math.sin(yaw1) * dx + math.cos(yaw1) * dy

        dist = math.hypot(x_rel, y_rel)
        angle = math.degrees(math.atan2(y_rel, x_rel))

        in_front = (x_rel > 0.0) and (abs(angle) <= (self.front_cone_deg / 2.0))

        if not in_front:
            self.publish_limit_percent(self.free_percent)
            return

        if dist <= self.stop_dist:
            self.publish_limit_percent(self.stop_percent)
        elif dist <= self.slow_dist:
            self.publish_limit_percent(self.slow_percent)
        else:
            self.publish_limit_percent(self.free_percent)


def main():
    rclpy.init()
    node = Robot1Yield()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()

