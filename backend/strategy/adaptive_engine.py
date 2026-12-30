"""M8.3 E1 环境自适应与冲突仲裁引擎（归属：组员 2）。

核心职责：
1. 根据房间光照、湿度、人体存在状态触发自动开灯、高湿除湿、无人关闭；
2. 明确多目标冲突仲裁优先级：烟雾/安全（100）> 手动接管 > 除湿舒适（90）> 光照补光（60）> 无人节能（30）；
3. 维护房间级“手动接管让位窗口”（用户手动操作后自动策略暂停 N 分钟，支持主动释放）。

设计约束（AGENTS.md 第 2 节）：
- 本引擎只回答“该做什么”，输出**建议动作列表**（`deviceId` + `capability` + `value` + `priority`），
  实际下发由控制层 `CommandDispatcher` 完成，本层不写 SQL、不发 HTTP；
- 阈值全部来自 `adaptive_configs.rules`（`config` 入参），未配置时用 `DEFAULT_RULES` 兜底，
  阈值文本不写死在判定分支里。
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

#: E1 默认阈值（可被 `adaptive_configs.rules` 覆盖）
DEFAULT_RULES: dict[str, Any] = {
    "low_light_lux": 100,  # R1：低于该照度补光
    "high_humidity_pct": 80,  # R2：高于该湿度除湿
    "unoccupied_off_minutes": 10,  # R3：持续无人多久后关闭
    "light_brightness": 60,  # 补光亮度（%）
    "light_window_hours": [18, 24],  # R1 生效时段（含起点、不含终点；24 表示当日 24 点）
    "dry_mode": "dry",  # 除湿模式值
}

#: 仲裁优先级（数字越大越优先）
PRIORITY_SMOKE = 100
PRIORITY_HUMIDITY = 90
PRIORITY_LIGHT = 60
PRIORITY_UNOCCUPIED = 30

_LIGHT_PREFIXES = ("light", "lamp", "bulb")
_AC_PREFIXES = ("ac", "air")


def _type_id(device: dict[str, Any]) -> str:
    return str(device.get("type_id") or "").lower()


def _find_device(devices: list[dict[str, Any]], prefixes: tuple[str, ...]) -> dict[str, Any] | None:
    for dev in devices:
        if _type_id(dev).startswith(prefixes):
            return dev
    return None


def _capability_keys(device: dict[str, Any]) -> set[str]:
    keys: set[str] = set()
    for cap in device.get("capabilities") or []:
        if isinstance(cap, dict):
            key = cap.get("key") or cap.get("capability")
            if key:
                keys.add(str(key))
        elif isinstance(cap, str):
            keys.add(cap)
    return keys


def _state(device: dict[str, Any]) -> dict[str, Any]:
    raw = device.get("state") or device.get("state_json") or {}
    return raw if isinstance(raw, dict) else {}


def _is_power_on(device: dict[str, Any]) -> bool:
    return bool(_state(device).get("power"))


def _action(
    device: dict[str, Any],
    capability: str,
    value: Any,
    *,
    rule: str,
    priority: int,
    reason: str,
) -> dict[str, Any]:
    return {
        "deviceId": device.get("device_id"),
        "capability": capability,
        "value": value,
        "rule": rule,
        "priority": priority,
        "reason": reason,
    }


class AdaptiveEngine:
    def __init__(self, override_minutes: int = 30) -> None:
        self.override_minutes = override_minutes
        self._manual_overrides: dict[str, datetime] = {}
        #: 房间持续无人起始时刻，用于 R3“无人 N 分钟”判定
        self._unoccupied_since: dict[str, datetime] = {}

    # ------------------------------------------------------------------ 手动接管

    def mark_manual_override(self, room_id: str) -> datetime:
        until = datetime.now(timezone.utc) + timedelta(minutes=self.override_minutes)
        self._manual_overrides[room_id] = until
        return until

    # 与控制层/路由层保持兼容的公开别名
    record_manual_override = mark_manual_override

    def release_manual_override(self, room_id: str) -> None:
        self._manual_overrides.pop(room_id, None)

    def mark_room_occupied(self, room_id: str) -> None:
        """检测到房间有人时清除持续无人计时，避免随后误触发 E1 无人节能关闭。"""
        if room_id:
            self._unoccupied_since.pop(room_id, None)

    def mark_room_unoccupied(self, room_id: str, now: datetime | None = None) -> None:
        """房间切为无人时开始记录无人起始时刻（已存在时保持原起点）。"""
        if room_id and room_id not in self._unoccupied_since:
            self._unoccupied_since[room_id] = now or datetime.now(timezone.utc)

    def get_unoccupied_since(self) -> dict[str, str]:
        return {room_id: since.isoformat() for room_id, since in self._unoccupied_since.items()}

    def is_overridden(self, room_id: str) -> bool:
        until = self._manual_overrides.get(room_id)
        if until is None:
            return False
        if datetime.now(timezone.utc) >= until:
            self._manual_overrides.pop(room_id, None)
            return False
        return True

    def get_active_overrides(self, now: datetime | None = None) -> dict[str, dict[str, str]]:
        """返回当前仍在有效期内的房间手动接管快照，安全清理已过期条目（避免迭代期修改字典）。"""
        moment = now or datetime.now(timezone.utc)
        active: dict[str, dict[str, str]] = {}
        expired: list[str] = []
        for room_id, until in list(self._manual_overrides.items()):
            if moment >= until:
                expired.append(room_id)
            else:
                active[room_id] = {"until": until.isoformat(), "reason": "手动接管让位窗口"}
        for room_id in expired:
            self._manual_overrides.pop(room_id, None)
        return active

    # ------------------------------------------------------------------ 规则评估

    def evaluate_room(
        self,
        room_env: dict[str, Any],
        config: dict[str, Any],
        *,
        devices: list[dict[str, Any]] | None = None,
        now: datetime | None = None,
    ) -> list[dict[str, Any]]:
        """返回该房间的建议动作列表（按优先级从高到低）。

        :param room_env: 房间环境快照（`room_id`/`temp`/`humidity`/`illuminance`/`occupancy`，可选 `smoke`）
        :param config: `adaptive_configs` 记录或其中的 `rules` 字典
        :param devices: 该房间内的设备（缺省时无法生成设备级动作，返回空列表）
        :param now: 注入当前时间，便于测试与回放
        """
        room_id = str(room_env.get("room_id") or "")
        if not room_id or self.is_overridden(room_id):
            return []
        if not devices:
            return []

        rules = self._resolve_rules(config)
        moment = now or datetime.now(timezone.utc)
        occupied = bool(room_env.get("occupancy"))

        if room_env.get("smoke"):
            return self._smoke_interlock(devices)

        if not occupied:
            return self._unoccupied_actions(room_id, devices, rules, moment)

        self._unoccupied_since.pop(room_id, None)
        actions: list[dict[str, Any]] = []
        actions.extend(self._humidity_actions(room_env, devices, rules))
        actions.extend(self._light_actions(room_env, devices, rules, moment))
        actions.sort(key=lambda a: a["priority"], reverse=True)
        return actions

    # ------------------------------------------------------------------ 规则实现

    @staticmethod
    def _resolve_rules(config: dict[str, Any] | None) -> dict[str, Any]:
        rules = dict(DEFAULT_RULES)
        if isinstance(config, dict):
            candidate = config.get("rules") if isinstance(config.get("rules"), dict) else config
            if isinstance(candidate, dict):
                for key, value in candidate.items():
                    if key in DEFAULT_RULES:
                        rules[key] = value
        return rules

    def _smoke_interlock(self, devices: list[dict[str, Any]]) -> list[dict[str, Any]]:
        actions: list[dict[str, Any]] = []
        for dev in devices:
            if "power" not in _capability_keys(dev) or not _is_power_on(dev):
                continue
            actions.append(
                _action(
                    dev,
                    "power",
                    False,
                    rule="E1-R5",
                    priority=PRIORITY_SMOKE,
                    reason="烟雾报警联动：立即切断该房间可控电器电源",
                )
            )
        return actions

    def _unoccupied_actions(
        self,
        room_id: str,
        devices: list[dict[str, Any]],
        rules: dict[str, Any],
        now: datetime,
    ) -> list[dict[str, Any]]:
        since = self._unoccupied_since.get(room_id)
        if since is None:
            self._unoccupied_since[room_id] = now
            return []
        minutes = float(rules.get("unoccupied_off_minutes", 10) or 0)
        if (now - since) < timedelta(minutes=minutes):
            return []
        actions = []
        for dev in devices:
            if "power" not in _capability_keys(dev) or not _is_power_on(dev):
                continue
            actions.append(
                _action(
                    dev,
                    "power",
                    False,
                    rule="E1-R3",
                    priority=PRIORITY_UNOCCUPIED,
                    reason=f"房间持续无人超过 {minutes:g} 分钟，节能关闭",
                )
            )
        return actions

    @staticmethod
    def _humidity_actions(
        room_env: dict[str, Any],
        devices: list[dict[str, Any]],
        rules: dict[str, Any],
    ) -> list[dict[str, Any]]:
        threshold = float(rules.get("high_humidity_pct", 80) or 80)
        humidity = float(room_env.get("humidity") or 0.0)
        if humidity <= threshold:
            return []
        ac = _find_device(devices, _AC_PREFIXES)
        if ac is None or not bool(ac.get("online", True)):
            return []
        if "mode" not in _capability_keys(ac):
            return []
        if _state(ac).get("mode") == "heat":
            return []  # 冬季制热模式下不切除湿，避免与温控目标冲突
        return [
            _action(
                ac,
                "mode",
                rules.get("dry_mode", "dry"),
                rule="E1-R2",
                priority=PRIORITY_HUMIDITY,
                reason=f"湿度 {humidity:.0f}% 高于 {threshold:g}%，切换除湿模式",
            )
        ]

    @staticmethod
    def _light_actions(
        room_env: dict[str, Any],
        devices: list[dict[str, Any]],
        rules: dict[str, Any],
        now: datetime,
    ) -> list[dict[str, Any]]:
        if not AdaptiveEngine._in_light_window(now, rules.get("light_window_hours")):
            return []
        threshold = float(rules.get("low_light_lux", 100) or 100)
        illuminance = float(room_env.get("illuminance") or 0.0)
        if illuminance >= threshold:
            return []
        light = _find_device(devices, _LIGHT_PREFIXES)
        if light is None:
            return []
        keys = _capability_keys(light)
        brightness = int(rules.get("light_brightness", 60) or 60)
        actions: list[dict[str, Any]] = []
        state = _state(light)
        if "power" in keys and not state.get("power"):
            actions.append(
                _action(
                    light,
                    "power",
                    True,
                    rule="E1-R1",
                    priority=PRIORITY_LIGHT,
                    reason=f"照度 {illuminance:.0f} lux 低于 {threshold:g} lux 且有人，自动补光",
                )
            )
        if "brightness" in keys and int(state.get("brightness", 0) or 0) != brightness:
            actions.append(
                _action(
                    light,
                    "brightness",
                    brightness,
                    rule="E1-R1",
                    priority=PRIORITY_LIGHT,
                    reason=f"补光亮度按配置设为 {brightness}%",
                )
            )
        return actions

    @staticmethod
    def _in_light_window(now: datetime, window: Any) -> bool:
        if not isinstance(window, (list, tuple)) or len(window) != 2:
            return True
        try:
            start, end = int(window[0]), int(window[1])
        except (TypeError, ValueError):
            return True
        hour = now.hour
        if start <= end:
            return start <= hour < end
        return hour >= start or hour < end
