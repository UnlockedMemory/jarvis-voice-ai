"""Jarvis Voice AI — Standalone Windows Desktop App (EXE-ready, no Antigravity required)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import threading
import time
import uuid
import webbrowser
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from ai_brain import JarvisAiBrain
import command_engine

PORT = int(os.environ.get("JARVIS_PORT", "8787"))


def _resource_path(filename: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
    return base / filename


app = FastAPI(title="Jarvis Voice AI — Windows Desktop")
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
    model: str = "gemini-2.5-flash"


@app.get("/", response_class=HTMLResponse)
async def desktop_ui() -> HTMLResponse:
    return HTMLResponse(DESKTOP_HTML)


@app.get("/api/info")
async def get_info() -> dict[str, Any]:
    return {"hostname": platform.node(), "port": PORT, "ai": brain.status()}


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


def _open_desktop_window(url: str) -> None:
    time.sleep(1.4)
    edge = shutil.which("msedge") or r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    if os.path.exists(edge):
        subprocess.Popen([edge, f"--app={url}", "--window-size=1120,760"])
    else:
        webbrowser.open(url)


if __name__ == "__main__":
    import uvicorn

    url = f"http://127.0.0.1:{PORT}"
    print("=" * 54)
    print("  JARVIS Voice AI — Windows Desktop")
    print(f"  Интерфейс: {url}")
    print(f"  Режим ИИ:  {brain.mode}")
    print("  Закройте это окно, чтобы остановить Джарвиса.")
    print("=" * 54)

    if os.environ.get("JARVIS_NO_BROWSER") != "1":
        threading.Thread(target=_open_desktop_window, args=(url,), daemon=True).start()

    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")
