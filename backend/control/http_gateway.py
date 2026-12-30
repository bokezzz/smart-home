"""M6.3(HTTP) 独立设备模拟器 HTTP 网关实现（归属：组员 2）。"""

from __future__ import annotations

from typing import Any
import httpx

from backend.control.gateway import (
    DeviceGateway,
    DeviceNotRegisteredError,
    DeviceOfflineError,
    DeviceTimeoutError,
)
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
            if resp.status_code == 404:
                raise DeviceNotRegisteredError(cmd.deviceId)
            if resp.status_code == 503:
                raise DeviceOfflineError(f"设备 {cmd.deviceId} 离线 (HTTP 503)")
            resp.raise_for_status()
            return resp.json()
        except httpx.TimeoutException as exc:
            raise DeviceTimeoutError(f"设备 {cmd.deviceId} 指令执行超时: {exc}") from exc
        except (httpx.ConnectError, httpx.NetworkError) as exc:
            raise DeviceOfflineError(f"设备 {cmd.deviceId} 连接不可达: {exc}") from exc

    async def sync_device(self, device: dict[str, Any]) -> bool:
        return await self.sync_all_devices([device])

    async def sync_all_devices(self, devices: list[dict[str, Any]], *, replace: bool = False) -> bool:
        if not devices and not replace:
            return True
        payload = {
            "devices": [
                {
                    "device_id": str(d.get("device_id") or ""),
                    "type_id": str(d.get("type_id") or ""),
                    "room_id": d.get("room_id"),
                    "rated_power_w": float(d.get("rated_power_w", 0.0) or 0.0),
                    "capabilities": d.get("capabilities") or [],
                    "state": d.get("state") or {},
                }
                for d in devices
                if d.get("device_id")
            ],
            "replace": replace,
        }
        try:
            resp = await self._client.post("/sim/devices/sync", json=payload)
            return resp.status_code == 200
        except httpx.HTTPError:
            return False

    async def remove_device(self, device_id: str) -> bool:
        try:
            resp = await self._client.delete(f"/sim/devices/{device_id}")
            return resp.status_code in {200, 404}
        except httpx.HTTPError:
            return False

    async def sync_rooms(self, room_ids: list[str]) -> bool:
        try:
            resp = await self._client.post("/sim/rooms/sync", json={"room_ids": list(room_ids)})
            return resp.status_code == 200
        except httpx.HTTPError:
            return False

    async def update_room_occupancy(self, room_occupancy: dict[str, bool]) -> bool:
        cleaned = {str(rid).strip(): bool(val) for rid, val in room_occupancy.items() if str(rid).strip()}
        if not cleaned:
            return True
        payload = {"rooms": {rid: {"occupancy": val} for rid, val in cleaned.items()}}
        try:
            resp = await self._client.post("/sim/env/override", json=payload)
            return resp.status_code == 200
        except httpx.HTTPError:
            return False

    async def get_device_state(self, device_id: str) -> dict[str, Any] | None:
        try:
            resp = await self._client.get(f"/sim/devices/{device_id}")
            if resp.status_code != 200:
                return None
            return resp.json()
        except httpx.HTTPError:
            return None

    async def close(self) -> None:
        await self._client.aclose()
