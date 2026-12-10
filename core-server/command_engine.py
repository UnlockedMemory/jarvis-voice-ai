"""Natural-language Russian/English command parser & Windows executor for Jarvis Voice AI."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import datetime
import os
import re
import socket
import subprocess
import urllib.parse
import webbrowser
from typing import Any

user32 = ctypes.WinDLL("user32", use_last_error=True)

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002

VK = {
    "tab": 0x09,
    "alt": 0x12,
    "win": 0x5B,
    "d": 0x44,
    "prtscr": 0x2C,
    "vol_mute": 0xAD,
    "vol_down": 0xAE,
    "vol_up": 0xAF,
    "next_track": 0xB0,
    "prev_track": 0xB1,
    "play_pause": 0xB3,
}


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(wintypes.ULONG)),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("pad", ctypes.c_byte * 32)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("_u",)
    _fields_ = [("type", wintypes.DWORD), ("_u", _INPUT_UNION)]


def _press_vk(vk: int, times: int = 1) -> None:
    inputs: list[INPUT] = []
    for _ in range(times):
        inputs.append(INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(wVk=vk, dwFlags=0)))
        inputs.append(INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(wVk=vk, dwFlags=KEYEVENTF_KEYUP)))
    if inputs:
        arr = (INPUT * len(inputs))(*inputs)
        user32.SendInput(len(inputs), ctypes.byref(arr), ctypes.sizeof(INPUT))


def _press_combo(vks: list[int]) -> None:
    downs = [INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(wVk=v, dwFlags=0)) for v in vks]
    ups = [INPUT(type=INPUT_KEYBOARD, ki=KEYBDINPUT(wVk=v, dwFlags=KEYEVENTF_KEYUP)) for v in reversed(vks)]
    all_in = downs + ups
    arr = (INPUT * len(all_in))(*all_in)
    user32.SendInput(len(all_in), ctypes.byref(arr), ctypes.sizeof(INPUT))


def set_volume_percent(percent: int) -> str:
    """Sets approximate Windows volume by stepping down to 0 and stepping up (2% per Win32 step)."""
    p = max(0, min(100, percent))
    _press_vk(VK["vol_down"], times=50)
    steps = round(p / 2)
    if steps > 0:
        _press_vk(VK["vol_up"], times=steps)
    return f"Громкость установлена примерно на {p}%"


def speak_windows(text: str) -> None:
    """Non-blocking offline Windows TTS using built-in System.Speech."""
    clean = text.replace("'", " ").replace('"', " ").replace("\n", " ").strip()[:240]
    if not clean:
        return
    ps = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        f"$s.Speak('{clean}')"
    )
    subprocess.Popen(
        ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps],
        creationflags=subprocess.CREATE_NO_WINDOW,
    )


def get_local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def split_chain(text: str) -> list[str]:
    """Splits chained voice commands like 'сделай звук 30%, поставь таймер 45 мин и открой ютуб'."""
    # Remove wake word prefix if present
    cleaned = re.sub(r"^(привет\s+)?(джарвис|jarvis)[,\s!:-]*", "", text.strip(), flags=re.IGNORECASE)
    parts = re.split(r"\s*(?:,|;|\bи\b|\bпотом\b|\bа также\b|\bзатем\b)\s*", cleaned, flags=re.IGNORECASE)
    return [p.strip() for p in parts if p.strip()]


def execute_single_clause(clause: str) -> dict[str, Any] | None:
    """Attempts to match & execute a single natural-language command. Returns None if it should go to AI."""
    low = clause.lower().strip()

    # 1. Shutdown timer: "выключи комп через 45 минут" / "таймер выключения на 30 минут"
    m_timer = re.search(
        r"(выключ|таймер\s+выключени|таймер\s+сна|выруби).*?(\d+)\s*(мин|минут|час|часа|часов|сек)",
        low,
    )
    if m_timer:
        num = int(m_timer.group(2))
        unit = m_timer.group(3)
        seconds = num * 3600 if unit.startswith("час") else (num * 60 if unit.startswith("мин") else num)
        subprocess.Popen(["shutdown", "/s", "/t", str(seconds)], creationflags=subprocess.CREATE_NO_WINDOW)
        return {"action": "shutdown_timer", "detail": f"Таймер выключения установлен на {num} {unit}."}

    if any(k in low for k in ("отмени выключение", "отмена выключения", "отмени таймер")):
        subprocess.Popen(["shutdown", "/a"], creationflags=subprocess.CREATE_NO_WINDOW)
        return {"action": "cancel_shutdown", "detail": "Запланированное выключение отменено."}

    # 2. Power / lock / sleep
    if any(k in low for k in ("заблокируй экран", "заблокируй комп", "блокировка экрана", "lock")):
        user32.LockWorkStation()
        return {"action": "lock", "detail": "Экран компьютера заблокирован."}

    if any(k in low for k in ("режим сна", "спящий режим", "усыпи комп", "поставь на сон")):
        powrprof = ctypes.WinDLL("powrprof", use_last_error=True)
        powrprof.SetSuspendState(False, True, False)
        return {"action": "sleep", "detail": "Компьютер переведён в режим сна."}

    if any(k in low for k in ("выключи компьютер", "выключи комп", "выключи пк")):
        subprocess.Popen(["shutdown", "/s", "/t", "10"], creationflags=subprocess.CREATE_NO_WINDOW)
        return {"action": "shutdown", "detail": "Выключение ПК через 10 секунд (скажите «отмени выключение» для отмены)."}

    if any(k in low for k in ("перезагрузи компьютер", "перезагрузи комп", "перезагрузи пк")):
        subprocess.Popen(["shutdown", "/r", "/t", "10"], creationflags=subprocess.CREATE_NO_WINDOW)
        return {"action": "restart", "detail": "Перезагрузка ПК через 10 секунд."}

    # 3. Volume exact percentage: "звук на 30%" / "громкость 50"
    m_vol = re.search(r"(звук|громкост\w*)\D*(\d{1,3})\s*%?", low)
    if m_vol:
        pct = int(m_vol.group(2))
        return {"action": "volume_set", "detail": set_volume_percent(pct)}

    if any(k in low for k in ("выключи звук", "без звука", "выруби звук", "mute", "мьют")):
        _press_vk(VK["vol_mute"])
        return {"action": "volume_mute", "detail": "Звук переключён (Mute)."}

    if any(k in low for k in ("тише", "убавь звук", "уменьши громкость", "потише")):
        _press_vk(VK["vol_down"], times=5)
        return {"action": "volume_down", "detail": "Громкость уменьшена."}

    if any(k in low for k in ("громче", "прибавь звук", "увеличь громкость", "погромче")):
        _press_vk(VK["vol_up"], times=5)
        return {"action": "volume_up", "detail": "Громкость увеличена."}

    # 4. Media controls
    if any(k in low for k in ("пауза", "паузу", "продолжи", "включи музыку", "плей", "play", "pause")):
        _press_vk(VK["play_pause"])
        return {"action": "play_pause", "detail": "Воспроизведение переключено (Play/Pause)."}

    if any(k in low for k in ("следующий трек", "следующая песня", "дальше", "next")):
        _press_vk(VK["next_track"])
        return {"action": "next_track", "detail": "Переключил на следующий трек."}

    if any(k in low for k in ("предыдущий трек", "предыдущая песня", "назад трек", "previous")):
        _press_vk(VK["prev_track"])
        return {"action": "prev_track", "detail": "Вернул предыдущий трек."}

    # 5. Window / Desktop shortcuts
    if any(k in low for k in ("сверни все окна", "рабочий стол", "сверни окна")):
        _press_combo([VK["win"], VK["d"]])
        return {"action": "win_d", "detail": "Все окна свёрнуты (Win+D)."}

    if any(k in low for k in ("переключи окно", "другое окно", "alt tab")):
        _press_combo([VK["alt"], VK["tab"]])
        return {"action": "alt_tab", "detail": "Переключил активное окно (Alt+Tab)."}

    if any(k in low for k in ("скриншот", "снимок экрана")):
        _press_vk(VK["prtscr"])
        return {"action": "screenshot", "detail": "Снимок экрана сделан (PrtScr)."}

    # 6. Web Search: "найди в ютубе ..." / "погугли ..."
    m_yt = re.search(r"(?:найди|включи|поищи)\s+(?:на|в)\s+(?:ютубе|youtube)\s+(.+)", low)
    if m_yt:
        q = urllib.parse.quote_plus(m_yt.group(1).strip())
        webbrowser.open(f"https://www.youtube.com/results?search_query={q}")
        return {"action": "youtube_search", "detail": f"Открыл поиск на YouTube: «{m_yt.group(1).strip()}»."}

    m_google = re.search(r"(?:погугли|найди в гугле|загугли|поищи в интернете)\s+(.+)", low)
    if m_google:
        q = urllib.parse.quote_plus(m_google.group(1).strip())
        webbrowser.open(f"https://www.google.com/search?q={q}")
        return {"action": "google_search", "detail": f"Открыл поиск в Google: «{m_google.group(1).strip()}»."}

    # 7. Open popular sites & Windows apps
    sites = {
        ("youtube", "ютуб"): ("YouTube", "https://www.youtube.com"),
        ("google", "гугл"): ("Google", "https://www.google.com"),
        ("github", "гитхаб"): ("GitHub", "https://github.com"),
        ("вк", "вконтакте", "vk"): ("ВКонтакте", "https://vk.com"),
        ("яндекс", "yandex"): ("Яндекс", "https://ya.ru"),
        ("twitch", "твич"): ("Twitch", "https://www.twitch.tv"),
        ("музыку", "яндекс музыку"): ("Яндекс Музыка", "https://music.yandex.ru"),
    }
    if any(w in low for w in ("открой", "запусти", "вруби", "open")):
        for keys, (title, url) in sites.items():
            if any(k in low for k in keys):
                webbrowser.open(url)
                return {"action": "open_site", "detail": f"Открыл {title}."}

        apps: list[tuple[tuple[str, ...], str, list[str]]] = [
            (("блокнот", "notepad"), "Блокнот", ["notepad.exe"]),
            (("калькулятор", "calc"), "Калькулятор", ["calc.exe"]),
            (("проводник", "папки", "explorer"), "Проводник", ["explorer.exe"]),
            (("диспетчер задач", "task manager"), "Диспетчер задач", ["taskmgr.exe"]),
            (("настройки", "параметры"), "Параметры Windows", ["cmd", "/c", "start", "ms-settings:"]),
            (("браузер", "browser"), "Браузер", ["cmd", "/c", "start", "https://www.google.com"]),
            (("терминал", "консоль", "powershell"), "PowerShell", ["powershell.exe"]),
        ]
        for keys, title, cmd in apps:
            if any(k in low for k in keys):
                subprocess.Popen(cmd, creationflags=subprocess.CREATE_NO_WINDOW)
                return {"action": "open_app", "detail": f"Запустил {title}."}

    # 8. Time & Date
    if any(k in low for k in ("сколько времени", "который час", "текущее время")):
        now = datetime.datetime.now().strftime("%H:%M")
        return {"action": "time", "detail": f"Сейчас {now}."}

    if any(k in low for k in ("какое сегодня число", "какая дата", "какой сегодня день")):
        today = datetime.datetime.now().strftime("%d.%m.%Y")
        return {"action": "date", "detail": f"Сегодня {today}."}

    return None


def parse_and_execute(text: str) -> tuple[list[dict[str, Any]], list[str]]:
    """
    Executes all matched local Windows commands in a chained phrase.
    Returns (executed_actions, unmatched_clauses_for_ai).
    """
    clauses = split_chain(text)
    executed: list[dict[str, Any]] = []
    unmatched: list[str] = []

    for clause in clauses:
        res = execute_single_clause(clause)
        if res is not None:
            executed.append(res)
        else:
            unmatched.append(clause)

    return executed, unmatched
