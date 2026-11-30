import asyncio
import json

import pytest
from websockets.asyncio.client import connect
from websockets.asyncio.server import serve

from server.main import LabServer
from server.protocol import ProtocolError, join_request, wheel_velocity


ROBOT = {"wheel_diameter_m": 0.065, "wheel_separation_m": 0.15,
         "max_linear_m_s": 0.3, "max_angular_rad_s": 2.0,
         "max_wheel_rad_s": 15.0, "encoder_ticks_per_rev": 4096,
         "lidar_samples": 3, "lidar_range_min_m": 0.05, "lidar_range_max_m": 6.0}


def request(version, config=None):
    result = {"type": "join", "protocol_version": version, "participant_name": "teacher"}
    if config is not None:
        result["robot_config"] = config
    return result


def test_version_and_safe_visual_config():
    assert join_request(request(1)) == ("teacher", None, 1, {})
    visual = {"name": "class_robot", "color_rgba": [0.2, 0.3, 0.4, 1.0],
              "chassis_shape": "rectangular", "chassis_length_m": 0.2,
              "lidar_xyz_m": [0.02, 0.0, 0.12]}
    assert join_request(request(2, visual))[3] == visual
    for invalid in ({"script": "os.execute('bad')"}, {"color_rgba": [2, 0, 0, 1]},
                    {"chassis_length_m": 2.0}, {"lidar_xyz_m": [0, 0, float('nan')]}):
        with pytest.raises(ProtocolError):
            join_request(request(2, invalid))
    with pytest.raises(ProtocolError):
        join_request(request(1, visual))


def test_wheel_command_validation_and_server_limit():
    assert wheel_velocity({"type": "wheel_cmd", "left_rad_s": 99,
                           "right_rad_s": -99}, ROBOT) == (15.0, -15.0)
    with pytest.raises(ProtocolError):
        wheel_velocity({"type": "wheel_cmd", "left_rad_s": float('inf'),
                        "right_rad_s": 0}, ROBOT)


@pytest.mark.asyncio
async def test_modular_client_requires_wheel_commands_and_watchdog_stops_robot():
    cfg = {"backend": "mock", "max_participants": 2, "session_grace_s": 0.05,
           "command_timeout_s": 0.1, "simulation_tick_hz": 50,
           "lidar_hz": 10, "telemetry_hz": 50, "max_message_bytes": 4096}
    lab = LabServer(cfg, ROBOT)
    async with serve(lab.handler, "127.0.0.1", 0) as server:
        task = asyncio.create_task(lab.tick())
        try:
            port = server.sockets[0].getsockname()[1]
            async with connect(f"ws://127.0.0.1:{port}") as ws:
                await ws.send(json.dumps(request(2)))
                welcome = json.loads(await asyncio.wait_for(ws.recv(), 1))
                assert welcome["protocol_version"] == 2
                robot_id = welcome["robot_id"]
                await ws.send(json.dumps({"type": "cmd_vel", "linear_x": 0.1, "angular_z": 0}))
                await ws.send(json.dumps({"type": "wheel_cmd", "left_rad_s": 2,
                                          "right_rad_s": 3}))
                await asyncio.sleep(0.07)
                assert lab.backend.robots[robot_id]["angles"][0] > 0
                await asyncio.sleep(0.15)
                assert lab.backend.robots[robot_id]["vel"] == [0.0, 0.0]
            assert not lab.stop_event.is_set()
        finally:
            lab.stop_event.set()
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            lab.executor.shutdown(wait=True)


@pytest.mark.asyncio
async def test_modular_session_reconnects_only_with_same_configuration():
    cfg = {"backend": "mock", "max_participants": 2, "session_grace_s": 1.0,
           "command_timeout_s": 0.5, "simulation_tick_hz": 20,
           "lidar_hz": 5, "telemetry_hz": 20, "max_message_bytes": 4096}
    lab = LabServer(cfg, ROBOT)
    config = {"name": "aula", "color_rgba": [0.1, 0.2, 0.3, 1.0]}
    async with serve(lab.handler, "127.0.0.1", 0) as server:
        port = server.sockets[0].getsockname()[1]
        uri = f"ws://127.0.0.1:{port}"
        try:
            async with connect(uri) as ws:
                await ws.send(json.dumps(request(2, config)))
                welcome = json.loads(await ws.recv())
                token, robot_id = welcome["session_token"], welcome["robot_id"]
            await asyncio.sleep(0.03)
            async with connect(uri) as ws:
                message = {**request(2, config), "session_token": token}
                await ws.send(json.dumps(message))
                resumed = json.loads(await ws.recv())
                assert resumed["resumed"] and resumed["robot_id"] == robot_id
            await asyncio.sleep(0.03)
            async with connect(uri) as ws:
                message = {**request(2, {"name": "otro"}), "session_token": token}
                await ws.send(json.dumps(message))
                error = json.loads(await ws.recv())
                assert error["type"] == "error" and error["code"] == "session"
        finally:
            lab.executor.shutdown(wait=True)
