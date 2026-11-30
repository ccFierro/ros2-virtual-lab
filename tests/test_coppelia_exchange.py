"""Regresión del formato Lua/ZeroMQ en el límite con el servidor."""

import asyncio
import json

import pytest
from websockets.asyncio.client import connect
from websockets.asyncio.server import serve

from server.main import LabServer
from server.simulation_manager import CoppeliaBackend


ROBOT = {
    "wheel_diameter_m": 0.065, "wheel_separation_m": 0.15,
    "encoder_ticks_per_rev": 4096, "lidar_samples": 3,
    "lidar_range_max_m": 6.0, "lidar_range_min_m": 0.05,
}


class FakeSim:
    def __init__(self):
        self.response = []

    def callScriptFunction(self, name, script, targets, lidar, max_range, samples):
        assert name == "exchange"
        return self.response

    def getSimulationTime(self):
        return 1.25

    def getObjectPosition(self, handle):
        return [0.0, 0.0, 0.0]

    def getObjectOrientation(self, handle):
        return [0.0, 0.0, 0.0]


def row():
    return {"sim_time": 1.25, "wheel_position_rad": [0.1, 0.2],
            "wheel_velocity_rad_s": [1.0, 2.0], "lidar_ranges_m": [1.0, -1, 2.0]}


def backend():
    result = CoppeliaBackend(ROBOT, "127.0.0.1", 23000)
    result.sim = FakeSim()
    result.script = 1
    return result


def test_empty_lua_table_before_and_after_robot():
    lab = backend()
    assert lab.exchange({}, 0.05, False) == {}
    lab.handles["robot_01"] = 10
    lab.angles["robot_01"] = {"previous": None, "total": [0.0, 0.0]}
    lab.sim.response = {"robot_01": row()}
    sample = lab.exchange({"robot_01": (0.1, 0.0)}, 0.05, True)["robot_01"]
    assert sample["sim_time"] == 1.25
    assert sample["wheel_velocity_rad_s"] == [1.0, 2.0]
    assert sample["lidar_ranges_m"] == [1.0, None, 2.0]
    assert sample["encoder_ticks"] == [0, 0]
    lab.handles.clear()
    lab.angles.clear()
    lab.sim.response = []
    assert lab.exchange({}, 0.05, False) == {}


def test_close_unregisters_lua_robot_before_removing_model():
    lab = backend()
    calls = []
    lab.handles["robot_01"] = 10
    lab.angles["robot_01"] = {"previous": None, "total": [0.0, 0.0]}
    lab.sim.callScriptFunction = lambda *args: calls.append(("script", args))
    lab.sim.removeModel = lambda handle: calls.append(("remove", handle))
    lab.close()
    assert calls == [("script", ("unregisterRobot", 1, "robot_01")), ("remove", 10)]
    assert lab.handles == {} and lab.angles == {}


@pytest.mark.parametrize("response", [[], [row()], {}, {"other": row()}])
def test_unexpected_reply_is_not_silently_discarded(response):
    lab = backend()
    lab.handles["robot_01"] = 10
    lab.angles["robot_01"] = {"previous": None, "total": [0.0, 0.0]}
    lab.sim.response = response
    with pytest.raises((TypeError, ValueError)):
        lab.exchange({"robot_01": (0.0, 0.0)}, 0.05, True)


@pytest.mark.asyncio
async def test_server_stays_active_before_and_after_first_client():
    config = {"backend": "coppelia", "coppelia_host": "127.0.0.1", "coppelia_port": 23000,
              "max_participants": 2, "session_grace_s": 0.05, "command_timeout_s": 0.5,
              "simulation_tick_hz": 50, "lidar_hz": 10, "telemetry_hz": 50,
              "max_message_bytes": 4096}
    lab = LabServer(config, ROBOT)
    sim_backend = backend()
    lab.backend = sim_backend

    def spawn(session):
        sim_backend.handles[session.robot_id] = 10
        sim_backend.angles[session.robot_id] = {"previous": None, "total": [0.0, 0.0]}
        sim_backend.sim.response = {session.robot_id: row()}

    def remove(session):
        sim_backend.handles.pop(session.robot_id)
        sim_backend.angles.pop(session.robot_id)
        sim_backend.sim.response = []

    sim_backend.spawn = spawn
    sim_backend.remove = remove
    sim_backend.stop = lambda session: None
    async with serve(lab.handler, "127.0.0.1", 0) as server:
        port = server.sockets[0].getsockname()[1]
        task = asyncio.create_task(lab.tick())
        try:
            await asyncio.sleep(0.08)
            assert not lab.stop_event.is_set()
            async with connect(f"ws://127.0.0.1:{port}") as ws:
                await ws.send(json.dumps({"type": "join", "protocol_version": 1,
                                          "participant_name": "test"}))
                welcome = json.loads(await asyncio.wait_for(ws.recv(), 1))
                telemetry = json.loads(await asyncio.wait_for(ws.recv(), 1))
                assert welcome["type"] == "welcome"
                assert telemetry["type"] == "telemetry"
                assert telemetry["lidar_ranges_m"] == [1.0, None, 2.0]
                await ws.send(json.dumps({"type": "leave"}))
            await asyncio.sleep(0.15)
            assert not lab.sessions.by_token
            assert not lab.stop_event.is_set()
            assert not task.done()
        finally:
            lab.stop_event.set()
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            lab.executor.shutdown(wait=True)
