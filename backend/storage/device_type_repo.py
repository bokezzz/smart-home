"""M5.1 设备类型与能力元数据仓储（归属：组员 1）。

三层配置驱动模型的第一层：``furniture_types`` 同时保存额定功率、大功率标记、
错峰优先级与能力元数据（``capabilities_json``）。本仓储只做 JSON 编解码与持久化，
能力元数据的合法性由 :class:`backend.models.schemas.CapabilityMeta` 统一校验。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
import json
import sqlite3
from typing import Any

from backend.models.schemas import CapabilityMeta


def _loads_dict(raw: Any) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except (TypeError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def _loads_list(raw: Any) -> list[dict[str, Any]]:
    if not raw:
        return []
    try:
        value = json.loads(raw)
    except (TypeError, ValueError):
        return []
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


def _dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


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


class SQLiteDeviceTypeRepository(DeviceTypeRepository):
    """基于 SQLite 的类型与能力元数据仓储。"""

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
            "power_priority": int(row["power_priority"] or 5),
            "default_size": _loads_dict(row["default_size_json"]),
            "icon": row["icon"] or "",
            "preview_image": row["preview_image"] or "",
            "capabilities": _loads_list(row["capabilities_json"]),
        }

    def list_types(self) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            """
            SELECT type_id, name, category, is_smart, rated_power_w, is_high_power,
                   power_priority, default_size_json, icon, preview_image, capabilities_json
              FROM furniture_types
             ORDER BY type_id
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
            (str(type_id),),
        ).fetchone()
        return None if row is None else self._to_type(row)

    def register_type(self, type_def: dict[str, Any]) -> dict[str, Any]:
        """注册新类型；元数据非法或 type_id 重名时抛出 ``ValueError``。"""
        type_id = str(type_def.get("type_id") or "").strip()
        if not type_id:
            raise ValueError("type_id 不能为空")
        if self.get_type(type_id) is not None:
            raise ValueError(f"类型标识已存在，禁止覆盖: {type_id}")

        name = str(type_def.get("name") or "").strip()
        if not name:
            raise ValueError("name 不能为空")
        category = str(type_def.get("category") or "appliance").strip() or "appliance"

        raw_caps = type_def.get("capabilities") or []
        if not isinstance(raw_caps, list):
            raise ValueError("capabilities 必须为数组")
        capabilities: list[dict[str, Any]] = []
        seen_keys: set[str] = set()
        for item in raw_caps:
            meta = item if isinstance(item, CapabilityMeta) else CapabilityMeta(**item)
            if meta.key in seen_keys:
                raise ValueError(f"能力键名重复: {meta.key}")
            seen_keys.add(meta.key)
            capabilities.append(meta.model_dump(exclude_none=True))

        default_size = type_def.get("default_size")
        if default_size is None:
            default_size = _loads_dict(type_def.get("default_size_json"))
        if not isinstance(default_size, dict):
            raise ValueError("default_size 必须为对象")

        self._conn.execute(
            """
            INSERT INTO furniture_types (
                type_id, name, category, is_smart, rated_power_w, is_high_power,
                power_priority, default_size_json, icon, preview_image, capabilities_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                type_id,
                name,
                category,
                1 if bool(type_def.get("is_smart", False)) else 0,
                float(type_def.get("rated_power_w") or 0.0),
                1 if bool(type_def.get("is_high_power", False)) else 0,
                int(type_def.get("power_priority", 5) or 5),
                _dumps(default_size),
                str(type_def.get("icon") or ""),
                str(type_def.get("preview_image") or ""),
                _dumps(capabilities),
            ),
        )
        self._conn.commit()
        created = self.get_type(type_id)
        assert created is not None
        return created
