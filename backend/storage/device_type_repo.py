"""M5.1 设备类型与能力元数据仓储（三层配置驱动核心）。"""

from __future__ import annotations

from abc import ABC, abstractmethod
import json
import sqlite3
from typing import Any


class DeviceTypeRepository(ABC):
    @abstractmethod
    def list_types(self) -> list[dict[str, Any]]:
        """获取全部家具/设备类型模板与 capabilities 元数据。"""

    @abstractmethod
    def get_type(self, type_id: str) -> dict[str, Any] | None:
        """按 type_id 查询单个类型的能力定义。"""

    @abstractmethod
    def register_type(self, type_def: dict[str, Any]) -> dict[str, Any]:
        """配置化注册新设备类型，无需修改控制层与前端核心代码。"""


def _loads(raw: Any, fallback: Any) -> Any:
    if not raw:
        return fallback
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return fallback


class SQLiteDeviceTypeRepository(DeviceTypeRepository):
    """furniture_types 表的 SQLite 实现。"""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    @staticmethod
    def _to_type(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "type_id": row["type_id"],
            "name": row["name"],
            "category": row["category"],
            "is_smart": bool(row["is_smart"]),
            "rated_power_w": float(row["rated_power_w"] or 0.0),
            "is_high_power": bool(row["is_high_power"]),
            "power_priority": int(row["power_priority"] if row["power_priority"] is not None else 5),
            "default_size": _loads(row["default_size_json"], {}),
            "icon": row["icon"] or "",
            "preview_image": row["preview_image"] or "",
            "capabilities": _loads(row["capabilities_json"], []),
        }

    def list_types(self) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            """
            SELECT type_id, name, category, is_smart, rated_power_w, is_high_power,
                   power_priority, default_size_json, icon, preview_image, capabilities_json
              FROM furniture_types
             ORDER BY category, type_id
            """
        ).fetchall()
        return [self._to_type(row) for row in rows]

    def get_type(self, type_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            """
            SELECT type_id, name, category, is_smart, rated_power_w, is_high_power,
                   power_priority, default_size_json, icon, preview_image, capabilities_json
              FROM furniture_types
             WHERE type_id = ?
            """,
            (type_id,),
        ).fetchone()
        return None if row is None else self._to_type(row)

    def register_type(self, type_def: dict[str, Any]) -> dict[str, Any]:
        type_id = str(type_def.get("type_id") or "").strip()
        if not type_id:
            raise ValueError("type_id 不能为空")
        if self.get_type(type_id) is not None:
            raise ValueError(f"设备类型已存在: {type_id}")

        capabilities = type_def.get("capabilities") or []
        if not isinstance(capabilities, list):
            raise ValueError("capabilities 必须为数组")
        for cap in capabilities:
            if not isinstance(cap, dict) or not cap.get("key") or not cap.get("data_type"):
                raise ValueError("能力元数据缺少 key 或 data_type")
            if cap["data_type"] == "number":
                min_v, max_v = cap.get("min"), cap.get("max")
                if min_v is None or max_v is None or float(min_v) >= float(max_v):
                    raise ValueError(f"数值型能力 {cap['key']} 必须提供合法的 min < max 范围")

        default_size = type_def.get("default_size") or {"width": 0.5, "depth": 0.5, "height": 0.5}
        self._conn.execute(
            """
            INSERT INTO furniture_types (
                type_id, name, category, is_smart, rated_power_w, is_high_power,
                power_priority, default_size_json, icon, preview_image, capabilities_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                type_id,
                str(type_def.get("name") or type_id),
                str(type_def.get("category") or "appliance"),
                1 if type_def.get("is_smart", True) else 0,
                float(type_def.get("rated_power_w", 0.0) or 0.0),
                1 if type_def.get("is_high_power", False) else 0,
                int(type_def.get("power_priority", 5) if type_def.get("power_priority") is not None else 5),
                json.dumps(default_size, ensure_ascii=False),
                str(type_def.get("icon") or ""),
                str(type_def.get("preview_image") or ""),
                json.dumps(capabilities, ensure_ascii=False),
            ),
        )
        self._conn.commit()
        created = self.get_type(type_id)
        assert created is not None
        return created
