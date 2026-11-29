"""M10.3 故障注入控制器（归属：组员 2）。

支持一键注入设备离线 (offline_503)、命令超时 (timeout)、传感器脏数据 (dirty_sensor)。
"""

from __future__ import annotations

from typing import Literal

FaultType = Literal["none", "offline_503", "timeout", "dirty_sensor"]


class FaultInjector:
    def __init__(self) -> None:
        self._faults: dict[str, FaultType] = {}

    def set_fault(self, device_id: str, fault_type: FaultType) -> None:
        if fault_type == "none":
            self._faults.pop(device_id, None)
        else:
            self._faults[device_id] = fault_type

    def get_fault(self, device_id: str) -> FaultType:
        return self._faults.get(device_id, "none")
