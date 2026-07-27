# DeviceBridge soyut arayuzu. Bkz. ARCHITECTURE.md #4.1
#
# KIRMIZI CIZGI (CLAUDE.md): api/routes_camera.py HER ZAMAN bu arayuzle konusur,
# somut siniflarla (ZmqBridge/MockBridge/Ros2Bridge) asla dogrudan degil.
# Yeni bir bridge turu eklerken bu arayuzu DEGISTIRME, yeni bir sinif ekle.

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


class BridgeUnavailableError(Exception):
    """cpp-worker'a baglanti yok (kopmus/hic kurulamamis).

    api/routes_camera.py bunu yakalayip API_CONTRACT.md #0'daki
    503 BRIDGE_UNAVAILABLE cevabina cevirir.
    """


class DeviceNotFoundError(Exception):
    """cpp-worker calisiyor ama OBSBOT kamerasi fiziksel olarak takili degil.

    api/routes_camera.py bunu yakalayip API_CONTRACT.md #0'daki
    503 DEVICE_NOT_FOUND cevabina cevirir.
    """


@dataclass
class GimbalState:
    yaw: float
    pitch: float
    roll: float


@dataclass
class AiTrackState:
    mode: str
    enabled: bool


@dataclass
class CameraStatus:
    """GET /api/camera/status cevabinin veri karsiligi. Bkz. API_CONTRACT.md #2."""

    connected: bool
    zoom: float
    gimbal: GimbalState
    ai_track: AiTrackState


class DeviceBridge(ABC):
    """Kamera kontrol kanali icin soyutlama. Somut implementasyonlar:
    - MockBridge   : donanimsiz gelistirme (ARCHITECTURE.md #4.1.1)
    - ZmqBridge     : gercek cpp-worker, ZeroMQ REQ/REP (API_CONTRACT.md #6)
    - Ros2Bridge    : (ileride, bu fazda implemente edilmiyor)
    """

    @abstractmethod
    async def set_zoom(self, value: float) -> None:
        """Zoom degerini ayarlar (API_CONTRACT.md 'value': 1.0-4.0 arasi)."""

    @abstractmethod
    async def set_gimbal(self, yaw: float, pitch: float, roll: float) -> None:
        """Gimbal acisini ayarlar."""

    @abstractmethod
    async def set_ai_track(self, mode: str, enabled: bool) -> None:
        """SDK'nin kendi AI takip ozelligini ac/kapa (YOLO'dan bagimsiz)."""

    @abstractmethod
    async def get_status(self) -> CameraStatus:
        """Guncel baglanti/zoom/gimbal/ai_track durumunu dondurur."""

    @abstractmethod
    async def connect(self) -> None:
        """Baglantiyi baslatir (uygulama baslangicinda cagrilir)."""

    @abstractmethod
    async def disconnect(self) -> None:
        """Baglantiyi kapatir (uygulama kapanisinda cagrilir)."""
