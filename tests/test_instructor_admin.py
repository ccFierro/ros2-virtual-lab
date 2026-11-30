"""Operaciones del instructor sobre el servidor, sin una segunda conexión ZeroMQ."""
import asyncio
import json

import pytest
from websockets.asyncio.client import connect
from websockets.asyncio.server import serve

from server.main import LabServer

ROBOT = {"wheel_diameter_m": 0.065, "wheel_separation_m": 0.15,
         "max_linear_m_s": 0.3, "max_angular_rad_s": 2.0,
         "encoder_ticks_per_rev": 4096, "lidar_samples": 3,
         "lidar_range_max_m": 6.0, "lidar_range_min_m": 0.05}
CFG = {"backend": "mock", "max_participants": 2, "session_grace_s": 0.05,
       "command_timeout_s": 0.5, "simulation_tick_hz": 20, "lidar_hz": 5,
       "telemetry_hz": 20, "max_message_bytes": 4096, "host": "127.0.0.1", "port": 0}


@pytest.mark.asyncio
async def test_admin_auth_lock_admission_and_disconnect():
    lab = LabServer(CFG, ROBOT, "private-test-token")
    async with serve(lab.handler, "127.0.0.1", 0) as public, serve(lab.admin_handler, "127.0.0.1", 0) as private:
        public_url = f"ws://127.0.0.1:{public.sockets[0].getsockname()[1]}"
        admin_url = f"ws://127.0.0.1:{private.sockets[0].getsockname()[1]}"
        async with connect(admin_url) as rejected:
            await rejected.send(json.dumps({"token": "wrong"}))
            with pytest.raises(Exception):
                await rejected.recv()
        async with connect(admin_url) as admin:
            await admin.send(json.dumps({"token": "private-test-token"}))
            assert json.loads(await admin.recv())["type"] == "status"

            async with connect(public_url) as client:
                await client.send(json.dumps({"type": "join", "protocol_version": 1, "participant_name": "teacher"}))
                welcome = json.loads(await client.recv())
                assert welcome["type"] == "welcome"
                session = next(iter(lab.sessions.by_token.values()))
                await admin.send(json.dumps({"action": "lock_all"}))
                await asyncio.sleep(.03)
                await client.send(json.dumps({"type": "cmd_vel", "linear_x": .1, "angular_z": 0}))
                await asyncio.sleep(.03)
                assert session.latest_command == (0, 0)
                await admin.send(json.dumps({"action": "unlock_all"}))
                await asyncio.sleep(.03)
                assert session.latest_command == (0, 0)
                await client.send(json.dumps({"type": "cmd_vel", "linear_x": .1, "angular_z": 0}))
                await asyncio.sleep(.03)
                assert session.latest_command[0] > 0
                await admin.send(json.dumps({"action": "lock", "robot_id": session.robot_id}))
                await asyncio.sleep(.03)
                await client.send(json.dumps({"type": "cmd_vel", "linear_x": .1, "angular_z": 0}))
                await asyncio.sleep(.03)
                assert session.movement_locked and session.latest_command == (0, 0)
                await admin.send(json.dumps({"action": "unlock", "robot_id": session.robot_id}))
                await asyncio.sleep(.03)
                assert not session.movement_locked and session.latest_command == (0, 0)
                await admin.send(json.dumps({"action": "disconnect", "robot_id": session.robot_id}))
                await asyncio.sleep(.03)
                assert not session.connected
                assert session.token not in lab.sessions.by_token

            await admin.send(json.dumps({"action": "admission", "enabled": False}))
            await asyncio.sleep(.03)
            async with connect(public_url) as client:
                await client.send(json.dumps({"type": "join", "protocol_version": 1, "participant_name": "newcomer"}))
                answer = json.loads(await client.recv())
                assert answer["code"] == "admission_closed"
    lab.executor.shutdown(wait=True)
