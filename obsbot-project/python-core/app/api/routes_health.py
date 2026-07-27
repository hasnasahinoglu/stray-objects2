# /api/health endpoint'i. Bkz. API_CONTRACT.md #4

from __future__ import annotations

from fastapi import APIRouter, Request

from app.config import settings

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
async def get_health(request: Request) -> dict:
    capture = request.app.state.capture
    bridge = request.app.state.bridge

    camera_connected = capture.connected if capture is not None else False

    cpp_worker_connected = False
    if bridge is not None:
        try:
            status = await bridge.get_status()
            cpp_worker_connected = status.connected
        except Exception:  # noqa: BLE001 - health endpoint asla patlamamali
            cpp_worker_connected = False

    return {
        "status": "ok",
        "camera_connected": camera_connected,
        "cpp_worker_connected": cpp_worker_connected,
        "yolo_enabled": settings.enable_yolo,
    }
