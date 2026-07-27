# FastAPI giris noktasi.
# Sorumluluk: uygulamayi olustur, router'lari (api/) bagla, baslangicta
# capture thread'ini ve DeviceBridge baglantisini ac.
# Bkz. ARCHITECTURE.md #1-3
#
# Not (bkz. PROJECT_STATUS.md "Siradaki adimlar"):
#   - Su an sadece /api/health bagli (adim 2 hedefi).
#   - streaming/mjpeg.py + /video-feed  -> adim 3'te eklenecek.
#   - api/routes_camera.py               -> adim 4'te eklenecek.
#   - api/routes_yolo.py                 -> adim 5'te eklenecek.

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import routes_health
from app.bridge.device_bridge import DeviceBridge
from app.bridge.mock_bridge import MockBridge
from app.bridge.zmq_bridge import ZmqBridge
from app.camera.capture import CameraCapture
from app.config import settings

logging.basicConfig(level=settings.log_level.upper())
logger = logging.getLogger(__name__)


def _build_bridge() -> DeviceBridge:
    """BRIDGE_TYPE'a gore somut DeviceBridge implementasyonunu kurar.
    Cagiran kod (routes_camera.py) her zaman DeviceBridge arayuzuyle konusur;
    burada hangi somut sinifin secildigi tek yerde karar verilir."""
    if settings.bridge_type == "mock":
        return MockBridge()
    if settings.bridge_type == "zmq":
        return ZmqBridge(
            host=settings.cpp_host,
            port=settings.cpp_port,
            request_timeout=settings.cpp_request_timeout,
            reconnect_backoff_base=settings.cpp_reconnect_backoff_base,
        )
    if settings.bridge_type == "ros2":
        # Bu fazin kapsami disinda (bkz. CLAUDE.md "Kapsam").
        raise NotImplementedError("BRIDGE_TYPE=ros2 bu fazda desteklenmiyor.")
    raise ValueError(f"Bilinmeyen BRIDGE_TYPE: {settings.bridge_type!r}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Baslangic: capture thread ve DeviceBridge aciliyor")

    capture = CameraCapture(camera_index=settings.camera_index)
    capture.start()
    app.state.capture = capture

    bridge = _build_bridge()
    await bridge.connect()
    app.state.bridge = bridge

    logger.info(
        "Hazir: BRIDGE_TYPE=%s, CAMERA_INDEX=%s, ENABLE_YOLO=%s",
        settings.bridge_type,
        settings.camera_index,
        settings.enable_yolo,
    )

    yield

    logger.info("Kapanis: capture thread ve DeviceBridge kapatiliyor")
    await bridge.disconnect()
    capture.stop()


app = FastAPI(title="OBSBOT Tiny 3 Lite - Control API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(routes_health.router)
