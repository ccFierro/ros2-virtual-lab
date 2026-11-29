import asyncio
import json

import pytest
from websockets.asyncio.server import serve
from websockets.asyncio.client import connect

from server.main import LabServer


@pytest.mark.asyncio
async def test_two_clients_reconnect_watchdog():
    config = {'backend': 'mock', 'max_participants': 2, 'session_grace_s': 1.0,
              'command_timeout_s': 0.1, 'simulation_tick_hz': 20,
              'lidar_hz': 5, 'telemetry_hz': 20, 'max_message_bytes': 4096}
    robot = {'wheel_diameter_m': .065, 'wheel_separation_m': .15,
             'max_linear_m_s': .3, 'max_angular_rad_s': 2.,
             'encoder_ticks_per_rev': 4096, 'lidar_samples': 360,
             'lidar_range_min_m': .05, 'lidar_range_max_m': 6.}
    lab = LabServer(config, robot)
    async with serve(lab.handler, '127.0.0.1', 0) as server:
        port = server.sockets[0].getsockname()[1]
        task = asyncio.create_task(lab.tick())
        try:
            async with connect(f'ws://127.0.0.1:{port}') as a, connect(f'ws://127.0.0.1:{port}') as b:
                for ws, name in ((a, 'alice'), (b, 'bob')):
                    await ws.send(json.dumps({'type': 'join', 'protocol_version': 1,
                                              'participant_name': name}))
                wa, wb = json.loads(await a.recv()), json.loads(await b.recv())
                assert wa['robot_id'] != wb['robot_id']
                await a.send(json.dumps({'type': 'cmd_vel', 'linear_x': .2, 'angular_z': 0}))
                await asyncio.sleep(.08)
                assert lab.backend.robots[wa['robot_id']]['angles'][0] > 0
                assert lab.backend.robots[wb['robot_id']]['angles'][0] == 0
                await asyncio.sleep(.15)
                assert lab.sessions.by_token[wa['session_token']].timed_out
            await asyncio.sleep(.03)
            assert lab.backend.robots[wa['robot_id']]['vel'] == [0, 0]
            async with connect(f'ws://127.0.0.1:{port}') as a2:
                await a2.send(json.dumps({'type': 'join', 'protocol_version': 1,
                                           'participant_name': 'alice',
                                           'session_token': wa['session_token']}))
                resumed = json.loads(await a2.recv())
                assert resumed['robot_id'] == wa['robot_id'] and resumed['resumed']
        finally:
            lab.stop_event.set()
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            lab.executor.shutdown(wait=True)
