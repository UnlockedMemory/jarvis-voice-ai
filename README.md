<div align="center">

# 🎙️✨ JARVIS Voice AI

**Голосовой ассистент «Джарвис» для управления Windows-компьютером в двух полноценных вариантах — прямо с ПК (Desktop-приложение) и с Android-смартфона!**

[![Windows Desktop](https://img.shields.io/badge/Windows-Desktop%20App%20%2B%20FastAPI-0078D6?style=for-the-badge&logo=windows&logoColor=white)](core-server/)
[![Android](https://img.shields.io/badge/Android-Kotlin%20%2B%20Compose-3DDC84?style=for-the-badge&logo=android&logoColor=white)](android-app/)
[![Voice](https://img.shields.io/badge/Voice-RU%20Speech%20%2B%20TTS-EC4899?style=for-the-badge)](TUTORIAL.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)](LICENSE)

> 📖 **[Полный пошаговый туториал (TUTORIAL.md)](TUTORIAL.md)** • 📦 **[Скачать APK и исходники (Releases)](../../releases)**

</div>

---

## ✨ Два варианта управления на одном ядре

| Вариант | Как работает | Особенности |
| :--- | :--- | :--- |
| 💻 **ПК-версия (Desktop UI)** | Запускается в отдельном окне без рамок (`msedge --app`) прямо на Windows | Переливающийся Aurora-фон, пульсирующая сфера Джарвиса, голосовой ввод с микрофона ПК (RU), озвучка ответов, быстрые чипы и текстовый ввод |
| 📱 **Android-приложение** | Нативный клиент на Kotlin + Jetpack Compose + Material 3 | Распознавание речи `SpeechRecognizer` (ru-RU), озвучка ответов `TextToSpeech`, пульсирующая сфера, единая история команд с ПК в реальном времени |

---

## 🧠 Что умеет Джарвис (включая цепочки команд!)

Можно сказать одной фразой сразу несколько действий:
> *«Джарвис, сделай звук на 30%, поставь таймер выключения на 45 минут и открой YouTube»*

- **🔊 Громкость и медиа:** «звук на 40%», «тише / громче», «выключи звук», «пауза / продолжи», «следующий / предыдущий трек».
- **🌐 Сайты и поиск:** «открой YouTube / VK / GitHub / Google / Яндекс Музыку», «найди в ютубе lofi hip hop», «погугли погоду».
- **🪟 Программы и окна:** «открой блокнот / калькулятор / проводник / диспетчер задач / настройки», «сверни все окна», «переключи окно», «сделай скриншот».
- **⏱️ Таймеры и питание:** «выключи комп через 45 минут», «отмени выключение», «заблокируй экран», «режим сна», «перезагрузи компьютер».
- **🤖 Умные ответы ИИ:** всё, что не является локальной командой Windows (например, *«объясни простыми словами, как работает Wi-Fi»*), автоматически уходит в **Antigravity** (или **Gemini API**) и озвучивается голосом!

---

## 🏗️ Архитектура

```mermaid
flowchart LR
    PCUI["💻 Windows Desktop UI<br/>(Aurora Orb + Web Speech)"]
    Phone["📱 Android App<br/>(Compose + SpeechRecognizer + TTS)"]
    Server["⚡ Jarvis Core Server<br/>(FastAPI + WebSocket :8787)"]
    Engine["🪟 Command Engine<br/>(Chain Parser + Win32 ctypes)"]
    AI["🤖 AI Brain<br/>(Antigravity / Gemini API)"]

    PCUI <-->|"WS :8787"| Server
    Phone <-->|"WS :8787 (PIN)"| Server
    Server --> Engine
    Server <--> AI
```

---

## 🚀 Быстрый старт

### Вариант 1 — На компьютере (Windows)
```powershell
cd core-server
.\start_jarvis.ps1 -Pin 1234 -Port 8787
```
Сервер сам установит зависимости в `.venv` и откроет красивое окно **JARVIS Voice AI**.

### Вариант 2 — С телефона (Android)
1. Скачайте `app-debug.apk` из раздела **[Releases](../../releases)** и установите на Android.
2. Откройте порт `8787` в Брандмауэре Windows (команда есть в [TUTORIAL.md](TUTORIAL.md)).
3. В приложении нажмите ⚙️ и введите **IP ПК**, порт `8787`, PIN `1234`.
4. Нажмите на неоновую сферу и говорите!

---

## 📄 Лицензия

[MIT](LICENSE)

---

## 💬 Поддержка и обратная связь

Если возникнут проблемы, вопросы или предложения по проекту — пишите в Telegram: **[@UHCplayer](https://t.me/UHCplayer)**
