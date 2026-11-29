"""M6.2 并发锁与可靠下发编排器（归属：组员 1）。"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any
from backend.control.gateway import DeviceGateway
from backend.control.validator import CommandValidator
from backend.models.schemas import CapabilityMeta, DeviceCommandRequest, DeviceCommandResult


class CommandDispatcher:
    """负责设备级并发锁、参数校验、超时与失败重试。"""

    def __init__(self, gateway: DeviceGateway, validator: CommandValidator, max_retries: int = 2) -> None:
        self.gateway = gateway
        self.validator = validator
        self.max_retries = max_retries
        self._locks: dict[str, asyncio.Lock] = {}

    def _lock_for(self, device_id: str) -> asyncio.Lock:
        return self._locks.setdefault(device_id, asyncio.Lock())

    async def dispatch(
        self,
        cmd: DeviceCommandRequest,
        capabilities: list[CapabilityMeta],
        on_manual_control: Callable[[str], None] | None = None,
    ) -> DeviceCommandResult:
        ok, err = self.validator.validate(capabilities, cmd.capability, cmd.value)
        if not ok:
            return DeviceCommandResult(requestId=cmd.requestId, deviceId=cmd.deviceId, status="failed", error=err)

        async with self._lock_for(cmd.deviceId):
            last_error: str | None = None
            for attempt in range(self.max_retries + 1):
                try:
                    res = await self.gateway.execute_command(cmd)
                    if on_manual_control is not None:
                        on_manual_control(cmd.deviceId)
                    return DeviceCommandResult(
                        requestId=cmd.requestId,
                        deviceId=cmd.deviceId,
                        status="success",
                        retries=attempt,
                        state=res.get("state", {}),
                    )
                except TimeoutError as exc:
                    last_error = f"指令执行超时: {exc}"
                except Exception as exc:  # noqa: BLE001
                    last_error = str(exc)

            return DeviceCommandResult(
                requestId=cmd.requestId,
                deviceId=cmd.deviceId,
                status="failed",
                retries=self.max_retries,
                error=last_error,
            )
