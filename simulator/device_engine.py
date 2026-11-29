"""M10.1 虚拟设备执行引擎（归属：组员 2，不感知房间与用户）。"""

from __future__ import annotations

from typing import Any


class VirtualDeviceEngine:
    def __init__(self) -> None:
        self._devices: dict[str, dict[str, Any]] = {}

    def apply_command(self, device_id: str, capability: str, value: Any) -> dict[str, Any]:
        state = self._devices.setdefault(device_id, {})
        state[capability] = value
        return dict(state)
