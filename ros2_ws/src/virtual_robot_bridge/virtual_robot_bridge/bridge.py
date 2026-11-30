"""Nodo ROS 2 del participante. Red en hilo separado; publicación en timer ROS."""
from __future__ import annotations

import asyncio
import json
import math
import time
from queue import Empty, Queue
import threading

import rclpy
from rclpy.clock import Clock as RclClock, ClockType
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data, QoSProfile, ReliabilityPolicy
from geometry_msgs.msg import Twist
from rosgraph_msgs.msg import Clock
from sensor_msgs.msg import LaserScan, JointState
from std_msgs.msg import Int64MultiArray, String
from websockets import connect


def stamp(seconds: float):
    from builtin_interfaces.msg import Time
    whole = math.floor(seconds)
    return Time(sec=whole, nanosec=round((seconds - whole) * 1e9))


class Bridge(Node):
    def __init__(self):
        super().__init__('virtual_robot_bridge')
        for key, default in [('server_host', '127.0.0.1'), ('server_port', 8765),
                             ('participant_name', 'docente01'), ('command_hz', 20.0),
                             ('wheel_diameter_m', 0.065)]:
            self.declare_parameter(key, default)
        self.incoming = Queue(maxsize=2)
        self.command = (0.0, 0.0)
        self.last_command = 0.0
        self.command_lock = threading.Lock()
        self.shutdown = threading.Event()
        self.scan_pub = self.create_publisher(LaserScan, '/scan', qos_profile_sensor_data)
        self.joint_pub = self.create_publisher(JointState, '/joint_states', 10)
        self.encoder_pub = self.create_publisher(Int64MultiArray, '/encoders', 10)
        self.clock_pub = self.create_publisher(Clock, '/clock', QoSProfile(depth=10, reliability=ReliabilityPolicy.RELIABLE))
        self.status_pub = self.create_publisher(String, '/robot/status', 10)
        self.create_subscription(Twist, '/cmd_vel', self.on_cmd, 10)
        # /clock llega por este mismo callback; el temporizador no puede depender de use_sim_time.
        self.create_timer(0.02, self.publish_pending, clock=RclClock(clock_type=ClockType.STEADY_TIME))
        self.worker = threading.Thread(target=lambda: asyncio.run(self.network()), daemon=True)
        self.worker.start()

    def param(self, name):
        return self.get_parameter(name).value

    def on_cmd(self, msg):
        with self.command_lock:
            self.command = (float(msg.linear.x), float(msg.angular.z))
            self.last_command = time.monotonic()

    def enqueue(self, value):
        if self.incoming.full():
            try:
                self.incoming.get_nowait()
            except Empty:
                pass
        self.incoming.put_nowait(value)

    async def network(self):
        uri = f'ws://{self.param("server_host")}:{self.param("server_port")}'
        token = None
        while not self.shutdown.is_set():
            try:
                async with connect(uri, max_size=2_000_000, ping_interval=10) as ws:
                    join = {'type': 'join', 'protocol_version': 1,
                            'participant_name': self.param('participant_name')}
                    if token:
                        join['session_token'] = token
                    await ws.send(json.dumps(join))
                    welcome = json.loads(await ws.recv())
                    if welcome.get('type') != 'welcome':
                        raise RuntimeError(str(welcome))
                    token = welcome['session_token']
                    self.enqueue(('status', f'conectado:{welcome["robot_id"]}'))
                    sender = asyncio.create_task(self.send_commands(ws))
                    try:
                        async for raw in ws:
                            msg = json.loads(raw)
                            if msg.get('type') == 'telemetry':
                                self.enqueue(('telemetry', msg))
                            elif msg.get('type') == 'error':
                                self.enqueue(('status', f'error:{msg.get("code")}'))
                            if self.shutdown.is_set():
                                await ws.send(json.dumps({'type': 'leave'}))
                                break
                    finally:
                        sender.cancel()
                        await asyncio.gather(sender, return_exceptions=True)
            except Exception as exc:
                self.enqueue(('status', f'desconectado:{exc}'))
            if not self.shutdown.is_set():
                await asyncio.sleep(2)

    async def send_commands(self, ws):
        period = 1 / float(self.param('command_hz'))
        while not self.shutdown.is_set():
            with self.command_lock:
                linear, angular = self.command if time.monotonic() - self.last_command < 0.5 else (0.0, 0.0)
            await ws.send(json.dumps({'type': 'cmd_vel', 'linear_x': linear, 'angular_z': angular}))
            await asyncio.sleep(period)

    def publish_pending(self):
        while True:
            try:
                kind, value = self.incoming.get_nowait()
            except Empty:
                return
            if kind == 'status':
                self.status_pub.publish(String(data=value))
                continue
            t = float(value['sim_time'])
            now = stamp(t)
            self.clock_pub.publish(Clock(clock=now))
            self.encoder_pub.publish(Int64MultiArray(data=[int(x) for x in value['encoder_ticks']]))
            joints = JointState()
            joints.header.stamp = now
            joints.name = ['left_wheel_joint', 'right_wheel_joint']
            joints.position = [float(x) for x in value['wheel_position_rad']]
            joints.velocity = [float(x) for x in value['wheel_velocity_rad_s']]
            self.joint_pub.publish(joints)
            ranges = value.get('lidar_ranges_m')
            if ranges is not None:
                meta = value['lidar']
                scan = LaserScan()
                scan.header.stamp, scan.header.frame_id = now, 'laser_link'
                scan.angle_min = float(meta['angle_min_rad'])
                scan.angle_increment = float(meta['angle_increment_rad'])
                scan.angle_max = scan.angle_min + (len(ranges) - 1) * scan.angle_increment
                scan.time_increment = 0.0
                scan.scan_time = float(meta['scan_time_s'])
                scan.range_min = float(meta['range_min_m'])
                scan.range_max = float(meta['range_max_m'])
                scan.ranges = [math.inf if x is None else float(x) for x in ranges]
                self.scan_pub.publish(scan)

    def destroy_node(self):
        self.shutdown.set()
        self.worker.join(timeout=3)
        return super().destroy_node()


def main():
    rclpy.init()
    node = Bridge()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
