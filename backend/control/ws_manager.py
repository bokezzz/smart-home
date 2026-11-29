"""M7.2 WebSocket 广播中心与单一数据源回写（归属：组员 1）。"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from fastapi import WebSocket


class WSManager:
    """管理 /ws/state 连接并向前端广播标准事件。"""

    def __init__(self) -> None:
        self._connections: set[WebSocket] = set()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self._connections.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self._connections.discard(ws)

    async def broadcast(self, event: str, payload: dict[str, Any]) -> None:
        message = {
            "event": event,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "payload": payload,
        }
        dead: list[WebSocket] = []
        for ws in list(self._connections):
            try:
                await ws.send_json(message)
            except Exception:  # noqa: BLE001
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)
