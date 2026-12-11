<div align="center">

# 🎙️✨ JARVIS Voice AI (Windows)

**Автономный голосовой ассистент «Джарвис» для Windows ПК: красивый интерфейс с переливающимся Aurora-фоном, распознавание русской речи, цепочки системных команд и встроенный ИИ — работает у любого пользователя без Python и без Antigravity!**

[![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011%20(.exe)-0078D6?style=for-the-badge&logo=windows&logoColor=white)](../../releases)
[![Python](https://img.shields.io/badge/Source-Python%203.11%2B%20FastAPI-3776AB?style=for-the-badge&logo=python&logoColor=white)](core-server/)
[![Voice](https://img.shields.io/badge/Voice-RU%20Speech%20%2B%20TTS-EC4899?style=for-the-badge)](TUTORIAL.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)](LICENSE)

> ⬇️ **[Скачать готовый JarvisVoiceAI.exe (Releases)](../../releases)** • 📖 **[Полный туториал (TUTORIAL.md)](TUTORIAL.md)**

</div>

---

## ⚡ Запуск за 10 секунд (без Python и сложных настроек)

1. Перейдите в раздел **[Releases](../../releases)** и скачайте **`JarvisVoiceAI.exe`**.
2. Запустите `JarvisVoiceAI.exe` двойным кликом.
3. Автоматически откроется красивое окно **JARVIS Voice AI** — нажмите на пульсирующую сферу **🎙️**, разрешите микрофон и говорите команды по-русски!

---

## 🧠 Что умеет Джарвис (включая цепочки команд!)

Можно сказать одной фразой сразу несколько действий:
> *«Джарвис, сделай звук на 30%, поставь таймер выключения на 45 минут и открой YouTube»*

- **🔊 Звук и медиа:** «звук на 40%», «тише / громче», «выключи звук», «пауза / продолжи», «следующий / предыдущий трек».
- **🌐 Сайты и поиск:** «открой YouTube / Google / GitHub / ВК / Яндекс / Telegram / Twitch / Яндекс Музыку», «найди в ютубе lofi music», «погугли курс доллара».
- **🪟 Программы и окна:** «открой блокнот / калькулятор / проводник / диспетчер задач / настройки / браузер / терминал», «сверни все окна», «переключи окно», «сделай скриншот».
- **⏱️ Таймеры и питание:** «выключи комп через 45 минут», «отмени выключение», «заблокируй экран», «режим сна», «перезагрузи компьютер».
- **🤖 Умные ответы ИИ (опционально):** все локальные команды работают **сразу без ключей**. Для любых вопросов к ИИ поддерживаются **3 бесплатных варианта** (без карты):
  - **Локальный DeepSeek через Ollama (`ollama:deepseek-r1:7b`)** — **100% бесплатно, без ключей, без VPN и без Cloudflare**, работает прямо на вашем ПК!
  - **OpenRouter (`sk-or-...`)** — бесплатные облачные модели (`openrouter/free`, ключ на [openrouter.ai/keys](https://openrouter.ai/keys)).
  - **Gemini API (`AIza...`)** — бесплатный Free Tier Google AI Studio ([aistudio.google.com/api-keys](https://aistudio.google.com/api-keys)).

---

## 📂 Структура исходников

```text
jarvis-voice-ai/
├── core-server/
│   ├── server.py           # Локальный FastAPI + WebSocket сервер и автозапуск окна
│   ├── command_engine.py   # Парсер цепочек русских команд + нативный Win32 ctypes
│   ├── ai_brain.py         # Подключение Gemini API + сохранение ключа в jarvis_config.json
│   ├── desktop_ui.html     # Интерфейс с переливающимся Aurora-фоном, сферой и микрофоном
│   ├── start_jarvis.ps1    # Запуск из исходников (Python)
│   ├── build_exe.ps1       # Сборка автономного JarvisVoiceAI.exe через PyInstaller
│   └── requirements.txt    # Зависимости Python
├── TUTORIAL.md             # Полное пошаговое руководство
├── LICENSE                 # MIT
└── README.md
```

---

## 🛠️ Запуск или сборка `.exe` из исходников

Если хотите запустить из Python или собрать `.exe` самостоятельно (нужен Python 3.11+):

```powershell
cd core-server
.\start_jarvis.ps1        # запуск из исходников
.\build_exe.ps1           # сборка dist\JarvisVoiceAI.exe
```

---

## 💬 Поддержка и обратная связь

Если возникнут проблемы, вопросы или предложения по проекту — пишите в Telegram: **[@UHCplayer](https://t.me/UHCplayer)**

---

## 📄 Лицензия

Проект распространяется под лицензией [MIT](LICENSE).
