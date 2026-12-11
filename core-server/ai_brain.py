"""Standalone AI Brain for Jarvis Voice AI: supports Local Ollama (DeepSeek R1 etc.), OpenRouter, and Gemini API."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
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
        self.gemini_api_key: str = os.environ.get("OPENROUTER_API_KEY", "").strip() or os.environ.get("GEMINI_API_KEY", "").strip()
        self.model: str = os.environ.get("JARVIS_MODEL", "").strip()
        self.ollama_url: str = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").strip().rstrip("/")
        self._load_config()
        if not self.model:
            self.model = self._default_model_for_key(self.gemini_api_key)

    @staticmethod
    def _default_model_for_key(key: str) -> str:
        if key.startswith("sk-or-"):
            return "openrouter/free"
        if key:
            return "gemini-2.5-flash"
        return "ollama:deepseek-r1:7b"

    def _load_config(self) -> None:
        if not self.config_file.exists():
            return
        try:
            data = json.loads(self.config_file.read_text(encoding="utf-8"))
            if "gemini_api_key" in data:
                self.gemini_api_key = str(data["gemini_api_key"]).strip()
            if data.get("model"):
                self.model = str(data["model"]).strip()
            if data.get("ollama_url"):
                self.ollama_url = str(data["ollama_url"]).strip().rstrip("/")
        except Exception:  # noqa: BLE001
            pass

    def save_config(self, api_key: str, model: str | None = None) -> None:
        self.gemini_api_key = api_key.strip()
        chosen = (model or "").strip()

        if chosen.lower().startswith("ollama:"):
            self.model = chosen
        elif self.gemini_api_key.startswith("sk-or-"):
            if not chosen or chosen.startswith("gemini-") or chosen.lower().startswith("ollama:"):
                chosen = "openrouter/free"
            self.model = chosen
        elif self.gemini_api_key:
            if not chosen or chosen == "openrouter/free" or "/" in chosen or chosen.lower().startswith("ollama:"):
                chosen = "gemini-2.5-flash"
            self.model = chosen
        else:
            self.model = chosen or "ollama:deepseek-r1:7b"

        payload = {
            "gemini_api_key": self.gemini_api_key,
            "model": self.model,
            "ollama_url": self.ollama_url,
        }
        self.config_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    @property
    def mode(self) -> str:
        if self.model.lower().startswith("ollama:"):
            return "ollama"
        if not self.gemini_api_key:
            return "offline_commands"
        if self.gemini_api_key.startswith("sk-or-"):
            return "openrouter"
        if self.gemini_api_key.startswith("AQ."):
            return "vertex_express"
        return "gemini_api"

    def status(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "connected": self.mode in ("ollama", "openrouter", "gemini_api", "vertex_express"),
            "model": self.model,
        }

    async def ask(self, prompt: str) -> str:
        system_prompt = (
            "Ты — голосовой ассистент Джарвис для Windows ПК. "
            "Отвечай кратко, дружелюбно и по-русски (1–3 предложения, удобно для озвучивания голосом)."
        )

        if self.mode == "ollama":
            return await self._ask_ollama(system_prompt, prompt)

        if not self.gemini_api_key:
            return (
                f"Команда «{prompt}» не найдена среди локальных действий Windows. "
                "Нажмите «⚙️ Настройки ИИ» и укажите либо локальную модель Ollama (например, ollama:deepseek-r1:7b), "
                "либо ключ OpenRouter / Gemini API."
            )

        if self.mode == "openrouter":
            return await self._ask_openrouter(system_prompt, prompt)
        return await self._ask_google(system_prompt, prompt)

    async def _ask_ollama(self, system_prompt: str, prompt: str) -> str:
        model_name = self.model.split(":", 1)[1].strip() if ":" in self.model else "deepseek-r1:7b"
        url = f"{self.ollama_url}/api/chat"
        body = {
            "model": model_name,
            "stream": False,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
        }
        try:
            async with httpx.AsyncClient(timeout=90.0) as client:
                resp = await client.post(url, json=body)
                if resp.status_code == 404:
                    return (
                        f"Модель «{model_name}» ещё не скачана в Ollama. "
                        f"Выполните в терминале: ollama pull {model_name}"
                    )
                resp.raise_for_status()
                raw = str(resp.json().get("message", {}).get("content", ""))
                # Strip DeepSeek <think>...</think> blocks for clean voice output
                cleaned = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()
                return cleaned or "Пустой ответ от Ollama."
        except httpx.ConnectError:
            return (
                "Не удалось подключиться к локальной Ollama (127.0.0.1:11434). "
                "Установите и запустите Ollama (ollama.com), либо укажите ключ OpenRouter / Gemini в «⚙️ Настройки ИИ»."
            )

    async def _ask_openrouter(self, system_prompt: str, prompt: str) -> str:
        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.gemini_api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/UnlockedMemory/jarvis-voice-ai",
            "X-Title": "JARVIS Voice AI",
        }
        model_id = self.model if ("/" in self.model) else "openrouter/free"
        body = {
            "model": model_id,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
        }
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(url, headers=headers, json=body)
            if resp.status_code == 429:
                return "Превышен бесплатный лимит OpenRouter. Подождите минуту и повторите запрос."
            if resp.status_code in (400, 401, 402, 403, 404):
                return f"Ошибка OpenRouter ({resp.status_code}): {resp.text[:180]}"
            resp.raise_for_status()
            choices = resp.json().get("choices", [])
            if not choices:
                return "Пустой ответ от OpenRouter."
            content = choices[0].get("message", {}).get("content", "")
            return str(content).strip() or "Пустой ответ от ИИ."

    async def _ask_google(self, system_prompt: str, prompt: str) -> str:
        full_prompt = f"{system_prompt}\n\nЗапрос пользователя: {prompt}"
        if self.gemini_api_key.startswith("AQ."):
            url = f"https://aiplatform.googleapis.com/v1/publishers/google/models/{self.model}:generateContent"
            headers = {
                "x-goog-api-key": self.gemini_api_key,
                "Content-Type": "application/json",
            }
            body = {"contents": [{"role": "user", "parts": [{"text": full_prompt}]}]}
        else:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{self.model}:generateContent?key={self.gemini_api_key}"
            )
            headers = {"Content-Type": "application/json"}
            body = {"contents": [{"parts": [{"text": full_prompt}]}]}

        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(url, headers=headers, json=body)
            if resp.status_code == 429:
                return "Превышен бесплатный лимит Google API. Подождите минуту и попробуйте снова."
            if resp.status_code in (400, 401, 403):
                detail = resp.text[:200]
                if "location" in detail.lower() or "region" in detail.lower():
                    return "Google API недоступен в текущем регионе. Включите VPN или используйте локальную Ollama / OpenRouter."
                return f"Ошибка Google API ({resp.status_code}): {detail}"
            if resp.status_code == 404:
                return f"Модель «{self.model}» не найдена. Попробуйте `gemini-2.5-flash` или `ollama:deepseek-r1:7b`."
            resp.raise_for_status()
            candidates = resp.json().get("candidates", [])
            if not candidates:
                return "Пустой ответ от ИИ."
            parts = candidates[0].get("content", {}).get("parts", [])
            return "\n".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
