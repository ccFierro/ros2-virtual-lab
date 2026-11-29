import math
import pytest

from server.protocol import ProtocolError, decode, encode, join, velocity

ROBOT = {'max_linear_m_s': 0.3, 'max_angular_rad_s': 2.0}


def test_join_version_and_name():
    assert join(decode('{"type":"join","protocol_version":1,"participant_name":"docente01"}')) == ('docente01', None)
    with pytest.raises(ProtocolError):
        join({'type': 'join', 'protocol_version': 2, 'participant_name': 'a'})
    with pytest.raises(ProtocolError):
        join({'type': 'join', 'protocol_version': 1, 'participant_name': '../a'})


def test_velocity_clamp_and_invalid_numbers():
    assert velocity({'type': 'cmd_vel', 'linear_x': 7, 'angular_z': -8}, ROBOT) == (0.3, -2.0)
    for bad in (float('nan'), float('inf'), True, '0.2'):
        with pytest.raises(ProtocolError):
            velocity({'type': 'cmd_vel', 'linear_x': bad, 'angular_z': 0}, ROBOT)
    with pytest.raises(ProtocolError):
        decode('{"type":"cmd_vel","linear_x":NaN}')
    with pytest.raises(ValueError):
        encode({'ranges': [math.inf]})


def test_limits():
    with pytest.raises(ProtocolError):
        decode(' ' * 4097)
    with pytest.raises(ProtocolError):
        decode(b'{}')
