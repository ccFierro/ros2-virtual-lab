from __future__ import annotations

from dataclasses import dataclass, field
import secrets
import time

COLORS = ((0.9, 0.1, 0.1), (0.1, 0.5, 0.9), (0.1, 0.8, 0.25), (0.95, 0.65, 0.1),
          (0.6, 0.2, 0.8), (0.1, 0.8, 0.8), (0.9, 0.3, 0.6), (0.5, 0.7, 0.1),
          (0.3, 0.3, 0.9), (0.7, 0.4, 0.2))
SPAWNS = tuple(((-2.0 + (i % 5)), (-0.9 + (i // 5) * 1.8)) for i in range(10))


@dataclass
class Session:
    robot_id: str
    token: str
    name: str
    slot: int
    websocket: object | None = None
    latest_command: tuple[float, float] = (0.0, 0.0)
    last_command: float = field(default_factory=time.monotonic)
    expires_at: float | None = None
    timed_out: bool = False
    sequence: int = 0
    protocol_version: int = 1
    model_config: dict = field(default_factory=dict)
    peer_ip: str | None = None
    connected_at: float | None = None
    last_telemetry_at: float | None = None
    movement_locked: bool = False
    measured_wheel_velocity: list[float] | None = None

    @property
    def connected(self) -> bool:
        return self.websocket is not None


class Sessions:
    def __init__(self, maximum: int, grace: float):
        self.maximum, self.grace = maximum, grace
        self.by_token: dict[str, Session] = {}

    def attach(self, name: str, token: str | None, websocket: object) -> tuple[Session, bool]:
        if token:
            session = self.by_token.get(token)
            if not session or session.name != name or session.connected or (session.expires_at is not None and time.monotonic() >= session.expires_at):
                raise ValueError("Sesión no disponible")
            session.websocket, session.expires_at = websocket, None
            session.latest_command = (0.0, 0.0)
            session.last_command = time.monotonic()
            session.timed_out = False
            session.connected_at = time.monotonic()
            return session, False
        used = {s.slot for s in self.by_token.values()}
        slot = next((i for i in range(self.maximum) if i not in used), None)
        if slot is None:
            raise ValueError("Laboratorio lleno")
        session = Session(f"robot_{slot + 1:02d}", secrets.token_hex(32), name, slot, websocket)
        session.connected_at = time.monotonic()
        self.by_token[session.token] = session
        return session, True

    def detach(self, session: Session) -> None:
        session.websocket = None
        session.connected_at = None
        session.latest_command = (0.0, 0.0)
        session.expires_at = time.monotonic() + self.grace

    def expired(self) -> list[Session]:
        now = time.monotonic()
        old = [s for s in self.by_token.values() if s.expires_at is not None and now >= s.expires_at]
        for s in old:
            del self.by_token[s.token]
        return old
