"""M6.3(桩) 设备网关抽象接口、领域异常与 Mock 联调实现（归属：组员 1）。

说明：独立设备模拟器 HTTP 实现位于 `backend/control/http_gateway.py`（归属：组员 2），
分文件维护以避免并行开发产生 Git 合并冲突。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any
from backend.models.schemas import DeviceCommandRequest


class DeviceGatewayError(RuntimeError):
    """设备网关基类异常。"""


class DeviceOfflineError(DeviceGatewayError):
    """设备离线或不可达（对应契约错误码 5001 / status='offline'）。"""


class DeviceTimeoutError(DeviceGatewayError):
    """设备指令执行超时（对应契约错误码 5002 / status='timeout'）。"""


class DeviceNotRegisteredError(DeviceGatewayError):
    """设备在远端模拟器尚未注册（HTTP 404，需触发自动重同步）。"""

    MARKER = "[DEVICE_NOT_REGISTERED]"

    def __init__(self, device_id: str) -> None:
        super().__init__(f"{self.MARKER} 设备 {device_id} 尚未在模拟器侧注册")
        self.device_id = device_id


class DeviceGateway(ABC):
    """控制层 → 设备层唯一抽象出口，便于在模拟器与真实硬件间无缝切换。"""

    @abstractmethod
    async def execute_command(self, cmd: DeviceCommandRequest) -> dict[str, Any]:
        """向设备层下发标准四元组指令并返回执行结果。"""

    async def sync_device(self, device: dict[str, Any]) -> bool:
        """向设备层幂等注册/同步单台设备及其能力元数据。"""
        return True

    async def sync_all_devices(self, devices: list[dict[str, Any]], *, replace: bool = False) -> bool:
        """向设备层批量幂等同步全部智能设备（启动或重启恢复）。"""
        ok = True
        for dev in devices:
            ok = (await self.sync_device(dev)) and ok
        return ok

    async def remove_device(self, device_id: str) -> bool:
        """从设备层幂等注销设备。"""
        return True

    async def sync_rooms(self, room_ids: list[str]) -> bool:
        """向设备层同步当前活跃户型的房间列表（用于环境模拟演进对齐）。"""
        return True

    async def update_room_occupancy(self, room_occupancy: dict[str, bool]) -> bool:
        """向设备层同步房间人体存在传感器状态（用于场景/手动操作在场联动与界面感应切换）。"""
        return True

    async def get_device_state(self, device_id: str) -> dict[str, Any] | None:
        """查询设备层当前真实状态（用于指令超时后的结果核对）。"""
        return None

    async def close(self) -> None:
        """释放底层连接资源（默认无需操作，HTTP 等长连接实现可覆写）。"""


class MockDeviceGateway(DeviceGateway):
    """开发联调与单测桩：无需启动独立模拟器即可跑通控制链路。"""

    def __init__(self) -> None:
        self._states: dict[str, dict[str, Any]] = {}

    async def execute_command(self, cmd: DeviceCommandRequest) -> dict[str, Any]:
        state = self._states.setdefault(cmd.deviceId, {})
        state[cmd.capability] = cmd.value
        return {"requestId": cmd.requestId, "accepted": True, "state": dict(state), "latency_ms": 5}

    async def sync_device(self, device: dict[str, Any]) -> bool:
        dev_id = str(device.get("device_id") or "")
        if dev_id and dev_id not in self._states:
            self._states[dev_id] = dict(device.get("state") or {})
        return True

    async def sync_all_devices(self, devices: list[dict[str, Any]], *, replace: bool = False) -> bool:
        ok = await super().sync_all_devices(devices, replace=replace)
        if replace:
            keep_ids = {str(dev.get("device_id") or "") for dev in devices if dev.get("device_id")}
            for old_id in list(self._states):
                if old_id not in keep_ids:
                    self._states.pop(old_id, None)
        return ok

    async def remove_device(self, device_id: str) -> bool:
        self._states.pop(device_id, None)
        return True

    async def get_device_state(self, device_id: str) -> dict[str, Any] | None:
        if device_id not in self._states:
            return None
        return {"device_id": device_id, "state": dict(self._states[device_id])}
