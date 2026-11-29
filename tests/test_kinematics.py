import math

from server.simulation_manager import MockBackend, wheel_speeds, ticks
from server.session_manager import Sessions
from ros2_ws.src.virtual_robot_odometry.virtual_robot_odometry.kinematics import integrate

ROBOT = {'wheel_diameter_m': 0.065, 'wheel_separation_m': 0.15,
         'encoder_ticks_per_rev': 4096, 'lidar_samples': 360}


def test_differential_and_encoder_odometry():
    left, right = wheel_speeds(0.2, 0, ROBOT)
    assert left == right
    assert ticks(2 * math.pi, ROBOT) == 4096
    x, y, yaw, distance, turn = integrate(0, 0, 0, 4096, 4096, 4096, 0.0325, 0.15)
    assert math.isclose(x, 2 * math.pi * 0.0325)
    assert y == yaw == turn == 0


def test_independent_mock_robots():
    sessions = Sessions(2, 30)
    one, _ = sessions.attach('a', None, object())
    two, _ = sessions.attach('b', None, object())
    backend = MockBackend(ROBOT)
    backend.spawn(one)
    backend.spawn(two)
    sample = backend.exchange({one.robot_id: (0.2, 0), two.robot_id: (0, 0)}, 0.05, True)
    assert sample[one.robot_id]['encoder_ticks'] != sample[two.robot_id]['encoder_ticks']
    assert len(sample[one.robot_id]['lidar_ranges_m']) == 360
    backend.stop(one)
    assert backend.robots[one.robot_id]['vel'] == [0, 0]
