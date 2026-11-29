"""M6.3(HTTP) 独立设备模拟器 HTTP 网关实现（归属：组员 2）。"""

from __future__ import annotations

from typing import Any
import httpx

from backend.control.gateway import DeviceGateway, DeviceOfflineError, DeviceTimeoutError
from backend.models.schemas import DeviceCommandRequest


class HttpSimulatorGateway(DeviceGateway):
    """对接独立设备模拟器进程（默认端口 8001），复用长连接并翻译领域异常。"""

    def __init__(self, base_url: str, timeout_seconds: float = 3.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self._client = httpx.AsyncClient(base_url=self.base_url, timeout=self.timeout_seconds)

    async def execute_command(self, cmd: DeviceCommandRequest) -> dict[str, Any]:
        url = f"/sim/devices/{cmd.deviceId}/execute"
        try:
            resp = await self._client.post(url, json=cmd.model_dump())
            if resp.status_code == 503:
                raise DeviceOfflineError(f"设备 {cmd.deviceId} 离线 (HTTP 503)")
            resp.raise_for_status()
            return resp.json()
        except httpx.TimeoutException as exc:
            raise DeviceTimeoutError(f"设备 {cmd.deviceId} 指令执行超时: {exc}") from exc
        except (httpx.ConnectError, httpx.NetworkError) as exc:
            raise DeviceOfflineError(f"设备 {cmd.deviceId} 连接不可达: {exc}") from exc

    async def close(self) -> None:
        await self._client.aclose()
