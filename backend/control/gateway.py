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


class DeviceGateway(ABC):
    """控制层 → 设备层唯一抽象出口，便于在模拟器与真实硬件间无缝切换。"""

    @abstractmethod
    async def execute_command(self, cmd: DeviceCommandRequest) -> dict[str, Any]:
        """向设备层下发标准四元组指令并返回执行结果。"""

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
