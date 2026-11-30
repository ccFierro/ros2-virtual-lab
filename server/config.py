from __future__ import annotations

from pathlib import Path
import os
import yaml

ROOT = Path(os.environ.get("VIRTUAL_LAB_RESOURCE_ROOT", Path(__file__).resolve().parents[1]))


def load_yaml(path: Path) -> dict:
    value = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Configuración inválida: {path}")
    return value


def load_config(config_path: Path | None = None, robot_path: Path | None = None) -> tuple[dict, dict]:
    server = load_yaml(config_path or ROOT / "config/server.yaml")
    robot = load_yaml(robot_path or ROOT / "config/robot.yaml")
    if not 1 <= int(server["max_participants"]) <= 10:
        raise ValueError("max_participants debe estar entre 1 y 10")
    if int(robot["lidar_samples"]) < 2 or float(robot["wheel_separation_m"]) <= 0:
        raise ValueError("Parámetros físicos inválidos")
    return server, robot
