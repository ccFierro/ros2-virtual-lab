from __future__ import annotations

import argparse
import asyncio
import json
from contextlib import asynccontextmanager
from concurrent.futures import ThreadPoolExecutor
import logging
import time
from pathlib import Path
import secrets

from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

from .config import load_config
from .protocol import ProtocolError, decode, encode, join_request, velocity, wheel_velocity
from .session_manager import Sessions, COLORS, SPAWNS
from .simulation_manager import MockBackend, CoppeliaBackend

LOG = logging.getLogger("virtual_lab")


@asynccontextmanager
async def _no_admin():
    yield


class LabServer:
    def __init__(self, config: dict, robot: dict, admin_token: str | None = None, admin_port: int = 8766):
        self.cfg, self.robot = config, robot
        self.sessions = Sessions(int(config["max_participants"]), float(config["session_grace_s"]))
        self.backend = MockBackend(robot) if config["backend"] == "mock" else CoppeliaBackend(
            robot, config["coppelia_host"], int(config["coppelia_port"]))
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="coppelia")
        self.lock = asyncio.Lock()
        self.stop_event = asyncio.Event()
        self.admin_token, self.admin_port = admin_token, admin_port
        self.movement_locked = False
        self.accepting_connections = True
        self.started_at = time.monotonic()
        self.poses: dict = {}
        self.last_sim_time: float | None = None
        self.last_sim_wall: float | None = None
        self.real_time_factor: float | None = None
        self.telemetry_hz_actual: float | None = None
        self.lidar_hz_actual: float | None = None
        self.last_telemetry_wall: float | None = None
        self.last_lidar_wall: float | None = None

    async def sim_call(self, method: str, *args):
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(self.executor, lambda: getattr(self.backend, method)(*args))

    async def send_error(self, ws, code: str, detail: str):
        await ws.send(encode({"type": "error", "code": code, "detail": detail}))

    async def handler(self, ws):
        session = None
        try:
            raw = await asyncio.wait_for(ws.recv(), timeout=5)
            name, token, version, model = join_request(decode(raw, int(self.cfg["max_message_bytes"])))
            async with self.lock:
                if not self.accepting_connections and not token:
                    raise ProtocolError("admission_closed", "Nuevas conexiones bloqueadas")
                session, created = self.sessions.attach(name, token, ws)
                peer = ws.remote_address
                session.peer_ip = peer[0] if peer else None
                try:
                    if created:
                        session.protocol_version, session.model_config = version, model
                        await self.sim_call("spawn", session)
                    elif session.protocol_version != version or session.model_config != model:
                        raise ProtocolError("session", "La versión o configuración de la sesión cambió")
                    await ws.send(encode({"type": "welcome", "protocol_version": version,
                        "robot_id": session.robot_id, "session_token": session.token,
                        "color_rgb": COLORS[session.slot], "spawn_xy_m": SPAWNS[session.slot],
                        "resumed": not created}))
                except Exception:
                    if created:
                        self.sessions.by_token.pop(session.token, None)
                    else:
                        self.sessions.detach(session)
                    session = None
                    raise
            LOG.info("Conectado %s (%s); activos=%d", name, session.robot_id,
                     sum(s.connected for s in self.sessions.by_token.values()))
            async for raw in ws:
                try:
                    msg = decode(raw, int(self.cfg["max_message_bytes"]))
                    kind = msg["type"]
                    if kind == "cmd_vel" and session.protocol_version == 1:
                        cmd = velocity(msg, self.robot)
                        async with self.lock:
                            if not (self.movement_locked or session.movement_locked):
                                session.latest_command, session.last_command = cmd, time.monotonic()
                                session.timed_out = False
                    elif kind == "wheel_cmd" and session.protocol_version == 2:
                        cmd = wheel_velocity(msg, self.robot)
                        async with self.lock:
                            if not (self.movement_locked or session.movement_locked):
                                session.latest_command, session.last_command = cmd, time.monotonic()
                                session.timed_out = False
                    elif kind == "heartbeat":
                        await ws.send(encode({"type": "heartbeat", "sim_time": getattr(self.backend, "sim_time", None)}))
                    elif kind == "leave":
                        break
                    else:
                        raise ProtocolError("invalid_type", f"Mensaje no permitido: {kind}")
                except ProtocolError as exc:
                    await self.send_error(ws, exc.code, str(exc))
        except (ProtocolError, ValueError, asyncio.TimeoutError) as exc:
            try:
                await self.send_error(ws, getattr(exc, "code", "join_failed"), str(exc))
            except ConnectionClosed:
                pass
        except ConnectionClosed:
            pass
        except Exception:
            LOG.exception("Error de conexión")
            try:
                await self.send_error(ws, "server_error", "Error interno")
            except ConnectionClosed:
                pass
        finally:
            if session is not None:
                async with self.lock:
                    session.latest_command = (0.0, 0.0)
                    try:
                        await self.sim_call("stop", session)
                    except Exception:
                        LOG.exception("No se pudo detener %s", session.robot_id)
                    self.sessions.detach(session)
                LOG.info("Desconectado %s", session.robot_id)
            await ws.close()

    async def tick(self):
        period = 1 / float(self.cfg["simulation_tick_hz"])
        lidar_every = max(1, round(float(self.cfg["simulation_tick_hz"]) / float(self.cfg["lidar_hz"])))
        telemetry_every = max(1, round(float(self.cfg["simulation_tick_hz"]) / float(self.cfg["telemetry_hz"])))
        index = 0
        while not self.stop_event.is_set():
            started = time.monotonic()
            try:
                async with self.lock:
                    now = time.monotonic()
                    for s in self.sessions.by_token.values():
                        if s.connected and now - s.last_command > float(self.cfg["command_timeout_s"]):
                            if not s.timed_out:
                                LOG.warning("Watchdog: %s detenido", s.robot_id)
                            s.latest_command, s.timed_out = (0.0, 0.0), True
                    for s in self.sessions.expired():
                        await self.sim_call("remove", s)
                    commands = {s.robot_id: ({"wheel_rad_s": s.latest_command}
                                if s.protocol_version == 2 else s.latest_command)
                                for s in self.sessions.by_token.values()}
                    data = await self.sim_call("exchange", commands, period, index % lidar_every == 0)
                    if index % max(1, round(float(self.cfg["simulation_tick_hz"]) / 5)) == 0:
                        self.poses = await self.sim_call("poses")
                        sampled_sim_time = await self.sim_call("simulation_time")
                    else:
                        sampled_sim_time = None
                    recipients = [(s, data[s.robot_id]) for s in self.sessions.by_token.values()
                                  if index % telemetry_every == 0 and s.connected and s.robot_id in data]
                    sample_time = sampled_sim_time
                    if sample_time is not None:
                        if self.last_sim_time is not None and self.last_sim_wall is not None:
                            elapsed = time.monotonic() - self.last_sim_wall
                            if elapsed > 0:
                                self.real_time_factor = max(0.0, (sample_time - self.last_sim_time) / elapsed)
                        self.last_sim_time, self.last_sim_wall = sample_time, time.monotonic()
                for session, sample in recipients:
                    session.sequence += 1
                    if isinstance(sample.get("wheel_velocity_rad_s"), list):
                        session.measured_wheel_velocity = sample["wheel_velocity_rad_s"]
                    message = {"type": "telemetry", "sequence": session.sequence, **sample}
                    if sample.get("lidar_ranges_m") is not None:
                        message["lidar"] = {"angle_min_rad": -3.141592653589793,
                            "angle_increment_rad": 2 * 3.141592653589793 / int(self.robot["lidar_samples"]),
                            "range_min_m": self.robot["lidar_range_min_m"],
                            "range_max_m": self.robot["lidar_range_max_m"],
                            "scan_time_s": 1 / float(self.cfg["lidar_hz"]),
                            "sample_count": self.robot["lidar_samples"]}
                    try:
                        await session.websocket.send(encode(message))
                        session.last_telemetry_at = time.monotonic()
                        if recipients and session is recipients[0][0] and self.last_telemetry_wall is not None:
                            delta = session.last_telemetry_at - self.last_telemetry_wall
                            if delta > 0:
                                self.telemetry_hz_actual = 1 / delta
                        if recipients and session is recipients[0][0]:
                            self.last_telemetry_wall = session.last_telemetry_at
                        if recipients and session is recipients[0][0] and sample.get("lidar_ranges_m") is not None:
                            if self.last_lidar_wall is not None:
                                delta = session.last_telemetry_at - self.last_lidar_wall
                                if delta > 0:
                                    self.lidar_hz_actual = 1 / delta
                            self.last_lidar_wall = session.last_telemetry_at
                    except ConnectionClosed:
                        pass
            except Exception:
                LOG.exception("Error de simulación; se detiene el servidor")
                self.stop_event.set()
            index += 1
            await asyncio.sleep(max(0, period - (time.monotonic() - started)))

    def status(self):
        now = time.monotonic()
        return {"type": "status", "backend": "running", "websocket": "listening",
            "coppelia": self.cfg["backend"] == "coppelia", "participants": [
                {"id": s.robot_id, "name": s.name, "ip": s.peer_ip,
                 "connected": s.connected, "connected_s": round(now - s.connected_at, 1) if s.connected_at else None,
                 "last_telemetry_s": round(now - s.last_telemetry_at, 1) if s.last_telemetry_at else None,
                 "watchdog": s.timed_out, "locked": s.movement_locked,
                 "color": s.model_config.get("color_rgba", list(COLORS[s.slot])),
                 "shape": s.model_config.get("chassis_shape", "circular"),
                 "pose": self.poses.get(s.robot_id),
                 "velocity_rad_s": s.measured_wheel_velocity}
                for s in self.sessions.by_token.values()],
            "capacity": self.cfg["max_participants"], "host": self.cfg["host"],
            "port": self.cfg["port"], "uptime_s": round(now - self.started_at, 1),
            "sim_time_s": self.last_sim_time, "real_time_factor": self.real_time_factor,
            "telemetry_hz": self.telemetry_hz_actual, "lidar_hz": self.lidar_hz_actual,
            "movement_locked": self.movement_locked, "accepting_connections": self.accepting_connections}

    async def admin_handler(self, ws):
        try:
            auth = json.loads(await asyncio.wait_for(ws.recv(), 3))
            if not isinstance(auth, dict) or not secrets.compare_digest(str(auth.get("token", "")), self.admin_token):
                await ws.close(code=1008, reason="Autenticación fallida")
                return
            async def publish():
                while True:
                    await ws.send(json.dumps(self.status(), allow_nan=False))
                    await asyncio.sleep(0.2)
            publisher = asyncio.create_task(publish())
            try:
                async for raw in ws:
                    if len(raw) > 2048:
                        await ws.close(code=1009)
                        break
                    request = json.loads(raw)
                    action = request.get("action") if isinstance(request, dict) else None
                    robot_id = request.get("robot_id") if isinstance(request, dict) else None
                    if action not in {"lock_all", "unlock_all", "admission", "lock", "unlock", "disconnect", "stop"}:
                        await ws.send(json.dumps({"type": "error", "message": "Operación administrativa inválida"}))
                        continue
                    async with self.lock:
                        session = next((s for s in self.sessions.by_token.values() if s.robot_id == robot_id), None)
                        if action in {"lock", "unlock", "disconnect"} and session is None:
                            await ws.send(json.dumps({"type": "error", "message": "Participante no encontrado"}))
                            continue
                        if action in {"lock_all", "unlock_all"}:
                            self.movement_locked = action == "lock_all"
                            for s in self.sessions.by_token.values():
                                s.latest_command = (0.0, 0.0)
                                await self.sim_call("stop", s)
                        elif action == "admission":
                            self.accepting_connections = bool(request.get("enabled"))
                        elif action in {"lock", "unlock"}:
                            session.movement_locked = action == "lock"
                            session.latest_command = (0.0, 0.0)
                            await self.sim_call("stop", session)
                        elif action == "disconnect":
                            if session.websocket:
                                await session.websocket.close(code=1001, reason="Desconectado por instructor")
                            await self.sim_call("remove", session)
                            self.sessions.by_token.pop(session.token, None)
                        elif action == "stop":
                            self.movement_locked = True
                            for s in self.sessions.by_token.values():
                                s.latest_command = (0.0, 0.0)
                                await self.sim_call("stop", s)
                                if s.websocket:
                                    await s.websocket.close(code=1001, reason="Laboratorio detenido")
                            self.stop_event.set()
                    LOG.info("Administración: %s %s", action, robot_id or "")
                    await ws.send(json.dumps({"type": "ack", "action": action}))
            finally:
                publisher.cancel()
                await asyncio.gather(publisher, return_exceptions=True)
        except (ConnectionClosed, asyncio.TimeoutError):
            pass
        except Exception:
            LOG.exception("Error en canal administrativo")

    async def run(self):
        await self.sim_call("connect")
        try:
            async with serve(self.handler, self.cfg["host"], int(self.cfg["port"]),
                             max_size=int(self.cfg["max_message_bytes"]), max_queue=1):
              async with serve(self.admin_handler, "127.0.0.1", self.admin_port,
                               max_size=2048) if self.admin_token else _no_admin():
                task = asyncio.create_task(self.tick())
                LOG.info("WebSocket en %s:%s; backend=%s", self.cfg["host"], self.cfg["port"], self.cfg["backend"])
                await self.stop_event.wait()
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
        finally:
            await self.sim_call("close")
            self.executor.shutdown(wait=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mock", action="store_true", help="Backend de pruebas sin CoppeliaSim")
    parser.add_argument("--admin-token", default=None)
    parser.add_argument("--admin-port", type=int, default=8766)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--robot-config", type=Path)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cfg, robot = load_config(args.config, args.robot_config)
    if args.mock:
        cfg["backend"] = "mock"
    server = LabServer(cfg, robot, args.admin_token, args.admin_port)
    try:
        asyncio.run(server.run())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
