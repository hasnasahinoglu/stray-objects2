# Kamerayi UVC uzerinden (cv2.VideoCapture) okuyan thread.
# Her zaman SADECE en son kareyi tutar (kuyruk degil) - bkz. ARCHITECTURE.md #5.
# OBSBOT SDK'sini KULLANMAZ - video ve kontrol kanallari bagimsizdir.

from __future__ import annotations

import logging
import threading
import time

import cv2
import numpy as np

logger = logging.getLogger(__name__)


class CameraCapture:
    """Arka planda calisan bir thread ile kamerayi surekli okur ve sadece en
    son kareyi bellekte tutar. FastAPI'nin async event loop'unu bloklamaz;
    tuketiciler (streaming/mjpeg.py) `get_frame()` ile en guncel kareyi alir.
    """

    def __init__(self, camera_index: int) -> None:
        self._camera_index = camera_index
        self._cap: cv2.VideoCapture | None = None
        self._latest_frame: np.ndarray | None = None
        self._lock = threading.Lock()
        self._running = False
        self._thread: threading.Thread | None = None
        self._connected = False

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(
            target=self._run, name="camera-capture", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._running = False
        if self._thread is not None:
            self._thread.join(timeout=2)
        if self._cap is not None:
            self._cap.release()
            self._cap = None
        self._connected = False

    def get_frame(self) -> np.ndarray | None:
        """En son basariyla okunan kareyi (BGR, numpy array) dondurur.
        Henuz hic kare okunmadiysa None doner."""
        with self._lock:
            return None if self._latest_frame is None else self._latest_frame.copy()

    @property
    def connected(self) -> bool:
        return self._connected

    def _open(self) -> bool:
        cap = cv2.VideoCapture(self._camera_index)
        if not cap.isOpened():
            cap.release()
            return False
        self._cap = cap
        return True

    def _run(self) -> None:
        retry_delay = 1.0
        while self._running:
            if self._cap is None:
                if not self._open():
                    self._connected = False
                    time.sleep(retry_delay)
                    continue
                logger.info(
                    "CameraCapture: kamera acildi (index=%s)", self._camera_index
                )

            ok, frame = self._cap.read()
            if not ok:
                logger.warning("CameraCapture: kare okunamadi, kamera yeniden acilacak")
                self._connected = False
                self._cap.release()
                self._cap = None
                time.sleep(retry_delay)
                continue

            self._connected = True
            with self._lock:
                self._latest_frame = frame

        if self._cap is not None:
            self._cap.release()
            self._cap = None
