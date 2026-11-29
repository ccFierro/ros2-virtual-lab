"""Prueba real de integración. Requiere CoppeliaSim y los binarios generados.

Ejecutar con: python tests/check_coppelia.py
"""
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from coppeliasim_zmqremoteapi_client import RemoteAPIClient
from server.session_manager import Session
from server.simulation_manager import CoppeliaBackend
from simulation.generate_scene import robot_config


def main():
    scene = ROOT / 'simulation/scenes/virtual_lab.ttt'
    model = ROOT / 'simulation/models/virtual_robot.ttm'
    if not scene.exists() or not model.exists():
        raise FileNotFoundError('Ejecute primero scripts/generate_scene.ps1')
    client = RemoteAPIClient(host='127.0.0.1', port=23000)
    sim = client.require('sim')
    if sim.getSimulationState() != sim.simulation_stopped:
        sim.stopSimulation()
        time.sleep(.2)
    sim.loadScene(str(scene))
    sim.setStepping(True)
    backend = CoppeliaBackend(robot_config(), '127.0.0.1', 23000)
    first = Session('robot_01', 'a', 'alpha', 0)
    second = Session('robot_02', 'b', 'beta', 1)
    try:
        backend.connect()
        backend.spawn(first)
        backend.spawn(second)
        sim.step()
        before = backend.exchange({first.robot_id: (0, 0), second.robot_id: (0, 0)}, .05, True)
        start_x = sim.getObjectPosition(backend.handles[first.robot_id])[0]
        for _ in range(10):
            sim.step()
            after = backend.exchange({first.robot_id: (.1, 0), second.robot_id: (0, 0)}, .05, False)
        assert len(before[first.robot_id]['lidar_ranges_m']) == 360
        returns = sum(value is not None for value in before[first.robot_id]['lidar_ranges_m'])
        assert returns > 0
        distances = [value for value in before[first.robot_id]['lidar_ranges_m'] if value is not None]
        assert min(distances) >= .05
        assert max(distances) <= 6.0
        assert max(distances) - min(distances) > 1.0
        assert after[first.robot_id]['encoder_ticks'] != before[first.robot_id]['encoder_ticks']
        assert max(abs(v) for v in after[second.robot_id]['encoder_ticks']) < 100
        assert sim.getObjectPosition(backend.handles[first.robot_id])[0] > start_x
        # Acercar el primer robot al muro este para verificar respuesta física.
        backend.stop(first)
        sim.setObjectPosition(backend.handles[first.robot_id], [2.4, 0, .065])
        for _ in range(60):
            sim.step()
            backend.exchange({first.robot_id: (.2, 0), second.robot_id: (0, 0)}, .05, False)
        wall_x = sim.getObjectPosition(backend.handles[first.robot_id])[0]
        assert wall_x < 2.75, f'El robot atravesó el muro: x={wall_x:.3f}'
        backend.stop(first)
        assert sim.getJointTargetVelocity(sim.getObject('/robot_01/left_joint')) == 0
        assert sim.getJointTargetVelocity(sim.getObject('/robot_01/right_joint')) == 0
        print(f'Integración CoppeliaSim: 2 robots, encoders independientes y 360 rayos '
              f'({returns} retornos, {min(distances):.2f}–{max(distances):.2f} m); '
              f'colisión muro x={wall_x:.2f} m OK')
    finally:
        for session in (first, second):
            backend.stop(session)
        backend.close()
        sim.stopSimulation()
        sim.setStepping(False)


if __name__ == '__main__':
    main()
