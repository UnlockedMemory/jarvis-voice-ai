"""Jarvis Voice AI — Native Windows Desktop Application (pywebview + FastAPI, no browser tabs, no console)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import platform
import socket
import sys
import threading
import time
import uuid
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from ai_brain import JarvisAiBrain
import command_engine


def _resource_path(filename: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
    return base / filename


def _pick_port(preferred: int = 8787) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if s.connect_ex(("127.0.0.1", preferred)) != 0:
            return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


app = FastAPI(title="Jarvis Voice AI — Native Desktop")
brain = JarvisAiBrain()
DESKTOP_HTML = _resource_path("desktop_ui.html").read_text(encoding="utf-8")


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


async def handle_command(text: str) -> dict[str, Any]:
    await hub.add_entry({"role": "user", "text": text, "actions": []})
    await hub.broadcast({"type": "status", "text": "Выполняю команду..."})

    executed, unmatched = command_engine.parse_and_execute(text)

    reply_parts: list[str] = []
    if executed:
        reply_parts.append("Выполнено: " + "; ".join(a["detail"] for a in executed))

    if unmatched:
        ai_query = ", ".join(unmatched)
        await hub.broadcast({"type": "status", "text": "Джарвис думает..."})
        try:
            ai_answer = await brain.ask(ai_query)
        except Exception as exc:  # noqa: BLE001
            ai_answer = f"Ошибка ИИ: {exc}"
        reply_parts.append(ai_answer)

    final_reply = "\n".join(reply_parts).strip() or "Готово!"
    entry = await hub.add_entry({"role": "jarvis", "text": final_reply, "actions": executed})
    await hub.broadcast({"type": "status", "text": "Готов к новым командам"})
    return entry


class CommandRequest(BaseModel):
    text: str


class SettingsRequest(BaseModel):
    gemini_api_key: str = ""
    model: str = "ollama:deepseek-r1:7b"


@app.get("/", response_class=HTMLResponse)
async def desktop_ui() -> HTMLResponse:
    return HTMLResponse(DESKTOP_HTML)


@app.get("/api/info")
async def get_info() -> dict[str, Any]:
    return {"hostname": platform.node(), "ai": brain.status()}


@app.post("/api/settings")
async def update_settings(req: SettingsRequest) -> dict[str, Any]:
    brain.save_config(req.gemini_api_key, req.model)
    await hub.broadcast({"type": "ai_updated", "hostname": platform.node(), "ai": brain.status()})
    return {"ok": True, "ai": brain.status()}


@app.post("/api/command")
async def post_command(req: CommandRequest) -> dict[str, Any]:
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Пустая команда")
    entry = await handle_command(req.text.strip())
    return {"ok": True, "entry": entry}


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket) -> None:
    await hub.connect(ws)
    try:
        await ws.send_text(
            json.dumps(
                {
                    "type": "hello",
                    "hostname": platform.node(),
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
                    await handle_command(cmd)
    except WebSocketDisconnect:
        hub.disconnect(ws)
    except Exception:  # noqa: BLE001
        hub.disconnect(ws)


def _run_server(port: int) -> None:
    import uvicorn

    # log_config=None is required for PyInstaller --noconsole (where sys.stdout/stderr are None)
    uvicorn.run(app, host="127.0.0.1", port=port, log_config=None)


if __name__ == "__main__":
    preferred = int(os.environ.get("JARVIS_PORT", "8787"))
    port = _pick_port(preferred)
    url = f"http://127.0.0.1:{port}"

    if os.environ.get("JARVIS_HEADLESS") == "1":
        _run_server(port)
    else:
        server_thread = threading.Thread(target=_run_server, args=(port,), daemon=True)
        server_thread.start()

        # Wait briefly until local server is ready
        for _ in range(40):
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                if s.connect_ex(("127.0.0.1", port)) == 0:
                    break
            time.sleep(0.1)

        import webview

        webview.create_window(
            title="JARVIS Voice AI",
            url=url,
            width=1120,
            height=760,
            min_size=(780, 560),
            background_color="#060916",
        )
        webview.start(gui="edgechromium")
