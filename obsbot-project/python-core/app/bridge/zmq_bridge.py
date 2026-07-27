# DeviceBridge'in ZeroMQ implementasyonu. cpp-worker ile REQ/REP konusur.
# Bkz. API_CONTRACT.md #6. Baglanti koparsa exponential-backoff ile yeniden dener
# (bkz. ARCHITECTURE.md #6).

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

import zmq

from app.bridge.device_bridge import (
    AiTrackState,
    BridgeUnavailableError,
    CameraStatus,
    DeviceBridge,
    DeviceNotFoundError,
    GimbalState,
)

logger = logging.getLogger(__name__)

_MAX_RECONNECT_BACKOFF = 30.0  # saniye - ustsuz buyumeyi onlemek icin ust sinir


class ZmqBridge(DeviceBridge):
    """cpp-worker ile ZeroMQ REQ/REP uzerinden konusur (bkz. API_CONTRACT.md #6).

    pyzmq'nin senkron API'si `asyncio.to_thread` ile bir thread havuzunda
    calistirilir (bkz. CLAUDE.md: "bloklayan I/O ... thread/process havuzunda
    calistirilir, event loop'u bloklamaz"). REQ soketi siki bir send/recv sirasi
    gerektirdigi icin (bkz. API_CONTRACT.md #6: "bir sonraki komut, oncekinin
    cevabi gelmeden gonderilmez") tum istekler bir `asyncio.Lock` ile
    serilestirilir.

    cpp-worker'in ZMQ protokolu (API_CONTRACT.md #6) "tum durumu getir" gibi bir
    komut tanimlamiyor - sadece tekil set komutlari ve `ping`/`device_info` var.
    Bu yuzden `get_status()` icin zoom/gimbal/ai_track degerleri burada, son
    basariyla gonderilen komutlara gore bellekte tutulur (MockBridge ile ayni
    yaklasim); `connected` alani ise her cagrida gercek bir `ping` ile kontrol
    edilir.
    """

    def __init__(
        self,
        host: str,
        port: int,
        request_timeout: float,
        reconnect_backoff_base: float,
    ) -> None:
        self._host = host
        self._port = port
        self._timeout_ms = max(int(request_timeout * 1000), 1)
        self._backoff_base = max(reconnect_backoff_base, 0.1)

        self._context: zmq.Context | None = None
        self._socket: zmq.Socket | None = None
        self._lock = asyncio.Lock()

        self._connected = False
        self._reconnect_delay = self._backoff_base
        self._next_attempt_at = 0.0  # time.monotonic() referansli

        # Son basariyla ayarlanan durum (yukaridaki docstring'e bakiniz).
        self._zoom: float = 1.0
        self._gimbal = GimbalState(yaw=0.0, pitch=0.0, roll=0.0)
        self._ai_track = AiTrackState(mode="none", enabled=False)

    async def connect(self) -> None:
        await asyncio.to_thread(self._open_socket)
        try:
            await self._request({"cmd": "ping"})
            logger.info(
                "ZmqBridge: cpp-worker'a baglanildi (%s:%s)", self._host, self._port
            )
        except BridgeUnavailableError:
            logger.warning(
                "ZmqBridge: cpp-worker su an erisilebilir degil (%s:%s); "
                "yeniden baglanma exponential-backoff ile sonraki isteklerde "
                "denenecek (bkz. ARCHITECTURE.md #6)",
                self._host,
                self._port,
            )

    async def disconnect(self) -> None:
        await asyncio.to_thread(self._close_socket)
        self._connected = False

    def _open_socket(self) -> None:
        self._close_socket()
        self._context = zmq.Context()
        socket = self._context.socket(zmq.REQ)
        socket.setsockopt(zmq.RCVTIMEO, self._timeout_ms)
        socket.setsockopt(zmq.SNDTIMEO, self._timeout_ms)
        socket.setsockopt(zmq.LINGER, 0)
        socket.connect(f"tcp://{self._host}:{self._port}")
        self._socket = socket

    def _close_socket(self) -> None:
        if self._socket is not None:
            self._socket.close(linger=0)
            self._socket = None
        if self._context is not None:
            self._context.term()
            self._context = None

    def _send_and_recv(self, payload: dict[str, Any]) -> dict[str, Any]:
        assert self._socket is not None
        self._socket.send_json(payload)
        return self._socket.recv_json()

    def _mark_disconnected(self) -> None:
        """Baglanti basarisiz oldugunda cagrilir: durumu 'disconnected' isaretler,
        REQ soketini sifirlar (timeout sonrasi REQ soketi bozuk durumda kalir -
        bilinen bir ZeroMQ kisitlamasi, tek cozum soketi yeniden acmak) ve bir
        sonraki deneme zamanini exponential-backoff ile ileri atar."""
        self._connected = False
        self._open_socket()
        self._next_attempt_at = time.monotonic() + self._reconnect_delay
        self._reconnect_delay = min(self._reconnect_delay * 2, _MAX_RECONNECT_BACKOFF)

    async def _request(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Bir JSON komutu gonderir, cevabi bekler. Baglanti kopuksa ve backoff
        suresi dolmadiysa aga hic dokunmadan (fail-fast) BridgeUnavailableError
        firlatir - cpp-worker'i gereksiz yere yeniden denemelerle bogmamak icin."""
        async with self._lock:
            now = time.monotonic()
            if not self._connected and now < self._next_attempt_at:
                raise BridgeUnavailableError(
                    "cpp-worker baglantisi yok, exponential-backoff bekleniyor"
                )

            if self._socket is None:
                await asyncio.to_thread(self._open_socket)

            try:
                response = await asyncio.to_thread(self._send_and_recv, payload)
            except zmq.error.Again as exc:
                self._mark_disconnected()
                raise BridgeUnavailableError(
                    f"cpp-worker zamanasimi ({self._timeout_ms}ms): {exc}"
                ) from exc
            except zmq.error.ZMQError as exc:
                self._mark_disconnected()
                raise BridgeUnavailableError(f"ZMQ hatasi: {exc}") from exc

            self._connected = True
            self._reconnect_delay = self._backoff_base
            return response

    async def _send_command(self, payload: dict[str, Any]) -> dict[str, Any]:
        """`_request`i cagirir; cpp-worker'in `{"status":"error","detail":"no_device"}`
        cevabini `DeviceNotFoundError`'a cevirir (bkz. ARCHITECTURE.md #4.1.1),
        diger hatalari `BridgeUnavailableError` olarak yukari tasir."""
        response = await self._request(payload)
        if response.get("status") == "error":
            detail = response.get("detail", "")
            if detail == "no_device":
                raise DeviceNotFoundError("OBSBOT kamerasi bulunamadi")
            raise BridgeUnavailableError(f"cpp-worker hata dondu: {detail}")
        return response

    async def set_zoom(self, value: float) -> None:
        await self._send_command({"cmd": "zoom", "value": value})
        self._zoom = value

    async def set_gimbal(self, yaw: float, pitch: float, roll: float) -> None:
        await self._send_command(
            {"cmd": "gimbal", "yaw": yaw, "pitch": pitch, "roll": roll}
        )
        self._gimbal = GimbalState(yaw=yaw, pitch=pitch, roll=roll)

    async def set_ai_track(self, mode: str, enabled: bool) -> None:
        await self._send_command({"cmd": "ai_track", "mode": mode, "enabled": enabled})
        self._ai_track = AiTrackState(mode=mode, enabled=enabled)

    async def get_status(self) -> CameraStatus:
        try:
            await self._request({"cmd": "ping"})
            connected = True
        except BridgeUnavailableError:
            connected = False
        return CameraStatus(
            connected=connected,
            zoom=self._zoom,
            gimbal=self._gimbal,
            ai_track=self._ai_track,
        )
