"""Standalone AI Brain for Jarvis Voice AI (supports both AIza... AI Studio keys and AQ.... Vertex Express keys)."""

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
        if not self.gemini_api_key:
            return "offline_commands"
        if self.gemini_api_key.startswith("AQ."):
            return "vertex_express"
        return "gemini_api"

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
                "и вставьте бесплатный ключ с aistudio.google.com/api-keys."
            )

        system_prompt = (
            "Ты — голосовой ассистент Джарвис для Windows ПК. "
            "Отвечай кратко, дружелюбно и по-русски (1–3 предложения, удобно для озвучивания голосом).\n\n"
            f"Запрос пользователя: {prompt}"
        )

        # Automatically route AQ.* keys to Vertex AI Express Mode and AIza* keys to AI Studio
        if self.gemini_api_key.startswith("AQ."):
            url = f"https://aiplatform.googleapis.com/v1/publishers/google/models/{self.model}:generateContent"
            headers = {
                "x-goog-api-key": self.gemini_api_key,
                "Content-Type": "application/json",
            }
            body = {"contents": [{"role": "user", "parts": [{"text": system_prompt}]}]}
        else:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{self.model}:generateContent?key={self.gemini_api_key}"
            )
            headers = {"Content-Type": "application/json"}
            body = {"contents": [{"parts": [{"text": system_prompt}]}]}

        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(url, headers=headers, json=body)
            if resp.status_code == 429:
                return "Превышен бесплатный лимит запросов. Подождите минуту и попробуйте снова."
            if resp.status_code in (400, 401, 403):
                detail = resp.text[:220]
                if "location" in detail.lower() or "region" in detail.lower():
                    return "Google API недоступен в текущем регионе. Включите VPN (США/Европа) и повторите запрос."
                return f"Ошибка ключа или запроса ({resp.status_code}). Проверьте API-ключ в «⚙️ Настройки ИИ»."
            if resp.status_code == 404:
                return f"Модель «{self.model}» не найдена. Попробуйте указать `gemini-2.5-flash` или `gemini-2.0-flash` в «⚙️ Настройки ИИ»."
            resp.raise_for_status()
            candidates = resp.json().get("candidates", [])
            if not candidates:
                return "Пустой ответ от ИИ."
            parts = candidates[0].get("content", {}).get("parts", [])
            return "\n".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
