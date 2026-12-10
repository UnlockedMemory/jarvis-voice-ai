"""Jarvis Voice AI — Shared Windows Server (Desktop Web App + Android WebSocket/REST)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import platform
import time
import uuid
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from ai_brain import JarvisAiBrain
import command_engine

PIN_CODE = os.environ.get("JARVIS_PIN", "1234").strip()
PORT = int(os.environ.get("JARVIS_PORT", "8787"))

app = FastAPI(title="Jarvis Voice AI Server")
brain = JarvisAiBrain()
DESKTOP_HTML = (Path(__file__).parent / "desktop_ui.html").read_text(encoding="utf-8")


class Hub:
    def __init__(self) -> None:
        self.clients: set[WebSocket] = set()
        self.history: list[dict[str, Any]] = []

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.clients.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self.clients.discard(ws)

    async def broadcast(self, payload: dict[str, Any]) -> None:
        raw = json.dumps(payload, ensure_ascii=False)
        dead: list[WebSocket] = []
        for ws in list(self.clients):
            try:
                await ws.send_text(raw)
            except Exception:  # noqa: BLE001
                dead.append(ws)
        for ws in dead:
            self.clients.discard(ws)

    async def add_entry(self, entry: dict[str, Any]) -> dict[str, Any]:
        entry.setdefault("id", str(uuid.uuid4()))
        entry.setdefault("timestamp", int(time.time() * 1000))
        self.history.append(entry)
        if len(self.history) > 100:
            self.history = self.history[-100:]
        await self.broadcast({"type": "entry", "entry": entry})
        return entry


hub = Hub()


def _check_pin(pin: str | None) -> None:
    if PIN_CODE and (pin or "").strip() != PIN_CODE:
        raise HTTPException(status_code=401, detail="Неверный PIN-код")


async def handle_command(text: str, source: str = "ПК", speak_pc: bool = False) -> dict[str, Any]:
    await hub.add_entry({"role": "user", "text": text, "source": source, "actions": []})
    await hub.broadcast({"type": "status", "text": "Выполняю команду..."})

    executed, unmatched = command_engine.parse_and_execute(text)

    reply_parts: list[str] = []
    if executed:
        reply_parts.append("Выполнено: " + "; ".join(a["detail"] for a in executed))

    if unmatched:
        ai_query = ", ".join(unmatched)
        await hub.broadcast({"type": "status", "text": "Джарвис думает (ИИ)..."})
        try:
            ai_answer = await brain.ask(ai_query)
        except Exception as exc:  # noqa: BLE001
            ai_answer = f"Не удалось получить ответ ИИ: {exc}"
        reply_parts.append(ai_answer)

    final_reply = "\n".join(reply_parts).strip() or "Готово!"
    if speak_pc:
        command_engine.speak_windows(final_reply)

    entry = await hub.add_entry(
        {
            "role": "jarvis",
            "text": final_reply,
            "source": "Jarvis",
            "actions": executed,
        }
    )
    await hub.broadcast({"type": "status", "text": "Готов к новым командам"})
    return entry


class CommandRequest(BaseModel):
    text: str
    source: str = "API"
    speak_pc: bool = False


@app.get("/", response_class=HTMLResponse)
async def desktop_ui() -> HTMLResponse:
    return HTMLResponse(DESKTOP_HTML)


@app.get("/api/info")
async def get_info(x_pin: str | None = Header(default=None), pin: str | None = Query(default=None)) -> dict[str, Any]:
    _check_pin(x_pin or pin)
    return {
        "hostname": platform.node(),
        "ip": command_engine.get_local_ip(),
        "port": PORT,
        "ai": brain.status(),
    }


@app.post("/api/command")
async def post_command(
    req: CommandRequest,
    x_pin: str | None = Header(default=None),
    pin: str | None = Query(default=None),
) -> dict[str, Any]:
    _check_pin(x_pin or pin)
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Пустая команда")
    entry = await handle_command(req.text.strip(), source=req.source, speak_pc=req.speak_pc)
    return {"ok": True, "entry": entry}


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket, pin: str | None = Query(default=None)) -> None:
    if PIN_CODE and (pin or "").strip() != PIN_CODE:
        await ws.close(code=4001, reason="Invalid PIN")
        return

    await hub.connect(ws)
    try:
        await ws.send_text(
            json.dumps(
                {
                    "type": "hello",
                    "hostname": platform.node(),
                    "ip": command_engine.get_local_ip(),
                    "port": PORT,
                    "ai": brain.status(),
                    "history": hub.history,
                },
                ensure_ascii=False,
            )
        )
        while True:
            raw = await ws.receive_text()
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if data.get("type") == "command":
                cmd = str(data.get("text", "")).strip()
                if cmd:
                    await handle_command(
                        cmd,
                        source=str(data.get("source", "Клиент")),
                        speak_pc=bool(data.get("speak_pc", False)),
                    )
    except WebSocketDisconnect:
        hub.disconnect(ws)
    except Exception:  # noqa: BLE001
        hub.disconnect(ws)


if __name__ == "__main__":
    import uvicorn

    ip = command_engine.get_local_ip()
    print("=" * 56)
    print("  JARVIS Voice AI Server (Desktop + Android)")
    print(f"  Desktop UI: http://127.0.0.1:{PORT}")
    print(f"  Mobile IP:  {ip}:{PORT}")
    print(f"  PIN:        {PIN_CODE}")
    print(f"  AI mode:    {brain.mode}")
    print("=" * 56)
    uvicorn.run(app, host="0.0.0.0", port=PORT)
