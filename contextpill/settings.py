from __future__ import annotations

import json
import os
from pathlib import Path
import sys


APP_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ContextPill"
SETTINGS_PATH = APP_DIR / "settings.json"
STARTUP_DIR = Path(os.environ.get("APPDATA", Path.home())) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
STARTUP_CMD = STARTUP_DIR / "ContextPill.cmd"


DEFAULTS = {
    "run_in_background": True,
    "start_with_windows": False,
    "show_right_click_action": True,
    "timezone_override": "",
}


def load_settings() -> dict:
    try:
        return {**DEFAULTS, **json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))}
    except (OSError, ValueError, TypeError):
        return dict(DEFAULTS)


def timezone_override(settings: dict) -> str:
    value = settings.get("timezone_override", "")
    return value.strip() if isinstance(value, str) else ""


def save_settings(settings: dict) -> None:
    APP_DIR.mkdir(parents=True, exist_ok=True)
    SETTINGS_PATH.write_text(json.dumps(settings, indent=2), encoding="utf-8")


def executable_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --background'
    launcher = Path(__file__).resolve().parents[1] / "run_contextpill.py"
    return f'"{sys.executable}" "{launcher}" --background'


def set_start_with_windows(enabled: bool) -> None:
    if enabled:
        STARTUP_DIR.mkdir(parents=True, exist_ok=True)
        STARTUP_CMD.write_text(f"@echo off\nstart \"\" {executable_command()}\n", encoding="utf-8")
    elif STARTUP_CMD.exists():
        STARTUP_CMD.unlink()

