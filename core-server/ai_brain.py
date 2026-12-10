"""Antigravity ConversationService & optional Gemini API bridge for Jarvis Voice AI."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import time
from typing import Any

import httpx


class JarvisAiBrain:
    def __init__(self) -> None:
        self.ls_address = os.environ.get("ANTIGRAVITY_LS_ADDRESS", "").strip()
        self.csrf_token = os.environ.get("ANTIGRAVITY_CSRF_TOKEN", "").strip()
        self.project_id = os.environ.get("ANTIGRAVITY_PROJECT_ID", "").strip()
        self.gemini_api_key = os.environ.get("GEMINI_API_KEY", "").strip()
        self.brain_dir = Path.home() / ".gemini" / "antigravity" / "brain"

    @property
    def mode(self) -> str:
        if self.ls_address and self.csrf_token:
            return "antigravity"
        if self.gemini_api_key:
            return "gemini_api"
        return "local_only"

    def status(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "connected": self.mode in ("antigravity", "gemini_api"),
        }

    async def ask(self, prompt: str) -> str:
        system_hint = (
            "Ты — голосовой ассистент Джарвис для Windows ПК. "
            "Отвечай кратко, дружелюбно и по-русски (1–3 предложения, удобно для озвучивания голосом).\n\n"
            f"Запрос пользователя: {prompt}"
        )
        if self.mode == "antigravity":
            return await self._ask_antigravity(system_hint)
        if self.mode == "gemini_api":
            return await self._ask_gemini_api(system_hint)
        return (
            f"Команду «{prompt}» я не нашёл среди локальных действий Windows. "
            "Запустите сервер из Antigravity или задайте GEMINI_API_KEY, чтобы я отвечал на любые вопросы через ИИ."
        )

    async def _ask_antigravity(self, prompt_text: str) -> str:
        base_url = f"http://{self.ls_address}/product.v1.ConversationService"
        headers = {
            "Content-Type": "application/json",
            "Connect-Protocol-Version": "1",
            "x-antigravity-csrf-token": self.csrf_token,
        }
        payload: dict[str, Any] = {
            "title": f"Jarvis: {prompt_text[:36]}",
            "model": "flash",
            "tags": ["jarvis-voice-ai"],
            "prompt": [{"text": prompt_text}],
        }
        if self.project_id:
            payload["projectId"] = self.project_id

        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(f"{base_url}/CreateConversation", headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            conv = data.get("conversation", data)
            conv_id = conv.get("id")
            if not conv_id:
                return "Не удалось создать диалог в Antigravity."

            deadline = time.monotonic() + 120.0
            summary = ""
            while time.monotonic() < deadline:
                await asyncio.sleep(1.2)
                get_resp = await client.post(
                    f"{base_url}/GetConversation",
                    headers=headers,
                    json={"conversationId": conv_id},
                )
                if get_resp.status_code != 200:
                    continue
                state = get_resp.json().get("state", {})
                summary = state.get("summary", summary)
                if state.get("runState") == "RUN_STATE_IDLE":
                    break

            reply = self._read_last_reply(conv_id)
            return reply or summary or "Готово!"

    def _read_last_reply(self, conv_id: str) -> str | None:
        transcript = self.brain_dir / conv_id / ".system_generated" / "logs" / "transcript.jsonl"
        if not transcript.exists():
            return None
        last: str | None = None
        for line in transcript.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if str(entry.get("role", "")).lower() in ("assistant", "model"):
                text = entry.get("text") or entry.get("content")
                if isinstance(text, str) and text.strip():
                    last = text.strip()
        return last

    async def _ask_gemini_api(self, prompt_text: str) -> str:
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"gemini-2.5-flash:generateContent?key={self.gemini_api_key}"
        )
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(url, json={"contents": [{"parts": [{"text": prompt_text}]}]})
            resp.raise_for_status()
            candidates = resp.json().get("candidates", [])
            if not candidates:
                return "Пустой ответ от ИИ."
            parts = candidates[0].get("content", {}).get("parts", [])
            return "\n".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
