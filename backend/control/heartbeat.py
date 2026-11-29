"""M7.1 上报数据物理区间清洗与离线心跳监控器（归属：组员 2，与 M10 模拟器上报链路闭环）。"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

PHYSICAL_BOUNDS: dict[str, tuple[float, float]] = {
    "temp": (-30.0, 60.0),
    "humidity": (0.0, 100.0),
    "illuminance": (0.0, 100000.0),
}


class HeartbeatMonitor:
    """拦截异常脏数据并检测设备心跳超时。"""

    def __init__(self, offline_timeout_seconds: int = 30) -> None:
        self.offline_timeout_seconds = offline_timeout_seconds
        self._last_seen: dict[str, datetime] = {}

    def validate_env_reading(self, payload: dict[str, Any]) -> tuple[bool, str | None]:
        for key, (low, high) in PHYSICAL_BOUNDS.items():
            if key in payload and payload[key] is not None:
                val = float(payload[key])
                if val < low or val > high:
                    return False, f"传感器读数越界: {key}={val} 不在 [{low}, {high}] 范围内"
        return True, None

    def mark_heartbeat(self, device_id: str) -> None:
        self._last_seen[device_id] = datetime.now(timezone.utc)

    def find_offline_devices(self) -> list[str]:
        now = datetime.now(timezone.utc)
        return [
            dev_id
            for dev_id, ts in self._last_seen.items()
            if (now - ts).total_seconds() > self.offline_timeout_seconds
        ]
