#!/usr/bin/env python3
import math
import rclpy
from rclpy.node import Node
from rclpy.parameter import Parameter
from geometry_msgs.msg import PoseWithCovarianceStamped
from nav2_msgs.msg import SpeedLimit

def yaw_from_quat(q):
    siny_cosp = 2.0 * (q.w * q.z + q.x * q.y)
    cosy_cosp = 1.0 - 2.0 * (q.y * q.y + q.z * q.z)
    return math.atan2(siny_cosp, cosy_cosp)

class FleetSpeedLimit(Node):
    """
    Monitors relative positions of N robots.
    If Robot A is close to Robot B, and A has LOWER priority than B (e.g. ID_A > ID_B),
    then Robot A yields (slows down or stops) using nav2_msgs/SpeedLimit.
    
    Priority Rule: Robot 0 > Robot 1 > Robot 2 > ...
    (Robot 0 never yields to others).
    """
    def __init__(self):
        super().__init__('fleet_speed_limit')

        self.declare_parameter('number_of_robots', 4)
        
        # Distances and Speed settings
        self.declare_parameter('stop_dist', 0.80)
        self.declare_parameter('slow_dist', 1.80)
        self.declare_parameter('front_cone_deg', 120.0) # Field of view for yielding
        
        # SpeedLimit percentages (Nav2 uses float, 0.0 = no limit usually, but here we treat it carefully)
        # In Nav2 SpeedLimit msg: 
        #   percentage=True, speed_limit=30.0 means 30% of max speed.
        #   speed_limit=0.0 means REMOVE limit (100% allowed).
        self.declare_parameter('stop_percent', 1.0) # 1% ~ stop
        self.declare_parameter('slow_percent', 30.0)
        
        self.n_robots = self.get_parameter('number_of_robots').value
        self.stop_dist = self.get_parameter('stop_dist').value
        self.slow_dist = self.get_parameter('slow_dist').value
        self.front_cone_deg = self.get_parameter('front_cone_deg').value
        
        self.stop_percent = self.get_parameter('stop_percent').value
        self.slow_percent = self.get_parameter('slow_percent').value
        
        self.poses = {}
        self.pubs_limit = {}
        
        # State: current applied limit per robot (to avoid spamming topics)
        self.current_limits = {} 

        for i in range(self.n_robots):
            self.poses[i] = None
            self.current_limits[i] = 0.0 # 0.0 means free/no limit
            
            # Subscribe to pose
            topic_sub = f'/robot{i}/amcl_pose'
            self.create_subscription(
                PoseWithCovarianceStamped, 
                topic_sub, 
                lambda msg, idx=i: self.pose_callback(msg, idx), 
                10
            )
            
            # Publish SpeedLimit
            topic_pub = f'/robot{i}/speed_limit'
            self.pubs_limit[i] = self.create_publisher(SpeedLimit, topic_pub, 10)
            
            self.get_logger().info(f"FleetSpeedLimit: Monitoring Robot {i} ({topic_sub} -> {topic_pub})")

        self.create_timer(0.2, self.check_safety)

    def pose_callback(self, msg, idx):
        self.poses[idx] = msg.pose.pose

    def check_safety(self):
        # We determine the STRICTEST limit required for each robot
        # Default requirement: 0.0 (Free)
        required_limits = {i: 0.0 for i in range(self.n_robots)}
        
        for i in range(self.n_robots):
            if self.poses[i] is None:
                continue
            
            # Check against all HIGHER priority robots (j < i)
            # If i has higher ID, it must yield to j with lower ID.
            # (Robot 0 loop range(0) -> empty, never yields)
            for j in range(i): 
                if self.poses[j] is None:
                    continue
                
                limit = self.calculate_interaction(subject_idx=i, target_idx=j)
                
                # Apply the most restrictive limit (Lowest Percentage is strictest?)
                # Wait, SpeedLimit semantics: 
                #   If percentage=True: 1.0 is 1% (Slow), 100.0 is 100% (Fast).
                #   So we want the MINIMUM value.
                #   0.0 is special "NO LIMIT", effectively infinity/100%.
                
                if limit > 0.0:
                    current_req = required_limits[i]
                    # If current is 0.0 (free), take the new limit
                    if current_req == 0.0:
                        required_limits[i] = limit
                    else:
                        # Take the stricter (smaller) non-zero limit
                        required_limits[i] = min(current_req, limit)

        # Publish updates
        for i in range(self.n_robots):
            self.publish_limit(i, required_limits[i])

    def calculate_interaction(self, subject_idx, target_idx):
        # Robot 'subject' yields to 'target'
        # Calculate target position relative to subject
        
        pose_s = self.poses[subject_idx]
        pose_t = self.poses[target_idx]
        
        dx = pose_t.position.x - pose_s.position.x
        dy = pose_t.position.y - pose_s.position.y
        dist = math.hypot(dx, dy)
        
        # Transform to subject frame to check if target is IN FRONT
        yaw_s = yaw_from_quat(pose_s.orientation)
        
        x_rel = math.cos(yaw_s) * dx + math.sin(yaw_s) * dy
        y_rel = -math.sin(yaw_s) * dx + math.cos(yaw_s) * dy
        
        angle_deg = math.degrees(math.atan2(y_rel, x_rel))
        
        # Check if target is within front cone
        in_front = (x_rel > 0.0) and (abs(angle_deg) <= (self.front_cone_deg / 2.0))
        
        if not in_front:
            return 0.0 # No limit needed
            
        if dist <= self.stop_dist:
            return self.stop_percent
        elif dist <= self.slow_dist:
            return self.slow_percent
        else:
            return 0.0

    def publish_limit(self, idx, limit_val):
        # De-duplicate publications to reduce traffic
        # But we should publish at least occasionally or latching? Nav2 SpeedLimit is typically topic-based.
        # We'll publish every time for safety, logic overhead is low.
        
        msg = SpeedLimit()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = ""
        msg.percentage = True
        msg.speed_limit = float(limit_val)
        
        self.pubs_limit[idx].publish(msg)

def main():
    rclpy.init()
    node = FleetSpeedLimit()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()
