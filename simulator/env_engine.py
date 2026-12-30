"""M10.2 环境与季节物理模拟引擎（归属：组员 2）。

在设备层内部维护"5 个房间 + 室外"的物理环境，并按上报周期演进（R09 第 ④ 项）：
    - 空调制冷/制热运行时，室温每个周期向 `target_temp` 步进 0.3~0.5℃（默认 0.4℃）；
    - 无空调调节时，室温向室外温度缓慢漂移（自然散热/得热），避免环境数据"死值"。

本引擎不感知用户与房间归属语义，只做物理量演进；
"夏季该设 26℃"这类规则在策略层 `backend/strategy/thermal_policy.py`。
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

#: 演示初始环境：夏季高温，客厅闷热、卫生间高湿（可触发 E1 除湿规则）
INITIAL_ROOMS: dict[str, dict[str, Any]] = {
    "room-living": {"temp": 31.5, "humidity": 74.0, "illuminance": 160.0, "occupancy": True},
    "room-kitchen": {"temp": 32.8, "humidity": 62.0, "illuminance": 420.0, "occupancy": True},
    "room-bath": {"temp": 30.4, "humidity": 88.0, "illuminance": 300.0, "occupancy": False},
    "room-master": {"temp": 30.9, "humidity": 58.0, "illuminance": 90.0, "occupancy": False},
    "room-study": {"temp": 31.6, "humidity": 55.0, "illuminance": 520.0, "occupancy": True},
}

#: 每次 tick 室温向目标温度步进的幅度（℃），对应 R09「0.3~0.5℃」
DEFAULT_STEP_C = 0.4
#: 无空调时的自然漂移系数（相对室外温差的比例）
DRIFT_RATIO = 0.02


class EnvironmentEngine:
    """房间热湿环境与季节参数模拟。"""

    def __init__(self) -> None:
        self.season: str = "summer"
        self.outdoor_temp: float = 34.5
        self.rooms: dict[str, dict[str, Any]] = {
            rid: {"room_id": rid, **reading} for rid, reading in INITIAL_ROOMS.items()
        }

    # ---------------------------------------------------------------- 演示调参

    def override_env(
        self,
        *,
        season: str | None = None,
        outdoor_temp: float | None = None,
        room_patch: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """答辩现场调参入口（`POST /sim/env/override`）。

        `room_patch` 支持两种写法：
            {"room_id": "room-living", "temp": 18.0, ...}        单房间
            {"rooms": {"room-living": {"temp": 18.0}}}            多房间
        """
        if season is not None:
            self.season = season
        if outdoor_temp is not None:
            self.outdoor_temp = float(outdoor_temp)

        if room_patch:
            if "rooms" in room_patch and isinstance(room_patch["rooms"], dict):
                for rid, patch in room_patch["rooms"].items():
                    self._patch_room(str(rid), patch)
            elif "room_id" in room_patch:
                rid = str(room_patch["room_id"])
                self._patch_room(rid, room_patch)
        return self.snapshot()

    def set_room(self, room_id: str, **fields: Any) -> None:
        self._patch_room(room_id, fields)

    @staticmethod
    def _default_occupied(room_id: str) -> bool:
        """主要生活区默认初始化为有人，避免多房间大户型或重启后被 E1 无人节能误关。"""
        lowered = room_id.lower()
        return any(
            keyword in lowered
            for keyword in ("living", "lounge", "dining", "study", "kitchen", "master")
        )

    def sync_rooms(self, room_ids: list[str]) -> list[str]:
        """按当前活跃户型的房间列表对齐环境引擎，避免切换户型后继续上报旧房间触发外键报错。"""
        clean_ids = [str(rid).strip() for rid in room_ids if str(rid).strip()]
        if not clean_ids:
            return list(self.rooms.keys())
        next_rooms: dict[str, dict[str, Any]] = {}
        for idx, rid in enumerate(clean_ids):
            if rid in self.rooms:
                next_rooms[rid] = self.rooms[rid]
            elif rid in INITIAL_ROOMS:
                next_rooms[rid] = {"room_id": rid, **INITIAL_ROOMS[rid]}
            else:
                next_rooms[rid] = {
                    "room_id": rid,
                    "temp": round(28.5 + (idx % 3) * 0.6, 1),
                    "humidity": float(58 + (idx % 4) * 5),
                    "illuminance": float(180 + (idx % 5) * 60),
                    "occupancy": self._default_occupied(rid),
                }
        if not any(bool(room.get("occupancy")) for room in next_rooms.values()):
            first_id = clean_ids[0]
            next_rooms[first_id]["occupancy"] = True
        self.rooms = next_rooms
        return list(self.rooms.keys())

    # ---------------------------------------------------------------- 物理演进

    def tick(self, running_acs: list[dict[str, Any]] | None = None, step_c: float = DEFAULT_STEP_C) -> None:
        """推进一个上报周期的环境演进。

        `running_acs`：[{"room_id": "room-living", "mode": "cool", "target_temp": 26}]
        """
        conditioned: set[str] = set()
        for ac in running_acs or []:
            room_id = str(ac.get("room_id") or "")
            room = self.rooms.get(room_id)
            target = ac.get("target_temp")
            if room is None or target is None or ac.get("mode") not in ("cool", "heat"):
                continue
            conditioned.add(room_id)
            current = float(room.get("temp") or 0.0)
            target = float(target)
            if abs(target - current) <= step_c:
                room["temp"] = round(target, 2)
            else:
                direction = step_c if target > current else -step_c
                room["temp"] = round(current + direction, 2)

        for room_id, room in self.rooms.items():
            if room_id in conditioned:
                continue
            current = float(room.get("temp") or 0.0)
            drift = (self.outdoor_temp - current) * DRIFT_RATIO
            room["temp"] = round(current + drift, 2)

    # ---------------------------------------------------------------- 输出

    def room_reading(self, room_id: str) -> dict[str, Any] | None:
        room = self.rooms.get(room_id)
        return None if room is None else dict(room)

    def snapshot(self) -> dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        return {
            "season": self.season,
            "outdoor_temp": self.outdoor_temp,
            "rooms": [{**room, "updated_at": now} for room in self.rooms.values()],
        }

    # ---------------------------------------------------------------- 内部

    def _patch_room(self, room_id: str, patch: dict[str, Any]) -> None:
        allowed = {"temp", "humidity", "illuminance", "occupancy"}
        room = self.rooms.setdefault(room_id, {"room_id": room_id})
        for key, value in patch.items():
            if key in allowed:
                room[key] = value
