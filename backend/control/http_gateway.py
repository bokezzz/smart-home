"""M6.3(HTTP) 独立设备模拟器 HTTP 网关实现（归属：组员 2）。"""

from typing import Any
import httpx

from backend.control.gateway import DeviceGateway
from backend.models.schemas import DeviceCommandRequest


class HttpSimulatorGateway(DeviceGateway):
    """对接独立设备模拟器进程（默认端口 8001）。"""

    def __init__(self, base_url: str, timeout_seconds: float = 3.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    async def execute_command(self, cmd: DeviceCommandRequest) -> dict[str, Any]:
        url = f"{self.base_url}/sim/devices/{cmd.deviceId}/execute"
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            resp = await client.post(url, json=cmd.model_dump())
            resp.raise_for_status()
            return resp.json()
