#!/usr/bin/env python3
import math
import rclpy
from rclpy.node import Node
from nav_msgs.msg import Odometry
from geometry_msgs.msg import Twist


def dist_xy(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


class YieldManager(Node):
    """
    Simple fleet yielding:
      - If distance < near_dist => priority_robot passes, other robot stops (SpeedLimit).
      - Release only if distance > far_dist (hysteresis).
    """

    def __init__(self):
        super().__init__("yield_manager")

        # helper that does NOT override Node methods
        def param(name, default):
            if self.has_parameter(name):
                return self.get_parameter(name).value
            return self.declare_parameter(name, default).value

        self.robots = param("robots", ["robot0", "robot1"])
        self.priority_robot = param("priority_robot", "robot0")

        self.near_dist = float(param("near_dist", 0.70))
        self.far_dist = float(param("far_dist", 1.00))

        # unused now but kept for compatibility
        self.stop_speed = float(param("stop_speed", 0.01))
        self.period = float(param("period", 0.10))

        if len(self.robots) < 2:
            raise RuntimeError("robots parameter must contain at least 2 robots")

        self.pos = {r: None for r in self.robots}
        self.yielding = False

        self.pub = {}
        # Changed to Twist for TwistMux override
        for r in self.robots:
            self.pub[r] = self.create_publisher(Twist, f"/{r}/cmd_vel_yield", 10)
            self.create_subscription(
                Odometry, f"/{r}/odom",
                lambda msg, rr=r: self._on_odom(msg, rr),
                10
            )

        self.timer = self.create_timer(self.period, self.step)

        self.get_logger().info(
            f"YieldManager (TwistMux Edition) ready. robots={','.join(self.robots)}, "
            f"default_priority={self.priority_robot}, near={self.near_dist:.2f}, far={self.far_dist:.2f}"
        )

    def _on_odom(self, msg: Odometry, robot_name: str):
        p = msg.pose.pose.position
        self.pos[robot_name] = (p.x, p.y)

    def _stop(self, robot_name: str):
        # Publish 0 velocity to OVERRIDE navigation via TwistMux (Priority 30)
        t = Twist()
        t.linear.x = 0.0
        t.angular.z = 0.0
        self.pub[robot_name].publish(t)

    def _free(self, robot_name: str):
        # Do nothing - let TwistMux timeout (0.5s) clear the lock
        # This yields control back to Nav2 (Priority 10)
        pass

    def step(self):
        if any(self.pos[r] is None for r in self.robots[:2]):
            return

        r0, r1 = self.robots[0], self.robots[1]
        d = dist_xy(self.pos[r0], self.pos[r1])

        pr = self.priority_robot
        other = r1 if pr == r0 else r0

        if not self.yielding:
            if d < self.near_dist:
                self.yielding = True
                self.get_logger().info(f"Too close (d={d:.2f}). pass={pr}, yield={other}")
                self._stop(other)
            else:
                self._free(r0)
                self._free(r1)
        else:
            if d > self.far_dist:
                self.yielding = False
                self.get_logger().info(f"Clear (d={d:.2f}). free_all")
                self._free(r0)
                self._free(r1)
            else:
                # Keep stopping the yielding robot
                self._stop(other)


def main():
    rclpy.init()
    node = YieldManager()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()

