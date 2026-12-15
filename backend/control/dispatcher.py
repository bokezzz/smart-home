"""M6.2 并发锁与可靠下发编排器（归属：组员 1）。"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime
from typing import Literal

from backend.control.gateway import DeviceGateway, DeviceOfflineError, DeviceTimeoutError
from backend.control.validator import CommandValidator
from backend.models.schemas import CapabilityMeta, DeviceCommandRequest, DeviceCommandResult

CommandSource = Literal["manual", "scene", "adaptive"]


class CommandDispatcher:
    """负责设备级并发锁、参数校验、超时/离线异常翻译、退避重试与手动接管触发。"""

    def __init__(
        self,
        gateway: DeviceGateway,
        validator: CommandValidator,
        max_retries: int = 2,
        retry_backoff_seconds: float = 0.2,
    ) -> None:
        self.gateway = gateway
        self.validator = validator
        self.max_retries = max_retries
        self.retry_backoff_seconds = retry_backoff_seconds
        self._locks: dict[str, asyncio.Lock] = {}

    def _lock_for(self, device_id: str) -> asyncio.Lock:
        return self._locks.setdefault(device_id, asyncio.Lock())

    async def dispatch(
        self,
        cmd: DeviceCommandRequest,
        capabilities: list[CapabilityMeta],
        *,
        source: CommandSource = "manual",
        room_id: str | None = None,
        on_manual_control: Callable[[str], datetime | None] | None = None,
    ) -> DeviceCommandResult:
        ok, err = self.validator.validate(capabilities, cmd.capability, cmd.value)
        if not ok:
            return DeviceCommandResult(requestId=cmd.requestId, deviceId=cmd.deviceId, status="failed", error=err)

        async with self._lock_for(cmd.deviceId):
            last_status: Literal["failed", "timeout", "offline"] = "failed"
            last_error: str | None = None

            for attempt in range(self.max_retries + 1):
                try:
                    res = await self.gateway.execute_command(cmd)
                    if res.get("accepted") is False:
                        return DeviceCommandResult(
                            requestId=cmd.requestId,
                            deviceId=cmd.deviceId,
                            status="failed",
                            retries=attempt,
                            state=res.get("state", {}),
                            error=str(res.get("error") or "设备拒绝执行该指令"),
                        )
                    manual_override_until: datetime | None = None
                    if source == "manual" and room_id and on_manual_control is not None:
                        manual_override_until = on_manual_control(room_id)
                    return DeviceCommandResult(
                        requestId=cmd.requestId,
                        deviceId=cmd.deviceId,
                        status="success",
                        retries=attempt,
                        state=res.get("state", {}),
                        manual_override_until=manual_override_until,
                    )
                except (DeviceTimeoutError, TimeoutError) as exc:
                    last_status = "timeout"
                    last_error = str(exc)
                except DeviceOfflineError as exc:
                    last_status = "offline"
                    last_error = str(exc)
                except Exception as exc:  # noqa: BLE001
                    last_status = "failed"
                    last_error = str(exc)

                if attempt < self.max_retries and self.retry_backoff_seconds > 0:
                    await asyncio.sleep(self.retry_backoff_seconds)

            return DeviceCommandResult(
                requestId=cmd.requestId,
                deviceId=cmd.deviceId,
                status=last_status,
                retries=self.max_retries,
                error=last_error,
            )
