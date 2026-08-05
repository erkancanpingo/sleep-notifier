import os
from pathlib import Path

import yaml

APP_NAME = "sleep-notifier"
APP_SUPPORT_DIR = Path.home() / "Library" / "Application Support" / APP_NAME
LOG_DIR = Path.home() / "Library" / "Logs"
CONFIG_PATH = Path(__file__).resolve().parent / "config.yaml"
STATE_PATH = APP_SUPPORT_DIR / "state.json"
LOG_PATH = LOG_DIR / f"{APP_NAME}.log"


def _load_dotenv(path: Path):
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


def load_config(config_path: Path = None) -> dict:
    """config.yaml'ı okur, .env / ortam değişkenleriyle üzerine yazar ve
    varsayılan değerleri doldurup tek bir dict olarak döner."""
    config_path = config_path or CONFIG_PATH
    _load_dotenv(config_path.parent / ".env")

    with open(config_path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}

    cfg.setdefault("telegram", {})
    cfg["telegram"]["bot_token"] = os.environ.get(
        "SLEEP_NOTIFIER_BOT_TOKEN", cfg["telegram"].get("bot_token")
    )

    chat_ids_env = os.environ.get("SLEEP_NOTIFIER_CHAT_IDS")
    if chat_ids_env:
        raw_chat_ids = [c.strip() for c in chat_ids_env.split(",") if c.strip()]
    else:
        raw_chat_ids = cfg["telegram"].get("authorized_chat_ids") or []
        if not isinstance(raw_chat_ids, list):
            raw_chat_ids = [raw_chat_ids]
    cfg["telegram"]["authorized_chat_ids"] = [int(c) for c in raw_chat_ids]

    if not cfg["telegram"]["bot_token"] or cfg["telegram"]["bot_token"] == "YOUR_BOT_TOKEN":
        raise RuntimeError(
            "config.yaml içinde telegram.bot_token tanımlanmamış. install.sh çalıştırın "
            "veya config.yaml / .env dosyasını elle doldurun."
        )
    if not cfg["telegram"]["authorized_chat_ids"]:
        raise RuntimeError(
            "config.yaml içinde en az bir telegram.authorized_chat_ids tanımlanmalı."
        )

    cfg.setdefault("detection", {})
    cfg["detection"].setdefault("ear_threshold", 0.21)
    cfg["detection"].setdefault("eyes_closed_duration_sec", 8)
    cfg["detection"].setdefault("absence_duration_sec", 60)
    cfg["detection"].setdefault("fps", 5)
    cfg["detection"].setdefault("resolution", [640, 480])
    # If movement is not detected for this many seconds, consider idle
    cfg["detection"].setdefault("movement_inactivity_sec", 10)
    # Fraction of pixels that must change between frames to count as movement
    cfg["detection"].setdefault("movement_threshold_fraction", 0.01)
    # If eyes are not detected (EAR unavailable) for this many seconds, fire alert
    cfg["detection"].setdefault("eyes_missing_duration_sec", 60)

    cfg.setdefault("notifications", {})
    cfg["notifications"].setdefault("cooldown_sec", 300)
    cfg["notifications"].setdefault("send_photo_on_sleep", False)

    cfg.setdefault("heartbeat", {})
    cfg["heartbeat"].setdefault("interval_sec", 300)

    cfg.setdefault("watchdog", {})
    cfg["watchdog"].setdefault("stale_after_sec", 900)

    cfg["state_file"] = STATE_PATH
    cfg["log_file"] = LOG_PATH
    return cfg
