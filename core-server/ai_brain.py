"""Standalone AI Brain for Jarvis Voice AI (works for anyone via Gemini API key or OpenAI-compatible API, no Antigravity needed)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
from typing import Any

import httpx


def _config_path() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent / "jarvis_config.json"
    return Path(__file__).parent / "jarvis_config.json"


class JarvisAiBrain:
    def __init__(self) -> None:
        self.config_file = _config_path()
        self.gemini_api_key: str = os.environ.get("GEMINI_API_KEY", "").strip()
        self.model: str = os.environ.get("JARVIS_MODEL", "gemini-2.5-flash").strip()
        self._load_config()

    def _load_config(self) -> None:
        if not self.config_file.exists():
            return
        try:
            data = json.loads(self.config_file.read_text(encoding="utf-8"))
            if data.get("gemini_api_key"):
                self.gemini_api_key = str(data["gemini_api_key"]).strip()
            if data.get("model"):
                self.model = str(data["model"]).strip()
        except Exception:  # noqa: BLE001
            pass

    def save_config(self, gemini_api_key: str, model: str | None = None) -> None:
        self.gemini_api_key = gemini_api_key.strip()
        if model and model.strip():
            self.model = model.strip()
        payload = {
            "gemini_api_key": self.gemini_api_key,
            "model": self.model,
        }
        self.config_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    @property
    def mode(self) -> str:
        return "gemini_api" if self.gemini_api_key else "offline_commands"

    def status(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "connected": bool(self.gemini_api_key),
            "model": self.model,
        }

    async def ask(self, prompt: str) -> str:
        if not self.gemini_api_key:
            return (
                f"Команда «{prompt}» не найдена среди локальных действий Windows. "
                "Чтобы Джарвис отвечал на любые вопросы через ИИ, нажмите «⚙️ Настройки ИИ» вверху окна "
                "и вставьте бесплатный ключ Gemini API (получить можно на aistudio.google.com)."
            )

        system_prompt = (
            "Ты — голосовой ассистент Джарвис для Windows ПК. "
            "Отвечай кратко, дружелюбно и по-русски (1–3 предложения, удобно для озвучивания голосом).\n\n"
            f"Запрос пользователя: {prompt}"
        )
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent?key={self.gemini_api_key}"
        )
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(url, json={"contents": [{"parts": [{"text": system_prompt}]}]})
            if resp.status_code == 400 or resp.status_code == 403:
                return "Неверный Gemini API ключ. Проверьте ключ в «⚙️ Настройки ИИ»."
            resp.raise_for_status()
            candidates = resp.json().get("candidates", [])
            if not candidates:
                return "Пустой ответ от ИИ."
            parts = candidates[0].get("content", {}).get("parts", [])
            return "\n".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
