# DeviceBridge'in mock implementasyonu. Bkz. ARCHITECTURE.md #4.1.1
# cpp-worker'a hic baglanmaz; kontrol komutlarina sahte {"status":"ok"} doner.
# BRIDGE_TYPE=mock iken kullanilir. Donanimsiz gelistirme icin (orn. laptop kamerasi ile
# video+YOLO+web-panel akisini uctan uca test etmek amaciyla) tasarlandi.

from __future__ import annotations

import asyncio
import logging

from app.bridge.device_bridge import (
    AiTrackState,
    CameraStatus,
    DeviceBridge,
    GimbalState,
)

logger = logging.getLogger(__name__)


class MockBridge(DeviceBridge):
    """Gercek cpp-worker/SDK olmadan calisir; komutlari kabul edip son durumu
    bellekte tutar, hep basarili doner. `connected` her zaman True'dur (mock
    modda "cihaz bulunamadi" senaryosu simule edilmiyor)."""

    def __init__(self) -> None:
        self._zoom: float = 1.0
        self._gimbal = GimbalState(yaw=0.0, pitch=0.0, roll=0.0)
        self._ai_track = AiTrackState(mode="none", enabled=False)
        self._connected: bool = False

    async def connect(self) -> None:
        # Gercek bir soket acilmiyor; sadece durumu "bagli" olarak isaretler.
        self._connected = True
        logger.info("MockBridge: bagli (gercek cpp-worker'a baglanti yok)")

    async def disconnect(self) -> None:
        self._connected = False
        logger.info("MockBridge: baglanti kapatildi")

    async def set_zoom(self, value: float) -> None:
        await asyncio.sleep(0)  # gercek I/O'yu simule etmek icin yield noktasi
        self._zoom = value

    async def set_gimbal(self, yaw: float, pitch: float, roll: float) -> None:
        await asyncio.sleep(0)
        self._gimbal = GimbalState(yaw=yaw, pitch=pitch, roll=roll)

    async def set_ai_track(self, mode: str, enabled: bool) -> None:
        await asyncio.sleep(0)
        self._ai_track = AiTrackState(mode=mode, enabled=enabled)

    async def get_status(self) -> CameraStatus:
        return CameraStatus(
            connected=self._connected,
            zoom=self._zoom,
            gimbal=self._gimbal,
            ai_track=self._ai_track,
        )
