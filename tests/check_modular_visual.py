"""Prueba manual de la personalización visual sobre CoppeliaSim real."""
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
    sim = RemoteAPIClient(host="127.0.0.1", port=23000).require("sim")
    if sim.getSimulationState() != sim.simulation_stopped:
        sim.stopSimulation()
        time.sleep(0.2)
    sim.loadScene(str(ROOT / "simulation/scenes/virtual_lab.ttt"))
    backend = CoppeliaBackend(robot_config(), "127.0.0.1", 23000)
    configs = [
        {"name": "rojo", "color_rgba": [0.9, 0.1, 0.1, 1.0],
         "chassis_shape": "circular", "chassis_diameter_m": 0.22,
         "lidar_xyz_m": [0.02, 0, 0.13]},
        {"name": "verde", "color_rgba": [0.1, 0.8, 0.2, 1.0],
         "chassis_shape": "rectangular", "chassis_length_m": 0.24,
         "chassis_width_m": 0.17, "lidar_xyz_m": [-0.02, 0, 0.13]},
    ]
    sessions = [Session(f"robot_{i+1:02d}", str(i), f"docente{i}", i,
                        protocol_version=2, model_config=config)
                for i, config in enumerate(configs)]
    try:
        backend.connect()
        for session in sessions:
            backend.spawn(session)
            visual = sim.getObject(f"/{session.robot_id}/chassis_visual")
            assert visual >= 0
            size, _ = sim.getShapeBB(visual)
            expected_size = ([session.model_config["chassis_diameter_m"]] * 2 + [0.04]
                             if session.slot == 0 else
                             [session.model_config["chassis_length_m"],
                              session.model_config["chassis_width_m"], 0.04])
            assert all(abs(actual - expected) < 1e-3 for actual, expected
                       in zip(size, expected_size)), (size, expected_size)
            found, color = sim.getShapeColor(visual, None, sim.colorcomponent_ambient_diffuse)
            assert found == 1 and all(abs(actual - expected) < 1e-3
                                      for actual, expected in zip(color, session.model_config["color_rgba"][:3]))
            laser = sim.getObject(f"/{session.robot_id}/laser_ray")
            position = sim.getObjectPosition(laser, backend.handles[session.robot_id])
            assert all(abs(actual - expected) < 1e-3 for actual, expected
                       in zip(position, session.model_config["lidar_xyz_m"]))
        reading = backend.exchange({session.robot_id: {"wheel_rad_s": (0.0, 0.0)}
                                    for session in sessions}, 0.05, False)
        assert set(reading) == {session.robot_id for session in sessions}
        print("CoppeliaSim: dos formas visuales y posiciones LiDAR personalizadas OK")
    finally:
        backend.close()
        sim.stopSimulation()


if __name__ == "__main__":
    main()
