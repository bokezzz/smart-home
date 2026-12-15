"""M5.2 设备实例、状态日志、环境日志与规则配置仓储（正式 SQLite 实现，归属：组员 1）。

职责边界（AGENTS.md 第 2 节）：
- 只做持久化存取与 JSON 编解码，不含任何业务判断（过载判定、温控计算等均在策略层）；
- 单一数据源：设备状态以 ``devices.state_json`` + ``devices.current_power_w`` 为准，
  每次状态变更同步追加 ``device_state_logs`` 供 F4 历史曲线使用；
- 规则配置仓储覆盖 ``scenes`` / ``adaptive_configs`` / ``power_safety_configs``，
  读取时若表为空返回内置默认值，保证空库（``seed_empty.sql``）也能运行。

> 说明：早期为避免并行开发冲突，本实现曾放于 ``device_repo_sqlite.py``（组员 2 搭建的
> 过渡文件）；现已按分工约定并入本文件，``device_repo_sqlite.py`` 仅保留兼容重导出。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timezone
import json
import sqlite3
from typing import Any

_DEVICE_SELECT = """
    SELECT d.device_id, d.furniture_id, d.room_id, d.type_id, d.name, d.circuit,
           d.online, d.current_power_w, d.state_json, d.last_seen_at, d.updated_at,
           t.rated_power_w, t.is_high_power, t.power_priority, t.capabilities_json
      FROM devices d
      JOIN furniture_types t ON t.type_id = d.type_id
"""


def utc_now_iso() -> str:
    """统一 UTC ISO 8601 时间戳（与 schema.sql 中 TEXT 时间列一致）。"""
    return datetime.now(timezone.utc).isoformat()


def _loads(raw: Any) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except (TypeError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def _dumps(data: dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def _loads_list(raw: Any) -> list[dict[str, Any]]:
    """解析 furniture_types.capabilities_json（JSON 数组），失败时返回空列表。"""
    if not raw:
        return []
    try:
        value = json.loads(raw)
    except (TypeError, ValueError):
        return []
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


def _to_float(raw: Any) -> float | None:
    if raw is None or raw == "":
        return None
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def _to_int(raw: Any) -> int | None:
    if raw is None or raw == "":
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def _parse_ts(raw: Any) -> datetime | None:
    if not raw:
        return None
    try:
        ts = datetime.fromisoformat(str(raw))
    except ValueError:
        return None
    return ts if ts.tzinfo is not None else ts.replace(tzinfo=timezone.utc)


class DeviceStateRepository(ABC):
    @abstractmethod
    def list_devices(self) -> list[dict[str, Any]]:
        """获取全部设备实例及其最新状态与在线标志。"""

    @abstractmethod
    def get_device(self, device_id: str) -> dict[str, Any] | None:
        """查询单个设备实例。"""

    @abstractmethod
    def update_device_state(
        self,
        device_id: str,
        state_patch: dict[str, Any],
        online: bool = True,
        *,
        source: str = "simulator",
    ) -> dict[str, Any] | None:
        """更新单一数据源设备状态并写入历史状态日志。"""

    @abstractmethod
    def get_state_logs(self, device_id: str, limit: int = 50) -> list[dict[str, Any]]:
        """查询设备状态时间序列日志（供 F4 历史曲线使用）。"""

    @abstractmethod
    def record_command_failure(
        self,
        device_id: str,
        *,
        request_id: str,
        error: str,
        source: str = "command_failed",
    ) -> None:
        """记录一次失败/被拦截的指令（不改写设备状态，仅追加历史日志留痕）。"""

    @abstractmethod
    def set_device_online(self, device_id: str, online: bool) -> None:
        """心跳巡检回写设备在线标志（不改写设备业务状态）。"""

    @abstractmethod
    def save_env_snapshot(self, env_data: dict[str, Any]) -> None:
        """记录房间环境传感快照。"""

    @abstractmethod
    def get_latest_env(self) -> dict[str, Any]:
        """获取最新室内外环境参数。"""


class RuleConfigRepository(ABC):
    @abstractmethod
    def list_scenes(self) -> list[dict[str, Any]]:
        """读取可配置场景列表（回家/离家/睡眠及自定义场景）。"""

    @abstractmethod
    def upsert_scene(self, scene_data: dict[str, Any]) -> dict[str, Any]:
        """新增或修改场景配置（支持现场即兴修改）。"""

    @abstractmethod
    def delete_scene(self, scene_id: str) -> bool:
        """删除自定义场景。"""

    @abstractmethod
    def get_adaptive_config(self) -> dict[str, Any]:
        """读取 E1 环境自适应阈值与冲突优先级配置。"""

    @abstractmethod
    def update_adaptive_config(self, config: dict[str, Any]) -> dict[str, Any]:
        """更新 E1 环境自适应配置。"""

    @abstractmethod
    def get_power_safety_config(self) -> dict[str, Any]:
        """读取居家用电安全阈值与分回路功率上限配置。"""

    @abstractmethod
    def update_power_safety_config(self, config: dict[str, Any]) -> dict[str, Any]:
        """更新居家用电安全阈值与分回路功率上限配置（支持现场即兴修改生效）。"""


class SQLiteDeviceStateRepository(DeviceStateRepository):
    """``DeviceStateRepository`` 的 SQLite 实现。"""

    #: 状态未变化时仍保留一条心跳日志的最小间隔，避免 5s 周期上报把日志表写爆
    LOG_KEEPALIVE_SECONDS: float = 60.0

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    # ------------------------------------------------------------------ 设备

    def list_devices(self) -> list[dict[str, Any]]:
        rows = self._conn.execute(f"{_DEVICE_SELECT} ORDER BY d.device_id").fetchall()
        return [self._to_device(row) for row in rows]

    def get_device(self, device_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(f"{_DEVICE_SELECT} WHERE d.device_id = ?", (device_id,)).fetchone()
        return None if row is None else self._to_device(row)

    def update_device_state(
        self,
        device_id: str,
        state_patch: dict[str, Any],
        online: bool = True,
        *,
        source: str = "simulator",
    ) -> dict[str, Any] | None:
        """合并状态补丁 → 回写单一数据源 → 追加历史日志；设备未登记时返回 None。"""
        row = self._conn.execute("SELECT state_json FROM devices WHERE device_id = ?", (device_id,)).fetchone()
        if row is None:
            return None

        merged = {**_loads(row["state_json"]), **state_patch}
        if merged.get("power") is False:
            merged["power_w"] = 0.0
        elif "power_w" not in merged:
            merged["power_w"] = 0.0
        power_w = _to_float(merged.get("power_w")) or 0.0
        merged["power_w"] = power_w

        now = utc_now_iso()
        self._conn.execute(
            """
            UPDATE devices
               SET state_json = ?, current_power_w = ?, online = ?, last_seen_at = ?, updated_at = ?
             WHERE device_id = ?
            """,
            (_dumps(merged), power_w, 1 if online else 0, now, now, device_id),
        )
        if self._should_append_log(device_id, merged):
            self._conn.execute(
                """
                INSERT INTO device_state_logs (device_id, power_w, state_json, source, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (device_id, power_w, _dumps(merged), source, now),
            )
        self._conn.commit()
        return self.get_device(device_id)

    def get_state_logs(self, device_id: str, limit: int = 50) -> list[dict[str, Any]]:
        """返回按时间升序排列的状态序列（供前端折线图直接绘制）。"""
        rows = self._conn.execute(
            """
            SELECT power_w, state_json, source, created_at
              FROM device_state_logs
             WHERE device_id = ?
             ORDER BY id DESC
             LIMIT ?
            """,
            (device_id, max(1, int(limit))),
        ).fetchall()
        return [
            {
                "device_id": device_id,
                "power_w": _to_float(row["power_w"]) or 0.0,
                "state": _loads(row["state_json"]),
                "source": row["source"],
                "created_at": row["created_at"],
            }
            for row in reversed(rows)
        ]

    def record_command_failure(
        self,
        device_id: str,
        *,
        request_id: str,
        error: str,
        source: str = "command_failed",
    ) -> None:
        """仅追加失败留痕日志；设备状态保持上一次成功值（契约 F4 异常流程 E1/E2）。"""
        row = self._conn.execute(
            "SELECT state_json, current_power_w FROM devices WHERE device_id = ?",
            (device_id,),
        ).fetchone()
        if row is None:
            return
        log_state = {
            **_loads(row["state_json"]),
            "_command_error": str(error or ""),
            "_request_id": str(request_id or ""),
        }
        self._conn.execute(
            """
            INSERT INTO device_state_logs (device_id, power_w, state_json, source, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                device_id,
                _to_float(row["current_power_w"]) or 0.0,
                _dumps(log_state),
                source,
                utc_now_iso(),
            ),
        )
        self._conn.commit()

    def set_device_online(self, device_id: str, online: bool) -> None:
        self._conn.execute(
            "UPDATE devices SET online = ?, updated_at = ? WHERE device_id = ?",
            (1 if online else 0, utc_now_iso(), device_id),
        )
        self._conn.commit()

    # ------------------------------------------------------------------ 环境

    def save_env_snapshot(self, env_data: dict[str, Any]) -> None:
        room_id = env_data.get("room_id")
        if not room_id:
            raise ValueError("环境快照缺少 room_id")
        self._conn.execute(
            """
            INSERT INTO env_logs
                (room_id, season, outdoor_temp, temp, humidity, illuminance, occupancy, sensor_online, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                room_id,
                str(env_data.get("season") or "unknown"),
                _to_float(env_data.get("outdoor_temp")),
                _to_float(env_data.get("temp")),
                _to_float(env_data.get("humidity")),
                _to_float(env_data.get("illuminance")),
                _to_int(env_data.get("occupancy")),
                0 if env_data.get("sensor_online") is False else 1,
                str(env_data.get("created_at") or utc_now_iso()),
            ),
        )
        self._conn.commit()

    def get_latest_env(self) -> dict[str, Any]:
        """每个房间取最新一条环境快照，季节/室外温度取全局最新。"""
        latest = self._conn.execute(
            "SELECT season, outdoor_temp FROM env_logs ORDER BY id DESC LIMIT 1"
        ).fetchone()
        rows = self._conn.execute(
            """
            SELECT e.room_id, r.name AS room_name, e.temp, e.humidity, e.illuminance,
                   e.occupancy, e.sensor_online, e.created_at
              FROM env_logs e
              JOIN rooms r ON r.room_id = e.room_id
             WHERE e.id IN (SELECT MAX(id) FROM env_logs GROUP BY room_id)
             ORDER BY e.room_id
            """
        ).fetchall()
        rooms = [
            {
                "room_id": row["room_id"],
                "room_name": row["room_name"],
                "temp": _to_float(row["temp"]),
                "humidity": _to_float(row["humidity"]),
                "illuminance": _to_float(row["illuminance"]),
                "occupancy": bool(row["occupancy"]) if row["occupancy"] is not None else None,
                "sensor_online": bool(row["sensor_online"]),
                "updated_at": row["created_at"],
            }
            for row in rows
        ]
        return {
            "season": latest["season"] if latest is not None else None,
            "outdoor_temp": _to_float(latest["outdoor_temp"]) if latest is not None else None,
            "rooms": rooms,
        }

    # ------------------------------------------------------------------ 内部

    def _to_device(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "device_id": row["device_id"],
            "furniture_id": row["furniture_id"],
            "room_id": row["room_id"],
            "type_id": row["type_id"],
            "name": row["name"],
            "circuit": row["circuit"],
            "online": bool(row["online"]),
            "rated_power_w": _to_float(row["rated_power_w"]) or 0.0,
            "is_high_power": bool(row["is_high_power"]),
            "power_priority": _to_int(row["power_priority"]) if row["power_priority"] is not None else 5,
            "current_power_w": _to_float(row["current_power_w"]) or 0.0,
            "state": _loads(row["state_json"]),
            "capabilities": _loads_list(row["capabilities_json"]),
            "last_seen_at": row["last_seen_at"],
            "updated_at": row["updated_at"],
        }

    def _should_append_log(self, device_id: str, merged: dict[str, Any]) -> bool:
        last = self._conn.execute(
            """
            SELECT state_json, created_at
              FROM device_state_logs
             WHERE device_id = ?
             ORDER BY id DESC
             LIMIT 1
            """,
            (device_id,),
        ).fetchone()
        if last is None:
            return True
        if str(last["state_json"]) != _dumps(merged):
            return True
        last_ts = _parse_ts(last["created_at"])
        if last_ts is None:
            return True
        return (datetime.now(timezone.utc) - last_ts).total_seconds() >= self.LOG_KEEPALIVE_SECONDS


# ---------------------------------------------------------------------------
# M5.2 规则配置仓储：场景 / E1 自适应阈值 / M9 用电安全阈值
# ---------------------------------------------------------------------------

DEFAULT_ADAPTIVE_CONFIG: dict[str, Any] = {
    "config_id": "env-adaptive",
    "enabled": True,
    "rules": {},
}
DEFAULT_POWER_SAFETY_CONFIG: dict[str, Any] = {
    "config_id": "default",
    "max_total_power_w": 8000.0,
    "warn_ratio": 0.8,
    "high_power_threshold_w": 1000.0,
    "max_concurrent_high_power": 2,
    "stagger_interval_ms": 3000,
    "unattended_cutoff_minutes": 15,
    "circuit_limits": {"kitchen": 4000.0, "ac": 5000.0, "general": 3000.0},
}
_POWER_SAFETY_FIELDS = (
    "max_total_power_w",
    "warn_ratio",
    "high_power_threshold_w",
    "max_concurrent_high_power",
    "stagger_interval_ms",
    "unattended_cutoff_minutes",
)


class SQLiteRuleConfigRepository(RuleConfigRepository):
    """``scenes`` / ``adaptive_configs`` / ``power_safety_configs`` 的 SQLite 实现。

    仅做持久化存取，不含任何业务判断：阈值是否合理、场景能否触发由策略层决定。
    读取时若表为空，返回内置默认配置，保证空库（``seed_empty.sql``）也能演示。
    """

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    # ---- 场景 -----------------------------------------------------------
    @staticmethod
    def _to_scene(row: sqlite3.Row) -> dict[str, Any]:
        config = _loads(row["config_json"])
        return {
            "scene_id": row["scene_id"],
            "name": row["name"],
            "config": config,
            "actions": config.get("actions", []) if isinstance(config, dict) else [],
            "use_dynamic_thermal": bool(config.get("use_dynamic_thermal", False)),
            "auto_stagger_high_power": bool(config.get("auto_stagger_high_power", False)),
            "is_sleep_mode": bool(config.get("is_sleep_mode", False)),
            "condition": config.get("condition"),
            "updated_at": row["updated_at"],
        }

    def list_scenes(self) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT scene_id, name, config_json, updated_at FROM scenes ORDER BY scene_id"
        ).fetchall()
        return [self._to_scene(row) for row in rows]

    def get_scene(self, scene_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT scene_id, name, config_json, updated_at FROM scenes WHERE scene_id = ?",
            (scene_id,),
        ).fetchone()
        return self._to_scene(row) if row is not None else None

    def upsert_scene(self, scene_data: dict[str, Any]) -> dict[str, Any]:
        scene_id = str(scene_data.get("scene_id") or "").strip()
        if not scene_id:
            raise ValueError("scene_id 不能为空")
        name = str(scene_data.get("name") or scene_id)
        config = scene_data.get("config")
        if not isinstance(config, dict):
            config = {
                key: scene_data[key]
                for key in ("actions", "use_dynamic_thermal", "auto_stagger_high_power", "is_sleep_mode", "condition")
                if key in scene_data
            }
        config.setdefault("actions", [])
        now = utc_now_iso()
        self._conn.execute(
            """
            INSERT INTO scenes (scene_id, name, config_json, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(scene_id) DO UPDATE SET
                name = excluded.name,
                config_json = excluded.config_json,
                updated_at = excluded.updated_at
            """,
            (scene_id, name, _dumps(config), now),
        )
        self._conn.commit()
        scene = self.get_scene(scene_id)
        assert scene is not None
        return scene

    def delete_scene(self, scene_id: str) -> bool:
        cursor = self._conn.execute("DELETE FROM scenes WHERE scene_id = ?", (scene_id,))
        self._conn.commit()
        return cursor.rowcount > 0

    # ---- E1 自适应配置 ---------------------------------------------------
    def get_adaptive_config(self) -> dict[str, Any]:
        row = self._conn.execute(
            "SELECT config_id, enabled, rules_json, updated_at FROM adaptive_configs LIMIT 1"
        ).fetchone()
        if row is None:
            return dict(DEFAULT_ADAPTIVE_CONFIG, updated_at=None)
        return {
            "config_id": row["config_id"],
            "enabled": bool(row["enabled"]),
            "rules": _loads(row["rules_json"]),
            "updated_at": row["updated_at"],
        }

    def update_adaptive_config(self, config: dict[str, Any]) -> dict[str, Any]:
        current = self.get_adaptive_config()
        config_id = str(config.get("config_id") or current.get("config_id") or "env-adaptive")
        enabled = bool(config.get("enabled", current.get("enabled", True)))
        rules = config.get("rules")
        if not isinstance(rules, dict):
            rules = _loads(config.get("rules_json", "")) or current.get("rules", {})
        now = utc_now_iso()
        self._conn.execute(
            """
            INSERT INTO adaptive_configs (config_id, enabled, rules_json, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(config_id) DO UPDATE SET
                enabled = excluded.enabled,
                rules_json = excluded.rules_json,
                updated_at = excluded.updated_at
            """,
            (config_id, 1 if enabled else 0, _dumps(rules), now),
        )
        self._conn.commit()
        return self.get_adaptive_config()

    # ---- M9 用电安全配置 -------------------------------------------------
    def get_power_safety_config(self) -> dict[str, Any]:
        row = self._conn.execute(
            """
            SELECT config_id, max_total_power_w, warn_ratio, high_power_threshold_w,
                   max_concurrent_high_power, stagger_interval_ms, unattended_cutoff_minutes,
                   circuit_limits_json, updated_at
              FROM power_safety_configs
             LIMIT 1
            """
        ).fetchone()
        if row is None:
            return dict(DEFAULT_POWER_SAFETY_CONFIG, updated_at=None)
        result: dict[str, Any] = {"config_id": row["config_id"], "updated_at": row["updated_at"]}
        for field in _POWER_SAFETY_FIELDS:
            result[field] = row[field]
        result["circuit_limits"] = {
            str(key): float(value)
            for key, value in _loads(row["circuit_limits_json"]).items()
            if isinstance(value, (int, float))
        }
        return result

    def update_power_safety_config(self, config: dict[str, Any]) -> dict[str, Any]:
        current = self.get_power_safety_config()
        merged: dict[str, Any] = {}
        for field in _POWER_SAFETY_FIELDS:
            value = config.get(field, current.get(field))
            merged[field] = (
                int(value)
                if field in {"max_concurrent_high_power", "stagger_interval_ms", "unattended_cutoff_minutes"}
                else float(value)
            )
        circuit_limits = config.get("circuit_limits")
        if not isinstance(circuit_limits, dict):
            circuit_limits = current.get("circuit_limits", {})
        merged["circuit_limits"] = {str(k): float(v) for k, v in circuit_limits.items()}
        config_id = str(config.get("config_id") or current.get("config_id") or "default")
        now = utc_now_iso()
        self._conn.execute(
            """
            INSERT INTO power_safety_configs (
                config_id, max_total_power_w, warn_ratio, high_power_threshold_w,
                max_concurrent_high_power, stagger_interval_ms, unattended_cutoff_minutes,
                circuit_limits_json, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(config_id) DO UPDATE SET
                max_total_power_w = excluded.max_total_power_w,
                warn_ratio = excluded.warn_ratio,
                high_power_threshold_w = excluded.high_power_threshold_w,
                max_concurrent_high_power = excluded.max_concurrent_high_power,
                stagger_interval_ms = excluded.stagger_interval_ms,
                unattended_cutoff_minutes = excluded.unattended_cutoff_minutes,
                circuit_limits_json = excluded.circuit_limits_json,
                updated_at = excluded.updated_at
            """,
            (
                config_id,
                merged["max_total_power_w"],
                merged["warn_ratio"],
                merged["high_power_threshold_w"],
                merged["max_concurrent_high_power"],
                merged["stagger_interval_ms"],
                merged["unattended_cutoff_minutes"],
                _dumps(merged["circuit_limits"]),
                now,
            ),
        )
        self._conn.commit()
        return self.get_power_safety_config()
