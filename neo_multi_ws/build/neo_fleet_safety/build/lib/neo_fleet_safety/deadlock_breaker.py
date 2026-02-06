#!/usr/bin/env python3
import math
import time
import rclpy
from rclpy.node import Node

from nav_msgs.msg import Odometry
from geometry_msgs.msg import Twist
from nav2_msgs.msg import SpeedLimit


def dist_xy(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


class DeadlockBreaker(Node):
    """
    Deadlock detection (2 robots):
      - distance < deadlock_dist
      - both robots almost stopped (|v| < v_eps)
      - persists > deadlock_time seconds

    Action:
      - enforce yield_robot STOP via SpeedLimit for hold_time
      - publish backup cmd_vel to the other robot for backup_time (higher rate)
      - release both (SpeedLimit=0.0)
    """

    def __init__(self):
        super().__init__("deadlock_breaker")

        def param(name, default):
            if self.has_parameter(name):
                return self.get_parameter(name).value
            return self.declare_parameter(name, default).value

        self.robots = param("robots", ["robot0", "robot1"])
        self.yield_robot = param("yield_robot", "robot1")

        self.deadlock_dist = float(param("deadlock_dist", 0.65))
        self.deadlock_time = float(param("deadlock_time", 1.8))
        self.v_eps = float(param("v_eps", 0.03))

        self.stop_speed = float(param("stop_speed", 0.01))
        self.backup_speed = float(param("backup_speed", -0.25))
        self.backup_time = float(param("backup_time", 2.0))
        self.hold_time = float(param("hold_time", 1.8))

        self.period = float(param("period", 0.05))  # 20 Hz

        if len(self.robots) < 2:
            raise RuntimeError("robots parameter must contain at least 2 robots")

        self.pose = {r: None for r in self.robots}
        self.vlin = {r: 0.0 for r in self.robots}

        self.deadlock_start_wall = None
        self.last_trigger_wall = 0.0

        self.pub_speed = {r: self.create_publisher(SpeedLimit, f"/{r}/speed_limit", 10) for r in self.robots}
        self.pub_cmd = {r: self.create_publisher(Twist, f"/{r}/cmd_vel_deadlock", 10) for r in self.robots}

        for r in self.robots:
            self.create_subscription(
                Odometry, f"/{r}/odom",
                lambda msg, rr=r: self._on_odom(msg, rr),
                10
            )

        self.timer = self.create_timer(self.period, self.step)

        self.get_logger().info(
            f"DeadlockBreaker ready. robots={self.robots}, yield_robot={self.yield_robot}, "
            f"deadlock_dist={self.deadlock_dist}, deadlock_time={self.deadlock_time}"
        )

    def _on_odom(self, msg: Odometry, r: str):
        p = msg.pose.pose.position
        self.pose[r] = (p.x, p.y)
        self.vlin[r] = float(msg.twist.twist.linear.x)

    def _publish_limit(self, r: str, speed_mps: float):
        m = SpeedLimit()
        m.header.stamp = self.get_clock().now().to_msg()
        m.header.frame_id = ""
        m.percentage = False
        m.speed_limit = float(speed_mps)
        self.pub_speed[r].publish(m)

    def _free(self, r: str):
        self._publish_limit(r, 0.0)

    def _stop(self, r: str):
        self._publish_limit(r, self.stop_speed)

    def _backup_cmd(self, r: str, duration_s: float):
        end = time.time() + duration_s
        t = Twist()
        t.linear.x = float(self.backup_speed)
        t.angular.z = 0.0
        while time.time() < end and rclpy.ok():
            self.pub_cmd[r].publish(t)
            time.sleep(0.02)  # 50 Hz
        self.pub_cmd[r].publish(Twist())

    def step(self):
        r0, r1 = self.robots[0], self.robots[1]

        if self.pose[r0] is None or self.pose[r1] is None:
            return

        d = dist_xy(self.pose[r0], self.pose[r1])
        stopped0 = abs(self.vlin[r0]) < self.v_eps
        stopped1 = abs(self.vlin[r1]) < self.v_eps

        noww = time.time()

        if d < self.deadlock_dist and stopped0 and stopped1:
            if self.deadlock_start_wall is None:
                self.deadlock_start_wall = noww
                return

            if (noww - self.deadlock_start_wall) < self.deadlock_time:
                return

            # prevent spam triggers
            if noww - self.last_trigger_wall < (self.hold_time + 0.5):
                return

            self.last_trigger_wall = noww
            self.deadlock_start_wall = None

            y = self.yield_robot
            other = r1 if y == r0 else r0

            self.get_logger().warn(f"DEADLOCK detected (d={d:.2f}). yield={y}, nudge={other} (backup).")

            # enforce yield
            self._stop(y)
            self._free(other)

            # nudge the other backwards
            self._backup_cmd(other, self.backup_time)

            # hold yield a bit longer
            hold_end = time.time() + self.hold_time
            while time.time() < hold_end and rclpy.ok():
                self._stop(y)
                self._free(other)
                time.sleep(0.05)

            # release
            self._free(r0)
            self._free(r1)

        else:
            self.deadlock_start_wall = None


def main():
    rclpy.init()
    node = DeadlockBreaker()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()

