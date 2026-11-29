"""Pruebas sin dependencias externas: python tests/smoke_core.py"""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from server.protocol import ProtocolError, decode, encode, join, velocity
from server.session_manager import Sessions
from server.simulation_manager import MockBackend, wheel_speeds
from ros2_ws.src.virtual_robot_odometry.virtual_robot_odometry.kinematics import integrate


class CoreTest(unittest.TestCase):
    def setUp(self):
        self.robot = {'wheel_diameter_m': 0.065, 'wheel_separation_m': 0.15,
                      'encoder_ticks_per_rev': 4096, 'lidar_samples': 360}

    def test_protocol(self):
        self.assertEqual(join(decode('{"type":"join","protocol_version":1,"participant_name":"a"}')),
                         ('a', None))
        self.assertEqual(velocity({'type': 'cmd_vel', 'linear_x': 7, 'angular_z': -8},
                                  {'max_linear_m_s': .3, 'max_angular_rad_s': 2}), (.3, -2.0))
        with self.assertRaises(ProtocolError):
            decode('{"type":"cmd_vel","linear_x":NaN}')
        with self.assertRaises(ValueError):
            encode({'bad': float('inf')})

    def test_sessions_and_backend(self):
        sessions = Sessions(2, 30)
        first, _ = sessions.attach('a', None, object())
        second, _ = sessions.attach('b', None, object())
        backend = MockBackend(self.robot)
        backend.spawn(first)
        backend.spawn(second)
        readings = backend.exchange({first.robot_id: (.2, 0)}, .05, True)
        self.assertNotEqual(readings[first.robot_id]['encoder_ticks'],
                            readings[second.robot_id]['encoder_ticks'])
        self.assertEqual(len(readings[first.robot_id]['lidar_ranges_m']), 360)
        sessions.detach(first)
        resumed, created = sessions.attach('a', first.token, object())
        self.assertIs(resumed, first)
        self.assertFalse(created)

    def test_kinematics(self):
        self.assertEqual(wheel_speeds(.2, 0, self.robot)[0], wheel_speeds(.2, 0, self.robot)[1])
        x, y, yaw, _, _ = integrate(0, 0, 0, 4096, 4096, 4096, .0325, .15)
        self.assertAlmostEqual(x, .2042035225)
        self.assertEqual((y, yaw), (0, 0))


if __name__ == '__main__':
    unittest.main()
