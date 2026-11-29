"""Protocolo JSON v1. No se acepta identidad de robot en comandos."""
from __future__ import annotations

import json
import math
import re

VERSION = 1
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
