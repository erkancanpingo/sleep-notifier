import json
import threading
from datetime import datetime
from pathlib import Path

_lock = threading.Lock()

DEFAULT_STATE = {
    "watching": False,
    "last_started": None,
    "last_stopped": None,
    "last_heartbeat": None,
    "telegram_offset": None,
    "watchdog_alerted": False,
}


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class StateStore:
    """state.json için basit, thread-safe okuma/yazma katmanı."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._write(DEFAULT_STATE.copy())

    def _write(self, data: dict):
        tmp = self.path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        tmp.replace(self.path)

    def read(self) -> dict:
        with _lock:
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except (FileNotFoundError, json.JSONDecodeError):
                data = {}
            merged = DEFAULT_STATE.copy()
            merged.update(data)
            return merged

    def update(self, **kwargs) -> dict:
        with _lock:
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except (FileNotFoundError, json.JSONDecodeError):
                data = DEFAULT_STATE.copy()
            data.update(kwargs)
            self._write(data)
            return data
