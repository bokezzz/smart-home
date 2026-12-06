"""M4.2 房间与平面图仓储及 SQLite 实现（归属：组长，严格遵守 R01 单一数据源约定）。"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timezone
import json
import sqlite3
from typing import Any
import uuid


class FloorplanRepository(ABC):
    @abstractmethod
    def get_floorplan(self) -> dict[str, Any]:
        """读取建筑结构 JSON 并拼接 rooms / furniture 关系表最新数据返回（统一米制坐标）。"""

    @abstractmethod
    def save_floorplan(self, payload: dict[str, Any]) -> dict[str, Any]:
        """在同一事务中保存建筑结构 JSON（墙体/门窗），并对房间与家具按 ID 增量更新（禁止清空重建以保留设备绑定）。"""

    @abstractmethod
    def list_rooms(self) -> list[dict[str, Any]]:
        """获取全部房间列表。"""

    @abstractmethod
    def create_room(self, room_data: dict[str, Any]) -> dict[str, Any]:
        """新建房间记录。"""


class SQLiteFloorplanRepository(FloorplanRepository):
    """基于 SQLite 的空间与平面图持久化实现。"""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def _default_floorplan_row(self) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT floorplan_id, name, data_json, updated_at FROM floorplans ORDER BY updated_at DESC LIMIT 1"
        ).fetchone()

    def list_rooms(self) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT room_id, floorplan_id, floor_id, name, area, polygon_json FROM rooms ORDER BY room_id"
        ).fetchall()
        return [
            {
                "room_id": r["room_id"],
                "floorplan_id": r["floorplan_id"],
                "floor_id": r["floor_id"],
                "name": r["name"],
                "area": r["area"],
                "polygon": json.loads(r["polygon_json"] or "[]"),
            }
            for r in rows
        ]

    def create_room(self, room_data: dict[str, Any]) -> dict[str, Any]:
        fp = self._default_floorplan_row()
        floorplan_id = room_data.get("floorplan_id") or (fp["floorplan_id"] if fp else "fp-default")
        if fp is None:
            now_iso = datetime.now(timezone.utc).isoformat()
            self.conn.execute(
                "INSERT OR IGNORE INTO floorplans (floorplan_id, name, data_json, updated_at) VALUES (?, ?, ?, ?)",
                (floorplan_id, "默认户型", json.dumps({"unit": "m", "walls": [], "doors": [], "windows": []}), now_iso),
            )
        room_id = room_data.get("room_id") or f"room-{uuid.uuid4().hex[:8]}"
        floor_id = room_data.get("floor_id") or "floor-1"
        name = str(room_data["name"])
        area = float(room_data.get("area", 0.0) or 0.0)
        polygon = room_data.get("polygon", [])
        self.conn.execute(
            "INSERT INTO rooms (room_id, floorplan_id, floor_id, name, area, polygon_json) VALUES (?, ?, ?, ?, ?, ?)",
            (room_id, floorplan_id, floor_id, name, area, json.dumps(polygon, ensure_ascii=False)),
        )
        self.conn.commit()
        return {
            "room_id": room_id,
            "floorplan_id": floorplan_id,
            "floor_id": floor_id,
            "name": name,
            "area": area,
            "polygon": polygon,
        }

    def get_floorplan(self) -> dict[str, Any]:
        fp = self._default_floorplan_row()
        if fp is None:
            structure: dict[str, Any] = {"unit": "m", "width": 12.0, "depth": 10.0, "walls": [], "doors": [], "windows": []}
            floorplan_id = "fp-default"
            name = "未命名户型"
            updated_at = datetime.now(timezone.utc).isoformat()
        else:
            structure = json.loads(fp["data_json"] or "{}")
            floorplan_id = fp["floorplan_id"]
            name = fp["name"]
            updated_at = fp["updated_at"]

        furn_rows = self.conn.execute(
            """
            SELECT f.furniture_id, f.type_id, f.room_id, f.name, f.x, f.y, f.z, f.rotation, f.extra_json,
                   d.device_id, d.circuit, d.online, d.current_power_w
            FROM furniture f
            LEFT JOIN devices d ON d.furniture_id = f.furniture_id
            ORDER BY f.furniture_id
            """
        ).fetchall()
        furniture_list = [
            {
                "furniture_id": r["furniture_id"],
                "type_id": r["type_id"],
                "room_id": r["room_id"],
                "name": r["name"],
                "x": r["x"],
                "y": r["y"],
                "z": r["z"],
                "rotation": r["rotation"],
                "extra": json.loads(r["extra_json"] or "{}"),
                "device_id": r["device_id"],
                "circuit": r["circuit"],
                "online": bool(r["online"]) if r["device_id"] else None,
                "current_power_w": r["current_power_w"] if r["device_id"] else 0.0,
            }
            for r in furn_rows
        ]
        return {
            "floorplan_id": floorplan_id,
            "name": name,
            "updated_at": updated_at,
            "structure": structure,
            "rooms": self.list_rooms(),
            "furniture": furniture_list,
        }

    def save_floorplan(self, payload: dict[str, Any]) -> dict[str, Any]:
        now_iso = datetime.now(timezone.utc).isoformat()
        existing = self._default_floorplan_row()
        floorplan_id = payload.get("floorplan_id") or (existing["floorplan_id"] if existing else "fp-default")
        name = payload.get("name") or (existing["name"] if existing else "自定义户型")
        structure = payload.get("structure")
        if structure is None:
            structure = {
                "unit": payload.get("unit", "m"),
                "width": payload.get("width", 12.0),
                "depth": payload.get("depth", 10.0),
                "walls": payload.get("walls", []),
                "doors": payload.get("doors", []),
                "windows": payload.get("windows", []),
            }

        with self.conn:
            self.conn.execute(
                """
                INSERT INTO floorplans (floorplan_id, name, data_json, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(floorplan_id) DO UPDATE SET
                    name = excluded.name,
                    data_json = excluded.data_json,
                    updated_at = excluded.updated_at
                """,
                (floorplan_id, name, json.dumps(structure, ensure_ascii=False), now_iso),
            )

            # 按 ID 增量更新/新增房间（不清空重建，保护外键与设备关联）
            for room in payload.get("rooms", []):
                r_id = room.get("room_id") or f"room-{uuid.uuid4().hex[:8]}"
                self.conn.execute(
                    """
                    INSERT INTO rooms (room_id, floorplan_id, floor_id, name, area, polygon_json)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(room_id) DO UPDATE SET
                        floor_id = excluded.floor_id,
                        name = excluded.name,
                        area = excluded.area,
                        polygon_json = excluded.polygon_json
                    """,
                    (
                        r_id,
                        floorplan_id,
                        room.get("floor_id") or "floor-1",
                        str(room.get("name", "未命名房间")),
                        float(room.get("area", 0.0) or 0.0),
                        json.dumps(room.get("polygon", []), ensure_ascii=False),
                    ),
                )

            # 按 ID 增量更新或新增家具（不清空重建，保留 devices 绑定与历史日志）
            for item in payload.get("furniture", []):
                f_id = item.get("furniture_id") or f"furn-{uuid.uuid4().hex[:8]}"
                exists = self.conn.execute(
                    "SELECT 1 FROM furniture WHERE furniture_id = ?", (f_id,)
                ).fetchone()
                if exists:
                    self.conn.execute(
                        """
                        UPDATE furniture
                        SET room_id = ?, name = ?, x = ?, y = ?, z = ?, rotation = ?, extra_json = ?
                        WHERE furniture_id = ?
                        """,
                        (
                            item.get("room_id"),
                            str(item.get("name", "")),
                            float(item.get("x", 0.0) or 0.0),
                            float(item.get("y", 0.0) or 0.0),
                            float(item.get("z", 0.0) or 0.0),
                            float(item.get("rotation", 0.0) or 0.0),
                            json.dumps(item.get("extra", {}), ensure_ascii=False),
                            f_id,
                        ),
                    )
                    self.conn.execute(
                        "UPDATE devices SET room_id = ?, name = ?, updated_at = ? WHERE furniture_id = ?",
                        (item.get("room_id"), str(item.get("name", "")), now_iso, f_id),
                    )
                elif item.get("type_id"):
                    ft = self.conn.execute(
                        "SELECT name, category, is_smart FROM furniture_types WHERE type_id = ?",
                        (item["type_id"],),
                    ).fetchone()
                    if ft is None:
                        continue
                    f_name = str(item.get("name") or ft["name"])
                    self.conn.execute(
                        """
                        INSERT INTO furniture (furniture_id, type_id, room_id, name, x, y, z, rotation, extra_json)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            f_id,
                            item["type_id"],
                            item.get("room_id"),
                            f_name,
                            float(item.get("x", 0.0) or 0.0),
                            float(item.get("y", 0.0) or 0.0),
                            float(item.get("z", 0.0) or 0.0),
                            float(item.get("rotation", 0.0) or 0.0),
                            json.dumps(item.get("extra", {}), ensure_ascii=False),
                        ),
                    )
                    if bool(ft["is_smart"]):
                        dev_id = str(item.get("device_id") or f"dev-{uuid.uuid4().hex[:8]}")
                        default_circuit = (
                            "kitchen"
                            if ft["category"] == "kitchen"
                            else ("ac" if ft["category"] == "climate" else "general")
                        )
                        self.conn.execute(
                            """
                            INSERT INTO devices (
                                device_id, furniture_id, room_id, type_id, name, circuit,
                                online, current_power_w, state_json, last_seen_at, updated_at
                            )
                            VALUES (?, ?, ?, ?, ?, ?, 1, 0, ?, ?, ?)
                            """,
                            (
                                dev_id,
                                f_id,
                                item.get("room_id"),
                                item["type_id"],
                                f_name,
                                str(item.get("circuit") or default_circuit),
                                json.dumps({"power": False, "power_w": 0}, ensure_ascii=False),
                                now_iso,
                                now_iso,
                            ),
                        )

        return self.get_floorplan()
