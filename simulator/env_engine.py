"""M10.2 环境与季节物理模拟引擎（归属：组员 2）。"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


class EnvironmentEngine:
    def __init__(self) -> None:
        self.season: str = "summer"
        self.outdoor_temp: float = 34.5
        self.rooms: dict[str, dict[str, Any]] = {
            "room-living": {"room_id": "room-living", "temp": 31.5, "humidity": 74, "illuminance": 160, "occupancy": True},
        }

    def override_env(self, *, season: str | None = None, outdoor_temp: float | None = None, room_patch: dict[str, Any] | None = None) -> dict[str, Any]:
        if season is not None:
            self.season = season
        if outdoor_temp is not None:
            self.outdoor_temp = outdoor_temp
        if room_patch and "room_id" in room_patch:
            rid = room_patch["room_id"]
            self.rooms.setdefault(rid, {"room_id": rid}).update(room_patch)
        return self.snapshot()

    def snapshot(self) -> dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        return {
            "season": self.season,
            "outdoor_temp": self.outdoor_temp,
            "rooms": [{**r, "updated_at": now} for r in self.rooms.values()],
        }
