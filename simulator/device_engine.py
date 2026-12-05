"""M10.1 虚拟设备执行引擎（支持额定功率与实时功耗模拟，归属：组员 2）。"""

from typing import Any


class VirtualDeviceEngine:
    """按统一能力与额定功率配置模拟设备状态变更，不感知房间归属。"""

    def __init__(self) -> None:
        self._states: dict[str, dict[str, Any]] = {}
        self._rated_power: dict[str, float] = {}

    def register_device(self, device_id: str, rated_power_w: float, initial_state: dict[str, Any] | None = None) -> None:
        self._rated_power[device_id] = rated_power_w
        self._states.setdefault(device_id, dict(initial_state or {"power": False, "power_w": 0.0}))

    def apply_command(self, device_id: str, capability: str, value: Any) -> dict[str, Any]:
        state = self._states.setdefault(device_id, {"power": False, "power_w": 0.0})
        state[capability] = value
        rated = self._rated_power.get(device_id, 0.0)
        if state.get("power") is True:
            state["power_w"] = rated
        elif state.get("power") is False:
            state["power_w"] = 0.0
        return dict(state)

    def get_state(self, device_id: str) -> dict[str, Any]:
        return dict(self._states.get(device_id, {}))
