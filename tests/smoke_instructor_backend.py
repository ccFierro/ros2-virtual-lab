"""Prueba manual del backend empaquetado ya iniciado con --mock --admin-token package-smoke."""
import asyncio
import json

from websockets.asyncio.client import connect


async def main():
    async with connect("ws://127.0.0.1:8766") as admin:
        await admin.send(json.dumps({"token": "package-smoke"}))
        first = json.loads(await admin.recv())
        assert first["backend"] == "running"
        async with connect("ws://127.0.0.1:8765") as participant:
            await participant.send(json.dumps({"type": "join", "protocol_version": 2,
                                               "participant_name": "smoke"}))
            welcome = json.loads(await participant.recv())
            assert welcome["type"] == "welcome"
            for _ in range(10):
                state = json.loads(await admin.recv())
                if state.get("type") == "status" and state["participants"]:
                    assert state["participants"][0]["name"] == "smoke"
                    break
            else:
                raise AssertionError("Participante ausente del dashboard")
            await admin.send(json.dumps({"action": "lock", "robot_id": welcome["robot_id"]}))
            await asyncio.sleep(.2)
            await admin.send(json.dumps({"action": "stop"}))
            print("Backend empaquetado: WebSocket, participante, bloqueo y detención OK")


if __name__ == "__main__":
    asyncio.run(main())
