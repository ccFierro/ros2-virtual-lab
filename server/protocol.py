"""Protocolo JSON v1. No se acepta identidad de robot en comandos."""
from __future__ import annotations

import json
import math
import re

VERSION = 1
MODULAR_VERSION = 2
NAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,24}$")


class ProtocolError(ValueError):
    def __init__(self, code: str, detail: str):
        super().__init__(detail)
        self.code = code


def decode(raw: str | bytes, limit: int = 4096) -> dict:
    if isinstance(raw, bytes):
        raise ProtocolError("invalid_type", "Solo se aceptan mensajes de texto UTF-8")
    if len(raw.encode("utf-8")) > limit:
        raise ProtocolError("too_large", "Mensaje demasiado grande")
    try:
        msg = json.loads(raw, parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
    except (ValueError, json.JSONDecodeError):
        raise ProtocolError("invalid_json", "JSON inválido") from None
    if not isinstance(msg, dict) or not isinstance(msg.get("type"), str):
        raise ProtocolError("invalid_type", "Se requiere un objeto con type")
    return msg


def join(msg: dict) -> tuple[str, str | None]:
    if msg.get("type") != "join" or type(msg.get("protocol_version")) is not int or msg["protocol_version"] != VERSION:
        raise ProtocolError("version", "Se requiere join con protocol_version=1")
    name = msg.get("participant_name")
    if not isinstance(name, str) or not NAME_RE.fullmatch(name):
        raise ProtocolError("name", "participant_name: 1-24 letras, números, _ o -")
    token = msg.get("session_token")
    if token is not None and (not isinstance(token, str) or len(token) != 64 or not re.fullmatch(r"[0-9a-f]{64}", token)):
        raise ProtocolError("token", "session_token inválido")
    return name, token


def join_request(msg: dict) -> tuple[str, str | None, int, dict]:
    """Acepta V0.1 sin cambios y el ingreso modular V2."""
    version = msg.get("protocol_version")
    if type(version) is not int or version not in (VERSION, MODULAR_VERSION):
        raise ProtocolError("version", "Se requiere protocol_version=1 o 2")
    name, token = join({**msg, "protocol_version": VERSION})
    if version == VERSION:
        if "robot_config" in msg:
            raise ProtocolError("config", "robot_config requiere protocolo 2")
        return name, token, version, {}
    return name, token, version, robot_visual_config(msg.get("robot_config", {}))


def robot_visual_config(raw: dict) -> dict:
    if not isinstance(raw, dict):
        raise ProtocolError("config", "robot_config debe ser un objeto")
    allowed = {"name", "color_rgba", "chassis_shape", "chassis_diameter_m",
               "chassis_length_m", "chassis_width_m", "chassis_height_m", "lidar_xyz_m"}
    if set(raw) - allowed:
        raise ProtocolError("config", f"Parámetros no permitidos: {sorted(set(raw) - allowed)}")
    config = {}
    if "name" in raw:
        value = raw["name"]
        if not isinstance(value, str) or not NAME_RE.fullmatch(value):
            raise ProtocolError("config", "name debe tener 1-24 letras, números, _ o -")
        config["name"] = value
    if "chassis_shape" in raw:
        if raw["chassis_shape"] not in ("circular", "rectangular"):
            raise ProtocolError("config", "chassis_shape debe ser circular o rectangular")
        config["chassis_shape"] = raw["chassis_shape"]
    bounds = {"chassis_diameter_m": (0.12, 0.28), "chassis_length_m": (0.12, 0.28),
              "chassis_width_m": (0.12, 0.24), "chassis_height_m": (0.025, 0.09)}
    for key, (low, high) in bounds.items():
        if key in raw:
            value = raw[key]
            if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
                raise ProtocolError("config", f"{key} fuera de [{low}, {high}]")
            config[key] = float(value)
    for key, length, limits in (("color_rgba", 4, [(0, 1)] * 4),
                                ("lidar_xyz_m", 3, [(-0.08, 0.08), (-0.08, 0.08), (0.07, 0.18)])):
        if key in raw:
            value = raw[key]
            if not isinstance(value, list) or len(value) != length or any(
                type(x) not in (int, float) or not math.isfinite(x) or not lo <= x <= hi
                for x, (lo, hi) in zip(value, limits)
            ):
                raise ProtocolError("config", f"{key} inválido")
            config[key] = [float(x) for x in value]
    return config


def wheel_velocity(msg: dict, robot: dict) -> tuple[float, float]:
    if msg.get("type") != "wheel_cmd":
        raise ProtocolError("invalid_type", "Se requiere wheel_cmd")
    maximum = float(robot.get("max_wheel_rad_s", 15.0))
    values = []
    for key in ("left_rad_s", "right_rad_s"):
        value = msg.get(key)
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ProtocolError("invalid_value", f"{key} debe ser finito")
        values.append(max(-maximum, min(maximum, float(value))))
    return tuple(values)


def velocity(msg: dict, robot: dict) -> tuple[float, float]:
    if msg.get("type") != "cmd_vel":
        raise ProtocolError("invalid_type", "Se requiere cmd_vel")
    values = []
    for key, maximum in (("linear_x", robot["max_linear_m_s"]), ("angular_z", robot["max_angular_rad_s"])):
        value = msg.get(key)
        if type(value) not in (float, int) or not math.isfinite(value):
            raise ProtocolError("invalid_value", f"{key} debe ser finito")
        values.append(max(-float(maximum), min(float(maximum), float(value))))
    return tuple(values)


def encode(msg: dict) -> str:
    return json.dumps(msg, allow_nan=False, separators=(",", ":"))
