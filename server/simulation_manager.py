"""Único propietario de la conexión síncrona con CoppeliaSim."""
from __future__ import annotations

import math
from pathlib import Path
import time
import logging

from .session_manager import Session, SPAWNS, COLORS

LOG = logging.getLogger(__name__)


def wheel_speeds(linear: float, angular: float, robot: dict) -> tuple[float, float]:
    radius = float(robot["wheel_diameter_m"]) / 2
    half_track = float(robot["wheel_separation_m"]) / 2
    return (linear - angular * half_track) / radius, (linear + angular * half_track) / radius


def ticks(angle: float, robot: dict) -> int:
    return round(angle * int(robot["encoder_ticks_per_rev"]) / (2 * math.pi))


class MockBackend:
    """Modelo determinista para pruebas del protocolo; no representa física real."""

    def __init__(self, robot: dict):
        self.robot = robot
        self.robots: dict[str, dict] = {}
        self.sim_time = 0.0

    def connect(self):
        return None

    def close(self):
        return None

    def spawn(self, session: Session):
        self.robots[session.robot_id] = {"angles": [0.0, 0.0], "vel": [0.0, 0.0], "slot": session.slot}

    def remove(self, session: Session):
        self.robots.pop(session.robot_id, None)

    def stop(self, session: Session):
        if session.robot_id in self.robots:
            self.robots[session.robot_id]["vel"] = [0.0, 0.0]

    def exchange(self, commands: dict[str, tuple[float, float]], dt: float, lidar: bool) -> dict:
        self.sim_time += dt
        output = {}
        for robot_id, state in self.robots.items():
            vel = list(wheel_speeds(*commands.get(robot_id, (0.0, 0.0)), self.robot))
            state["vel"] = vel
            for i in (0, 1):
                state["angles"][i] += vel[i] * dt
            output[robot_id] = {
                "sim_time": self.sim_time,
                "wheel_position_rad": list(state["angles"]),
                "wheel_velocity_rad_s": vel,
                "encoder_ticks": [ticks(a, self.robot) for a in state["angles"]],
                "lidar_ranges_m": [None] * int(self.robot["lidar_samples"]) if lidar else None,
            }
        return output


class CoppeliaBackend:
    """Llamadas remotas serializadas por el executor de un solo hilo del servidor."""

    def __init__(self, robot: dict, host: str, port: int):
        self.robot, self.host, self.port = robot, host, port
        self.client = self.sim = None
        self.script = None
        self.handles: dict[str, int] = {}
        self.angles: dict[str, dict] = {}

    def connect(self):
        from coppeliasim_zmqremoteapi_client import RemoteAPIClient
        if self.host not in ("127.0.0.1", "localhost", "::1"):
            raise ValueError("ZeroMQ debe conectarse a localhost")
        self.client = RemoteAPIClient(host=self.host, port=self.port)
        self.sim = self.client.require("sim")
        self.script = self.sim.getObject("/lab_controller/script")
        if self.sim.getSimulationState() == self.sim.simulation_stopped:
            self.sim.startSimulation()
            time.sleep(0.2)

    def close(self):
        for handle in list(self.handles.values()):
            self.sim.removeModel(handle)
        self.handles.clear()
        self.angles.clear()

    def spawn(self, session: Session):
        model = Path(__file__).resolve().parents[1] / "simulation/models/virtual_robot.ttm"
        if not model.exists():
            raise FileNotFoundError(f"Genere primero el modelo: {model}")
        handle = self.sim.loadModel(str(model))
        try:
            x, y = SPAWNS[session.slot]
            self.sim.setObjectPosition(handle, [x, y, 0.065])
            self.sim.setObjectAlias(handle, session.robot_id)
            self.sim.setObjectColor(handle, 0, self.sim.colorcomponent_ambient_diffuse, list(COLORS[session.slot]))
            try:
                label = self.sim.generateTextShape(f"{session.robot_id} {session.name}", [1, 1, 1], 0.025, True)
                self.sim.setObjectParent(label, handle, False)
                self.sim.setObjectPosition(label, [0, 0, 0.055], self.sim.handle_parent)
            except Exception as exc:
                LOG.warning("Etiqueta 3D no disponible para %s: %s", session.robot_id, exc)
            self.sim.callScriptFunction("registerRobot", self.script, session.robot_id, handle)
            self.handles[session.robot_id] = handle
            self.angles[session.robot_id] = {"previous": None, "total": [0.0, 0.0]}
        except Exception:
            self.sim.removeModel(handle)
            raise

    def remove(self, session: Session):
        handle = self.handles.pop(session.robot_id, None)
        self.angles.pop(session.robot_id, None)
        if handle is not None:
            self.sim.callScriptFunction("unregisterRobot", self.script, session.robot_id)
            self.sim.removeModel(handle)

    def stop(self, session: Session):
        if session.robot_id in self.handles:
            self.sim.callScriptFunction("stopRobot", self.script, session.robot_id)

    def exchange(self, commands: dict[str, tuple[float, float]], dt: float, lidar: bool) -> dict:
        targets = {name: list(wheel_speeds(*cmd, self.robot)) for name, cmd in commands.items()}
        raw = self.sim.callScriptFunction("exchange", self.script, targets, lidar,
            float(self.robot["lidar_range_max_m"]), int(self.robot["lidar_samples"]))
        # Una tabla Lua vacía se decodifica como [] por la API ZeroMQ.
        if isinstance(raw, list) and not raw:
            raw = {}
        if not isinstance(raw, dict):
            raise TypeError(f"Respuesta exchange inválida: se esperaba un mapa, llegó {type(raw).__name__}")
        if raw.keys() != self.handles.keys():
            raise ValueError(f"Robots en exchange: esperados {sorted(self.handles)}, "
                             f"recibidos {sorted(raw)}")
        output = {}
        for robot_id, data in raw.items():
            measured = data["wheel_position_rad"]
            state = self.angles[robot_id]
            if state["previous"] is not None:
                for i in (0, 1):
                    delta = measured[i] - state["previous"][i]
                    delta = (delta + math.pi) % (2 * math.pi) - math.pi
                    state["total"][i] += delta
            state["previous"] = list(measured)
            angles = list(state["total"])
            output[robot_id] = {
                "sim_time": data["sim_time"],
                "wheel_position_rad": angles,
                "wheel_velocity_rad_s": data["wheel_velocity_rad_s"],
                "encoder_ticks": [ticks(a, self.robot) for a in angles],
                "lidar_ranges_m": [None if x < 0 else x for x in data["lidar_ranges_m"]]
                                  if "lidar_ranges_m" in data else None,
            }
        return output
