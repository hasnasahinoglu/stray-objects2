# .env dosyasini okuyan merkezi config modulu.
# Tum ortam degiskenleri (CPP_HOST, CPP_PORT, ENABLE_YOLO, YOLO_BACKEND,
# YOLO_MODEL_PATH, BRIDGE_TYPE, ...) sadece buradan okunur.
# Bkz. .env.example
#
# Kural (CLAUDE.md): os.environ baska hicbir dosyada dogrudan kullanilmaz.
# Diger moduller `from app.config import settings` seklinde import eder.

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

# python-core/.env  (repo kokune degil, python-core klasorune gore)
_ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=_ENV_PATH)


def _get_str(key: str, default: str) -> str:
    return os.getenv(key, default)


def _get_int(key: str, default: int) -> int:
    raw = os.getenv(key)
    return int(raw) if raw not in (None, "") else default


def _get_float(key: str, default: float) -> float:
    raw = os.getenv(key)
    return float(raw) if raw not in (None, "") else default


def _get_bool(key: str, default: bool) -> bool:
    raw = os.getenv(key)
    if raw in (None, ""):
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _get_list(key: str, default: list[str]) -> list[str]:
    raw = os.getenv(key)
    if raw in (None, ""):
        return default
    return [item.strip() for item in raw.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    # --- FastAPI sunucusu ---
    api_host: str = field(default_factory=lambda: _get_str("API_HOST", "0.0.0.0"))
    api_port: int = field(default_factory=lambda: _get_int("API_PORT", 8000))
    cors_origins: list[str] = field(
        default_factory=lambda: _get_list("CORS_ORIGINS", ["http://localhost:5173"])
    )

    # --- Kamera (video pipeline) ---
    camera_index: int = field(default_factory=lambda: _get_int("CAMERA_INDEX", 0))

    # --- DeviceBridge (kontrol kanali) ---
    bridge_type: str = field(default_factory=lambda: _get_str("BRIDGE_TYPE", "mock"))
    cpp_host: str = field(default_factory=lambda: _get_str("CPP_HOST", "127.0.0.1"))
    cpp_port: int = field(default_factory=lambda: _get_int("CPP_PORT", 5555))
    cpp_request_timeout: float = field(
        default_factory=lambda: _get_float("CPP_REQUEST_TIMEOUT", 2.0)
    )
    cpp_reconnect_backoff_base: float = field(
        default_factory=lambda: _get_float("CPP_RECONNECT_BACKOFF_BASE", 1.0)
    )

    # --- YOLO / InferenceEngine ---
    enable_yolo: bool = field(default_factory=lambda: _get_bool("ENABLE_YOLO", False))
    yolo_backend: str = field(default_factory=lambda: _get_str("YOLO_BACKEND", "inprocess"))
    yolo_model_path: str = field(
        default_factory=lambda: _get_str("YOLO_MODEL_PATH", "models/yolov8n.pt")
    )
    yolo_device: str = field(default_factory=lambda: _get_str("YOLO_DEVICE", "cpu"))
    yolo_confidence_threshold: float = field(
        default_factory=lambda: _get_float("YOLO_CONFIDENCE_THRESHOLD", 0.5)
    )

    # --- Genel ---
    log_level: str = field(default_factory=lambda: _get_str("LOG_LEVEL", "info"))


# Modul import edildiginde bir kere olusturulur; her yerde ayni instance kullanilir.
settings = Settings()
