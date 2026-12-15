"""M6.2 并发锁与可靠下发编排器（归属：组员 1）。

控制层只回答“怎么可靠地做到”（AGENTS.md 第 2 节）：

1. 指令元数据校验（设备存在 / 能力存在 / 可写 / 值域与步长）；
2. 设备级 ``asyncio.Lock`` 串行化（排队等待上限 ``lock_wait_seconds``）；
3. 开机指令在**下发前**强制调用用电安全守卫（``PowerSafetyGuard.check_startup``，
   通过构造参数注入，控制层不反向导入策略层模块），触发总功率、分回路、并发台数或
   错峰冷却窗限制时直接返回 ``status="power_blocked"``，绝不下发设备；
4. 网关执行超时（默认 3000 ms）、退避重试、离线/超时异常翻译；
5. 成功后回写单一数据源（``Devices`` + ``DeviceStateLogs``）并通过 WS 广播
   ``device_state_updated`` / ``power_load_updated``；失败或拦截仅追加失败留痕日志，
   不改写设备状态；
6. 人工下发温控类能力（``target_temp``/``mode``/``fan_speed``/``swing``）时触发
   房间级手动接管窗口回传，场景/自适应来源不触发。
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Sequence
from datetime import datetime
from typing import Any, Literal, Protocol

from backend.control.gateway import DeviceGateway, DeviceOfflineError, DeviceTimeoutError
from backend.control.validator import CommandValidator
from backend.control.ws_manager import WSManager
from backend.models.schemas import (
    CapabilityMeta,
    DeviceCommandRequest,
    DeviceCommandResult,
    PowerCheckResult,
    PowerLoadSummary,
    PowerSafetyConfig,
)
from backend.storage.device_repo import DeviceStateRepository, RuleConfigRepository

CommandSource = Literal["manual", "scene", "adaptive"]

#: 仅温控类能力的人工下发会触发 E1 手动接管让位窗口（需求 §4.1.4）
MANUAL_OVERRIDE_CAPABILITIES: frozenset[str] = frozenset(
    {"target_temp", "mode", "fan_speed", "swing"}
)


class PowerGuardLike(Protocol):
    """策略层用电安全守卫的结构化契约（依赖倒置，避免控制层反向导入策略层）。"""

    def check_startup(
        self,
        target_device: dict[str, Any],
        running_devices: list[dict[str, Any]],
        config: PowerSafetyConfig,
        *,
        now: datetime | None = None,
    ) -> PowerCheckResult: ...

    def record_high_power_start(self, now: datetime | None = None) -> None: ...

    def summarize_load(
        self, devices: list[dict[str, Any]], config: PowerSafetyConfig
    ) -> PowerLoadSummary: ...


class CommandDispatcher:
    """负责设备级并发锁、参数校验、用电安全前置校验、重试与状态回写广播。"""

    def __init__(
        self,
        gateway: DeviceGateway,
        validator: CommandValidator,
        max_retries: int = 1,
        retry_backoff_seconds: float = 0.2,
        *,
        device_repo: DeviceStateRepository | None = None,
        rule_repo: RuleConfigRepository | None = None,
        power_guard: PowerGuardLike | None = None,
        ws_manager: WSManager | None = None,
        command_timeout_seconds: float = 3.0,
        lock_wait_seconds: float = 1.0,
    ) -> None:
        self.gateway = gateway
        self.validator = validator
        self.max_retries = max(0, int(max_retries))
        self.retry_backoff_seconds = max(0.0, float(retry_backoff_seconds))
        self.device_repo = device_repo
        self.rule_repo = rule_repo
        self.power_guard = power_guard
        self.ws_manager = ws_manager
        self.command_timeout_seconds = max(0.001, float(command_timeout_seconds))
        self.lock_wait_seconds = max(0.0, float(lock_wait_seconds))
        self._locks: dict[str, asyncio.Lock] = {}
        #: 跨设备“开机”指令的全局串行锁：避免两台大功率电器在网关往返期间
        #: 同时通过安全校验（各设备锁无法覆盖跨设备并发启动场景）。
        self._power_lock = asyncio.Lock()

    # ------------------------------------------------------------------ 公共入口

    def _lock_for(self, device_id: str) -> asyncio.Lock:
        return self._locks.setdefault(device_id, asyncio.Lock())

    async def dispatch(
        self,
        cmd: DeviceCommandRequest,
        capabilities: Sequence[CapabilityMeta | dict[str, Any]],
        *,
        source: CommandSource = "manual",
        room_id: str | None = None,
        on_manual_control: Callable[[str], datetime | None] | None = None,
    ) -> DeviceCommandResult:
        ok, err = self.validator.validate(capabilities, cmd.capability, cmd.value)
        if not ok:
            return DeviceCommandResult(
                requestId=cmd.requestId,
                deviceId=cmd.deviceId,
                status="failed",
                error=err or "指令参数校验失败",
            )

        device = (
            self.device_repo.get_device(cmd.deviceId) if self.device_repo is not None else None
        )
        if self.device_repo is not None and device is None:
            return DeviceCommandResult(
                requestId=cmd.requestId,
                deviceId=cmd.deviceId,
                status="failed",
                error=f"设备不存在: {cmd.deviceId}",
            )

        lock = self._lock_for(cmd.deviceId)
        try:
            if self.lock_wait_seconds > 0:
                await asyncio.wait_for(lock.acquire(), timeout=self.lock_wait_seconds)
            else:
                await lock.acquire()
        except (asyncio.TimeoutError, TimeoutError):
            return DeviceCommandResult(
                requestId=cmd.requestId,
                deviceId=cmd.deviceId,
                status="timeout",
                error="设备正在执行上一条指令，排队等待超时",
            )

        try:
            power_locked = False
            if (
                self.power_guard is not None
                and self.device_repo is not None
                and self.rule_repo is not None
                and cmd.capability == "power"
                and cmd.value is True
            ):
                await self._power_lock.acquire()
                power_locked = True
            try:
                # 获得锁后重新读取设备，确保基于最新单一数据源做安全判定与回写
                if self.device_repo is not None:
                    device = self.device_repo.get_device(cmd.deviceId)
                    if device is None:
                        return DeviceCommandResult(
                            requestId=cmd.requestId,
                            deviceId=cmd.deviceId,
                            status="failed",
                            error=f"设备不存在: {cmd.deviceId}",
                        )
                return await self._dispatch_locked(
                    cmd,
                    device,
                    source=source,
                    room_id=room_id,
                    on_manual_control=on_manual_control,
                )
            finally:
                if power_locked:
                    self._power_lock.release()
        finally:
            lock.release()

    # ------------------------------------------------------------------ 锁内流程

    async def _dispatch_locked(
        self,
        cmd: DeviceCommandRequest,
        device: dict[str, Any] | None,
        *,
        source: CommandSource,
        room_id: str | None,
        on_manual_control: Callable[[str], datetime | None] | None,
    ) -> DeviceCommandResult:
        if device is not None and not bool(device.get("online", True)):
            error = f"设备离线，指令未下发: {cmd.deviceId}"
            self._record_failure(cmd, error)
            return DeviceCommandResult(
                requestId=cmd.requestId,
                deviceId=cmd.deviceId,
                status="offline",
                state=dict(device.get("state") or {}),
                current_power_w=float(device.get("current_power_w") or 0.0),
                error=error,
            )

        guard_result = self._check_power_safety(cmd, device)
        if guard_result is not None and not guard_result.allowed:
            self._record_failure(cmd, guard_result.reason)
            await self._broadcast_power_alert(cmd.deviceId, guard_result)
            return DeviceCommandResult(
                requestId=cmd.requestId,
                deviceId=cmd.deviceId,
                status="power_blocked",
                state=dict(device.get("state") or {}) if device else {},
                current_power_w=float(device.get("current_power_w") or 0.0) if device else 0.0,
                suggested_delay_ms=guard_result.suggested_delay_ms,
                error=guard_result.reason,
            )

        was_power_on = bool((device or {}).get("state", {}).get("power"))
        last_status: Literal["failed", "timeout", "offline"] = "failed"
        last_error: str | None = None
        attempts_used = 0

        for attempt in range(self.max_retries + 1):
            attempts_used = attempt
            try:
                raw_result = await asyncio.wait_for(
                    self.gateway.execute_command(cmd),
                    timeout=self.command_timeout_seconds,
                )
            except (DeviceTimeoutError, asyncio.TimeoutError, TimeoutError) as exc:
                last_status, last_error = "timeout", str(exc) or "设备指令执行超时"
            except DeviceOfflineError as exc:
                last_status, last_error = "offline", str(exc) or "设备离线"
            except Exception as exc:  # noqa: BLE001 - 统一翻译为可回执的失败状态
                last_status, last_error = "failed", str(exc) or "设备执行失败"
            else:
                if isinstance(raw_result, dict) and raw_result.get("accepted") is False:
                    last_status = "failed"
                    last_error = str(raw_result.get("error") or "设备拒绝执行该指令")
                    break
                return await self._handle_success(
                    cmd,
                    device,
                    raw_result if isinstance(raw_result, dict) else {},
                    attempt,
                    source=source,
                    room_id=room_id,
                    was_power_on=was_power_on,
                    on_manual_control=on_manual_control,
                )

            if attempt < self.max_retries and self.retry_backoff_seconds > 0:
                await asyncio.sleep(self.retry_backoff_seconds)

        final_error = last_error or "设备执行失败"
        self._record_failure(cmd, final_error)
        return DeviceCommandResult(
            requestId=cmd.requestId,
            deviceId=cmd.deviceId,
            status=last_status,
            retries=attempts_used,
            state=dict(device.get("state") or {}) if device else {},
            current_power_w=float(device.get("current_power_w") or 0.0) if device else 0.0,
            error=final_error,
        )

    # ------------------------------------------------------------------ 成功后处理

    async def _handle_success(
        self,
        cmd: DeviceCommandRequest,
        device: dict[str, Any] | None,
        raw_result: dict[str, Any],
        retries: int,
        *,
        source: CommandSource,
        room_id: str | None,
        was_power_on: bool,
        on_manual_control: Callable[[str], datetime | None] | None,
    ) -> DeviceCommandResult:
        existing_state = dict((device or {}).get("state") or {})
        returned_state = raw_result.get("state")
        if not isinstance(returned_state, dict):
            returned_state = {}
        merged_state = {**existing_state, **returned_state}
        if self.device_repo is not None:
            # 仅在有本地持久化时做 power_w 归一化；无持久化时保持网关原始状态，
            # 避免把 Mock 网关缺失的 power_w 误写成 0（状态回写由执行协调器统一负责）。
            if merged_state.get("power") is False:
                merged_state["power_w"] = 0.0
            elif "power_w" not in merged_state:
                merged_state["power_w"] = float((device or {}).get("current_power_w") or 0.0)

        updated: dict[str, Any] | None = None
        if self.device_repo is not None:
            updated = self.device_repo.update_device_state(
                cmd.deviceId, merged_state, online=True, source="command"
            )

        if updated is not None:
            state_out = dict(updated.get("state") or merged_state)
            power_out = float(updated.get("current_power_w") or 0.0)
            updated_at = updated.get("updated_at")
            online = bool(updated.get("online", True))
        else:
            state_out = merged_state
            power_out = float(merged_state.get("power_w") or 0.0)
            updated_at = None
            online = True

        # M9 场景/手动错峰窗口：记录大功率电器实际启动时刻
        if (
            self.power_guard is not None
            and cmd.capability == "power"
            and cmd.value is True
            and not was_power_on
            and device is not None
            and self._is_high_power(device)
        ):
            self.power_guard.record_high_power_start()

        manual_override_until: datetime | None = None
        if (
            source == "manual"
            and room_id
            and on_manual_control is not None
            and cmd.capability in MANUAL_OVERRIDE_CAPABILITIES
        ):
            manual_override_until = on_manual_control(room_id)

        await self._broadcast_state(
            cmd, device, state_out, power_out, online, updated_at=updated_at
        )

        return DeviceCommandResult(
            requestId=cmd.requestId,
            deviceId=cmd.deviceId,
            status="success",
            retries=retries,
            state=state_out,
            current_power_w=power_out,
            manual_override_until=manual_override_until,
        )

    # ------------------------------------------------------------------ M9 用电安全

    def _power_config(self) -> PowerSafetyConfig | None:
        if self.rule_repo is None:
            return None
        raw = self.rule_repo.get_power_safety_config() or {}
        fields = set(PowerSafetyConfig.model_fields)
        try:
            return PowerSafetyConfig(**{k: v for k, v in raw.items() if k in fields})
        except (TypeError, ValueError):
            return None

    def _is_high_power(self, device: dict[str, Any]) -> bool:
        config = self._power_config()
        threshold = config.high_power_threshold_w if config is not None else 1000.0
        rated = float(device.get("rated_power_w") or 0.0)
        return bool(device.get("is_high_power")) or rated >= threshold

    def _check_power_safety(
        self, cmd: DeviceCommandRequest, device: dict[str, Any] | None
    ) -> PowerCheckResult | None:
        """仅对“关机→开机”的 power 指令做四重安全校验；其它参数调整不拦截。"""
        if cmd.capability != "power" or cmd.value is not True:
            return None
        if device is None or self.power_guard is None or self.device_repo is None:
            return None
        if bool((device.get("state") or {}).get("power")):
            return None
        config = self._power_config()
        if config is None:
            return None
        running_devices = self.device_repo.list_devices()
        return self.power_guard.check_startup(device, running_devices, config)

    async def _broadcast_power_alert(self, device_id: str, check: PowerCheckResult) -> None:
        if self.ws_manager is None:
            return
        await self.ws_manager.broadcast(
            "power_overload_alert",
            {
                "deviceId": device_id,
                "reason": check.reason,
                "suggested_delay_ms": check.suggested_delay_ms,
                "projected_total_power_w": check.projected_total_power_w,
                "projected_circuit_power_w": check.projected_circuit_power_w,
                "conflict_devices": check.conflict_devices,
            },
        )

    # ------------------------------------------------------------------ 状态回写与广播

    def _record_failure(self, cmd: DeviceCommandRequest, error: str) -> None:
        if self.device_repo is None:
            return
        self.device_repo.record_command_failure(
            cmd.deviceId, request_id=cmd.requestId, error=error, source="command_failed"
        )

    async def _broadcast_state(
        self,
        cmd: DeviceCommandRequest,
        device: dict[str, Any] | None,
        state: dict[str, Any],
        current_power_w: float,
        online: bool,
        *,
        updated_at: str | None = None,
    ) -> None:
        if self.ws_manager is None:
            return
        payload: dict[str, Any] = {
            "deviceId": cmd.deviceId,
            "online": online,
            "current_power_w": current_power_w,
            "state": state,
        }
        if updated_at:
            payload["updated_at"] = updated_at
        await self.ws_manager.broadcast("device_state_updated", payload)

        # 负荷汇总变化事件（契约 §5 主流程第 7 步）；M9 守卫未注入时给出最小汇总
        summary: dict[str, Any] | None = None
        if self.device_repo is not None and self.power_guard is not None:
            config = self._power_config()
            if config is not None:
                summary = self.power_guard.summarize_load(
                    self.device_repo.list_devices(), config
                ).model_dump()
        if summary is not None:
            await self.ws_manager.broadcast("power_load_updated", summary)
