"""M4.3 家具物品仓储及 SQLite 实现（归属：组长，遵循 R08 职责纯粹原则：仅负责结构化持久化）。"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timezone
import json
import sqlite3
from typing import Any
import uuid


class FurnitureRepository(ABC):
    @abstractmethod
    def list_furniture(
        self,
        room_id: str | None = None,
        category: str | None = None,
        q: str | None = None,
    ) -> list[dict[str, Any]]:
        """按房间、类别筛选及关键字搜索家具物品。"""

    @abstractmethod
    def create_furniture(self, data: dict[str, Any]) -> dict[str, Any]:
        """新增家具实例；若类型为智能电器，同一事务自动创建绑定设备实例。"""

    @abstractmethod
    def update_furniture(self, furniture_id: str, data: dict[str, Any]) -> dict[str, Any] | None:
        """更新家具坐标、朝向、所属房间或回路。"""

    @abstractmethod
    def delete_furniture(self, furniture_id: str) -> bool:
        """删除家具及级联关联的设备实例。"""

    @abstractmethod
    def bulk_create_furniture(self, items: list[dict[str, Any]]) -> int:
        """事务批量导入结构化家具列表，返回成功导入条数。"""


class SQLiteFurnitureRepository(FurnitureRepository):
    """基于 SQLite 的家具与关联设备持久化实现。"""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    @staticmethod
    def _default_circuit_for(category: str) -> str:
        if category == "kitchen":
            return "kitchen"
        if category == "climate":
            return "ac"
        return "general"

    def _row_to_dict(self, r: sqlite3.Row) -> dict[str, Any]:
        return {
            "furniture_id": r["furniture_id"],
            "type_id": r["type_id"],
            "category": r["category"],
            "is_smart": bool(r["is_smart"]),
            "rated_power_w": r["rated_power_w"],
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

    def list_furniture(
        self,
        room_id: str | None = None,
        category: str | None = None,
        q: str | None = None,
    ) -> list[dict[str, Any]]:
        sql = """
            SELECT f.furniture_id, f.type_id, ft.category, ft.is_smart, ft.rated_power_w,
                   f.room_id, f.name, f.x, f.y, f.z, f.rotation, f.extra_json,
                   d.device_id, d.circuit, d.online, d.current_power_w
            FROM furniture f
            JOIN furniture_types ft ON ft.type_id = f.type_id
            LEFT JOIN devices d ON d.furniture_id = f.furniture_id
            WHERE 1=1
        """
        params: list[Any] = []
        if room_id:
            sql += " AND f.room_id = ?"
            params.append(room_id)
        if category:
            sql += " AND ft.category = ?"
            params.append(category)
        if q:
            sql += " AND (f.name LIKE ? OR ft.name LIKE ?)"
            like_q = f"%{q}%"
            params.extend([like_q, like_q])
        sql += " ORDER BY f.furniture_id"
        rows = self.conn.execute(sql, params).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def get_furniture(self, furniture_id: str) -> dict[str, Any] | None:
        row = self.conn.execute(
            """
            SELECT f.furniture_id, f.type_id, ft.category, ft.is_smart, ft.rated_power_w,
                   f.room_id, f.name, f.x, f.y, f.z, f.rotation, f.extra_json,
                   d.device_id, d.circuit, d.online, d.current_power_w
            FROM furniture f
            JOIN furniture_types ft ON ft.type_id = f.type_id
            LEFT JOIN devices d ON d.furniture_id = f.furniture_id
            WHERE f.furniture_id = ?
            """,
            (furniture_id,),
        ).fetchone()
        return self._row_to_dict(row) if row else None

    def _insert_one_in_tx(self, data: dict[str, Any]) -> str:
        type_id = str(data["type_id"])
        ft = self.conn.execute(
            "SELECT type_id, name, category, is_smart FROM furniture_types WHERE type_id = ?",
            (type_id,),
        ).fetchone()
        if ft is None:
            raise ValueError(f"未知的家具/设备类型: {type_id}")

        furn_id = str(data.get("furniture_id") or f"furn-{uuid.uuid4().hex[:8]}")
        name = str(data.get("name") or ft["name"])
        room_id = data.get("room_id")
        x = float(data.get("x", 0.0) or 0.0)
        y = float(data.get("y", 0.0) or 0.0)
        z = float(data.get("z", 0.0) or 0.0)
        rotation = float(data.get("rotation", 0.0) or 0.0)
        extra = data.get("extra", {})

        self.conn.execute(
            """
            INSERT INTO furniture (furniture_id, type_id, room_id, name, x, y, z, rotation, extra_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (furn_id, type_id, room_id, name, x, y, z, rotation, json.dumps(extra, ensure_ascii=False)),
        )

        if bool(ft["is_smart"]):
            now_iso = datetime.now(timezone.utc).isoformat()
            dev_id = str(data.get("device_id") or f"dev-{uuid.uuid4().hex[:8]}")
            circuit = str(data.get("circuit") or self._default_circuit_for(ft["category"]))
            init_state = {"power": False, "power_w": 0}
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
                    furn_id,
                    room_id,
                    type_id,
                    name,
                    circuit,
                    json.dumps(init_state, ensure_ascii=False),
                    now_iso,
                    now_iso,
                ),
            )
        return furn_id

    def create_furniture(self, data: dict[str, Any]) -> dict[str, Any]:
        with self.conn:
            furn_id = self._insert_one_in_tx(data)
        created = self.get_furniture(furn_id)
        assert created is not None
        return created

    def update_furniture(self, furniture_id: str, data: dict[str, Any]) -> dict[str, Any] | None:
        existing = self.get_furniture(furniture_id)
        if existing is None:
            return None

        name = str(data.get("name", existing["name"]))
        room_id = data.get("room_id", existing["room_id"])
        x = float(data.get("x", existing["x"]))
        y = float(data.get("y", existing["y"]))
        z = float(data.get("z", existing["z"]))
        rotation = float(data.get("rotation", existing["rotation"]))
        extra = data.get("extra", existing["extra"])
        circuit = data.get("circuit", existing["circuit"])

        now_iso = datetime.now(timezone.utc).isoformat()
        with self.conn:
            self.conn.execute(
                """
                UPDATE furniture
                SET room_id = ?, name = ?, x = ?, y = ?, z = ?, rotation = ?, extra_json = ?
                WHERE furniture_id = ?
                """,
                (room_id, name, x, y, z, rotation, json.dumps(extra, ensure_ascii=False), furniture_id),
            )
            if existing["device_id"]:
                self.conn.execute(
                    "UPDATE devices SET room_id = ?, name = ?, circuit = ?, updated_at = ? WHERE furniture_id = ?",
                    (room_id, name, circuit or "general", now_iso, furniture_id),
                )
        return self.get_furniture(furniture_id)

    def delete_furniture(self, furniture_id: str) -> bool:
        with self.conn:
            cur = self.conn.execute("DELETE FROM furniture WHERE furniture_id = ?", (furniture_id,))
        return cur.rowcount > 0

    def bulk_create_furniture(self, items: list[dict[str, Any]]) -> int:
        with self.conn:
            count = 0
            for item in items:
                self._insert_one_in_tx(item)
                count += 1
        return count
