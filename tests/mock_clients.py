"""Ejecutar sin ROS: python tests/mock_clients.py --host IP --count 10"""
import argparse
import asyncio
import json
import time

from websockets import connect


async def participant(uri, index, duration):
    async with connect(uri, max_size=2_000_000) as ws:
        await ws.send(json.dumps({'type': 'join', 'protocol_version': 1,
                                  'participant_name': f'mock{index:02d}'}))
        welcome = json.loads(await ws.recv())
        if welcome.get('type') != 'welcome':
            raise RuntimeError(welcome)
        count, start = 0, time.monotonic()
        try:
            while time.monotonic() - start < duration:
                await ws.send(json.dumps({'type': 'cmd_vel', 'linear_x': 0.1, 'angular_z': 0.0}))
                while True:
                    msg = json.loads(await asyncio.wait_for(ws.recv(), 2))
                    if msg.get('type') == 'telemetry':
                        count += 1
                        break
        finally:
            await ws.send(json.dumps({'type': 'cmd_vel', 'linear_x': 0, 'angular_z': 0}))
            await ws.send(json.dumps({'type': 'leave'}))
        return welcome['robot_id'], count / max(0.001, time.monotonic() - start)


async def main(args):
    results = await asyncio.gather(*(participant(f'ws://{args.host}:{args.port}', i, args.duration)
                                     for i in range(args.count)))
    for robot_id, hz in results:
        print(f'{robot_id}: {hz:.1f} telemetrías/s')
    assert len({id for id, _ in results}) == args.count


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--count', type=int, default=2)
    parser.add_argument('--duration', type=float, default=5.0)
    asyncio.run(main(parser.parse_args()))
