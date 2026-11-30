from __future__ import annotations

import math

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from nav_msgs.msg import Odometry
from geometry_msgs.msg import TransformStamped
from std_msgs.msg import Int64MultiArray
from tf2_ros import TransformBroadcaster

from .kinematics import integrate


class OdometryNode(Node):
    def __init__(self):
        super().__init__('virtual_robot_odometry')
        for name, value in [('wheel_diameter_m', 0.065), ('wheel_separation_m', 0.15),
                            ('encoder_ticks_per_rev', 4096)]:
            self.declare_parameter(name, value)
        self.radius = float(self.get_parameter('wheel_diameter_m').value) / 2
        self.separation = float(self.get_parameter('wheel_separation_m').value)
        self.resolution = int(self.get_parameter('encoder_ticks_per_rev').value)
        self.pose = (0.0, 0.0, 0.0)
        self.previous = None
        self.previous_time = None
        self.publisher = self.create_publisher(Odometry, '/odom', 10)
        self.tf = TransformBroadcaster(self)
        self.create_subscription(Int64MultiArray, '/encoders', self.on_encoder, 10)

    def on_encoder(self, msg):
        if len(msg.data) != 2:
            self.get_logger().warning('Se esperan dos encoders: izquierdo, derecho')
            return
        current = (int(msg.data[0]), int(msg.data[1]))
        now = self.get_clock().now()
        seconds = now.nanoseconds / 1e9
        if self.previous is None or self.previous_time is None or seconds <= self.previous_time:
            if self.previous_time is not None and seconds < self.previous_time:
                self.pose = (0.0, 0.0, 0.0)
            self.previous, self.previous_time = current, seconds
            return
        dt = seconds - self.previous_time
        dl, dr = current[0] - self.previous[0], current[1] - self.previous[1]
        x, y, yaw, distance, turn = integrate(*self.pose, dl, dr, self.resolution,
                                              self.radius, self.separation)
        self.pose = (x, y, yaw)
        self.previous, self.previous_time = current, seconds
        half = yaw / 2
        quaternion_z, quaternion_w = math.sin(half), math.cos(half)
        odom = Odometry()
        odom.header.stamp = now.to_msg()
        odom.header.frame_id, odom.child_frame_id = 'odom', 'base_footprint'
        odom.pose.pose.position.x, odom.pose.pose.position.y = x, y
        odom.pose.pose.orientation.z, odom.pose.pose.orientation.w = quaternion_z, quaternion_w
        odom.twist.twist.linear.x = distance / dt
        odom.twist.twist.angular.z = turn / dt
        self.publisher.publish(odom)
        transform = TransformStamped()
        transform.header = odom.header
        transform.child_frame_id = 'base_footprint'
        transform.transform.translation.x, transform.transform.translation.y = x, y
        transform.transform.rotation.z, transform.transform.rotation.w = quaternion_z, quaternion_w
        self.tf.sendTransform(transform)


def main():
    rclpy.init()
    node = OdometryNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
