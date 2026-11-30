from __future__ import annotations

import argparse
import asyncio
from concurrent.futures import ThreadPoolExecutor
import logging
import signal
import time

from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

from .config import load_config
from .protocol import ProtocolError, decode, encode, join_request, velocity, wheel_velocity
from .session_manager import Sessions, COLORS, SPAWNS
from .simulation_manager import MockBackend, CoppeliaBackend

LOG = logging.getLogger("virtual_lab")


class LabServer:
    def __init__(self, config: dict, robot: dict):
        self.cfg, self.robot = config, robot
        self.sessions = Sessions(int(config["max_participants"]), float(config["session_grace_s"]))
        self.backend = MockBackend(robot) if config["backend"] == "mock" else CoppeliaBackend(
            robot, config["coppelia_host"], int(config["coppelia_port"]))
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="coppelia")
        self.lock = asyncio.Lock()
        self.stop_event = asyncio.Event()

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
                session, created = self.sessions.attach(name, token, ws)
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
                            session.latest_command, session.last_command = cmd, time.monotonic()
                            session.timed_out = False
                    elif kind == "wheel_cmd" and session.protocol_version == 2:
                        cmd = wheel_velocity(msg, self.robot)
                        async with self.lock:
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
                    recipients = [(s, data[s.robot_id]) for s in self.sessions.by_token.values()
                                  if index % telemetry_every == 0 and s.connected and s.robot_id in data]
                for session, sample in recipients:
                    session.sequence += 1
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
                    except ConnectionClosed:
                        pass
            except Exception:
                LOG.exception("Error de simulación; se detiene el servidor")
                self.stop_event.set()
            index += 1
            await asyncio.sleep(max(0, period - (time.monotonic() - started)))

    async def run(self):
        await self.sim_call("connect")
        try:
            async with serve(self.handler, self.cfg["host"], int(self.cfg["port"]),
                             max_size=int(self.cfg["max_message_bytes"]), max_queue=1):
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
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cfg, robot = load_config()
    if args.mock:
        cfg["backend"] = "mock"
    server = LabServer(cfg, robot)
    try:
        asyncio.run(server.run())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
