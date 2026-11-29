"""Mide una lectura LiDAR de 10 robots en CoppeliaSim real."""
from pathlib import Path
import argparse
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from coppeliasim_zmqremoteapi_client import RemoteAPIClient
from server.session_manager import Session
from server.simulation_manager import CoppeliaBackend
from simulation.generate_scene import robot_config


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--count', type=int, default=10)
    count = parser.parse_args().count
    if not 1 <= count <= 10:
        parser.error('--count debe estar entre 1 y 10')
    sim = RemoteAPIClient(host='127.0.0.1', port=23000).require('sim')
    if sim.getSimulationState() != sim.simulation_stopped:
        sim.stopSimulation()
        time.sleep(.2)
    sim.loadScene(str(ROOT / 'simulation/scenes/virtual_lab.ttt'))
    sim.setStepping(True)
    backend = CoppeliaBackend(robot_config(), '127.0.0.1', 23000)
    sessions = [Session(f'robot_{i+1:02d}', str(i), f'user{i}', i) for i in range(count)]
    try:
        backend.connect()
        for session in sessions:
            backend.spawn(session)
        sim.step()
        started = time.perf_counter()
        readings = backend.exchange({s.robot_id: (0, 0) for s in sessions}, .05, True)
        latency = time.perf_counter() - started
        assert len(readings) == count
        assert all(len(row['lidar_ranges_m']) == 360 for row in readings.values())
        print(f'{count} robots reales: lectura LiDAR 360 muestras en {latency:.3f} s')
    finally:
        for session in sessions:
            backend.stop(session)
        backend.close()
        sim.stopSimulation()
        sim.setStepping(False)


if __name__ == '__main__':
    main()
