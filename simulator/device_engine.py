"""M10.1 虚拟设备执行引擎（能力校验 + 实时功率模型，归属：组员 2）。

职责边界（AGENTS.md 第 2 节）：设备层只回答"能不能做"——
    - 能力是否被该电器类型支持（来自 `simulator/device_catalog.py` 的元数据配置）；
    - 取值是否落在能力规格区间 / 枚举内；
    - 执行后按功率模型算出实时功率 `power_w`（供上报链路与前端用电曲线展示）。

不做的事：不判断房间归属、不判断用户身份、不做任何用电安全业务判定
（过载拦截在策略层 `backend/strategy/safety_guard.py`）。
"""

from __future__ import annotations

import math
from typing import Any

from simulator.device_catalog import DEVICE_TYPES, rated_power_of


class VirtualDeviceEngine:
    """按配置驱动模拟设备状态变更，并维护实时功率。"""

    def __init__(self) -> None:
        self._states: dict[str, dict[str, Any]] = {}
        self._types: dict[str, str] = {}
        self._rated_power: dict[str, float] = {}
        self._custom_types: dict[str, dict[str, Any]] = {}

    # ---------------------------------------------------------------- 注册与查询

    def _type_meta(self, type_id: str) -> dict[str, Any] | None:
        return DEVICE_TYPES.get(type_id) or self._custom_types.get(type_id)

    def register_dynamic_type(
        self,
        type_id: str,
        rated_power_w: float,
        capabilities: list[dict[str, Any]] | dict[str, Any] | None,
    ) -> None:
        """为运行时动态新增的设备类型注册能力规格，实现新增类型免改模拟器核心代码。"""
        if not type_id or type_id in DEVICE_TYPES:
            return
        specs: dict[str, dict[str, Any]] = {}
        all_readonly = True
        if isinstance(capabilities, dict):
            specs = dict(capabilities)
            all_readonly = False
        elif isinstance(capabilities, list):
            for cap in capabilities:
                if not isinstance(cap, dict) or not cap.get("key"):
                    continue
                if cap.get("writable", True):
                    all_readonly = False
                else:
                    continue
                key = str(cap["key"])
                dtype = str(cap.get("data_type") or cap.get("type") or "")
                if dtype in {"boolean", "bool"}:
                    specs[key] = {"type": "bool"}
                elif dtype == "number":
                    specs[key] = {
                        "type": "number",
                        "min": float(cap.get("min", 0)),
                        "max": float(cap.get("max", 100)),
                        "step": float(cap.get("step", 1)),
                    }
                elif dtype == "enum":
                    specs[key] = {"type": "enum", "options": list(cap.get("options") or [])}
        self._custom_types[type_id] = {
            "name": type_id,
            "rated_power_w": float(rated_power_w or 0.0),
            "power_model": "rated",
            "read_only": all_readonly and bool(capabilities),
            "capabilities": specs,
        }

    def register_device(
        self,
        device_id: str,
        rated_power_w: float | None = None,
        initial_state: dict[str, Any] | None = None,
        *,
        type_id: str | None = None,
        capabilities: list[dict[str, Any]] | dict[str, Any] | None = None,
        preserve_existing: bool = False,
    ) -> None:
        """登记设备（支持幂等更新）。`rated_power_w` 缺省时按类型元数据取额定功率。"""
        resolved_type = type_id or self._types.get(device_id, "")
        if resolved_type and resolved_type not in DEVICE_TYPES and capabilities:
            self.register_dynamic_type(resolved_type, float(rated_power_w or 0.0), capabilities)
        meta = self._type_meta(resolved_type) or {}
        if rated_power_w is None:
            rated = float(meta.get("rated_power_w", rated_power_of(resolved_type)))
        else:
            rated = float(rated_power_w)
        self._types[device_id] = resolved_type
        self._rated_power[device_id] = rated
        if preserve_existing and device_id in self._states:
            state = self._states[device_id]
            for k, v in (initial_state or {}).items():
                state.setdefault(k, v)
        else:
            state = dict(initial_state or {})
            self._states[device_id] = state
        state["power_w"] = self._compute_power(device_id, state)

    def unregister_device(self, device_id: str) -> bool:
        """幂等注销设备。"""
        existed = device_id in self._states
        self._states.pop(device_id, None)
        self._types.pop(device_id, None)
        self._rated_power.pop(device_id, None)
        return existed

    def has_device(self, device_id: str) -> bool:
        return device_id in self._states

    def device_ids(self) -> list[str]:
        return list(self._states)

    def rated_power(self, device_id: str) -> float:
        return float(self._rated_power.get(device_id, 0.0))

    def get_type(self, device_id: str) -> str:
        return self._types.get(device_id, "")

    def capabilities(self, device_id: str) -> dict[str, Any]:
        return dict((self._type_meta(self.get_type(device_id)) or {}).get("capabilities", {}))

    def supports(self, device_id: str, capability: str) -> bool:
        return capability in self.capabilities(device_id)

    def all_states(self) -> dict[str, dict[str, Any]]:
        return {device_id: self.get_state(device_id) for device_id in self._states}

    def get_state(self, device_id: str) -> dict[str, Any]:
        state = self._states.get(device_id)
        if state is None:
            return {}
        snapshot = dict(state)
        snapshot["power_w"] = self._compute_power(device_id, state)
        return snapshot

    # ---------------------------------------------------------------- 执行

    def apply_command(self, device_id: str, capability: str, value: Any) -> dict[str, Any]:
        """校验并执行一条能力变更；不支持/越界时抛 `ValueError`。

        抛出而非静默忽略，是为了让模拟器把"设备拒绝执行"如实反馈给控制层，
        由 `CommandDispatcher` 翻译成 `status="failed"`。
        """
        if device_id not in self._states:
            raise KeyError(f"模拟器未注册设备: {device_id}")

        type_id = self.get_type(device_id)
        type_meta = self._type_meta(type_id)
        if type_meta is None:
            raise ValueError(f"设备 {device_id} 缺少类型元数据（type_id={type_id!r}）")
        if type_meta.get("read_only"):
            raise ValueError(f"设备类型 {type_id} 为只读传感器，不接受控制指令")

        spec = type_meta["capabilities"].get(capability)
        if spec is None:
            supported = "/".join(type_meta["capabilities"])
            raise ValueError(f"设备类型 {type_id} 不支持能力 {capability}（支持: {supported}）")

        normalized = self._normalize(capability, spec, value)
        state = self._states[device_id]
        state[capability] = normalized
        state["power_w"] = self._compute_power(device_id, state)
        return self.get_state(device_id)

    def update_reading(self, device_id: str, readings: dict[str, Any]) -> dict[str, Any]:
        """传感器读数回填（仅对 `read_only` 类型开放），不做能力校验。"""
        if device_id not in self._states:
            raise KeyError(f"模拟器未注册设备: {device_id}")
        type_meta = self._type_meta(self.get_type(device_id)) or {}
        if not type_meta.get("read_only"):
            raise ValueError("只有只读传感器设备可以通过 update_reading 回填读数")
        self._states[device_id].update(readings)
        self._states[device_id]["power_w"] = self._compute_power(device_id, self._states[device_id])
        return self.get_state(device_id)

    # ---------------------------------------------------------------- 内部

    def _normalize(self, capability: str, spec: dict[str, Any], value: Any) -> Any:
        kind = spec.get("type")
        if kind == "bool":
            if not isinstance(value, bool):
                raise ValueError(f"能力 {capability} 需要布尔值，收到 {value!r}")
            return value

        if kind == "number":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"能力 {capability} 需要数值，收到 {value!r}")
            number = float(value)
            if not math.isfinite(number):
                raise ValueError(f"能力 {capability} 的取值必须为有限数值，收到 {value!r}")
            low, high = float(spec["min"]), float(spec["max"])
            if number < low or number > high:
                raise ValueError(f"能力 {capability}={value} 超出允许范围 [{low:g}, {high:g}]")
            return int(number) if isinstance(value, int) else number

        if kind == "enum":
            options = spec.get("options", [])
            if value not in options:
                raise ValueError(f"能力 {capability} 取值 {value!r} 不在允许集合 {options} 内")
            return value

        raise ValueError(f"能力 {capability} 的元数据规格非法: {spec!r}")

    def _compute_power(self, device_id: str, state: dict[str, Any]) -> float:
        rated = float(self._rated_power.get(device_id, 0.0))
        model = (self._type_meta(self.get_type(device_id)) or {}).get("power_model", "rated")

        if model == "standby":
            return 0.0
        if model == "always_on":
            return round(rated, 1)
        if state.get("power") is not True:
            return 0.0

        if model == "brightness":
            ratio = min(max(float(state.get("brightness", 100) or 0), 0.0), 100.0) / 100.0
            return round(rated * ratio, 1)
        if model == "heat_level":
            level = int(state.get("heat_level", 9) or 9)
            if level <= 3:
                ratio = 0.5
            elif level <= 6:
                ratio = 0.75
            else:
                ratio = 1.0
            return round(rated * ratio, 1)
        if model == "space_level":
            ratio = 0.6 if state.get("level") == "low" else 1.0
            return round(rated * ratio, 1)
        return round(rated, 1)
