"""M6 统一设备控制准入与执行协调器（收敛手动、场景、E1 的安全预占、调度、回写与广播）。

职责边界：
- 控制层负责可靠执行、并发安全准入预占、超时核对、单一数据源回写与 WS 广播；
- 业务判断委托给注入的 PowerSafetyGuard 与 AdaptiveEngine，不硬编码功率上限或温控阈值；
- 仅在内存锁内完成负荷一致性校验与预占，等待远程设备响应期间不占用数据库写事务。
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import logging
from typing import Any

from backend.control.dispatcher import CommandDispatcher, CommandSource
from backend.control.gateway import DeviceNotRegisteredError
from backend.control.ws_manager import WSManager
from backend.models.schemas import CapabilityMeta, DeviceCommandRequest, DeviceCommandResult, PowerSafetyConfig
from backend.storage.device_repo import DeviceStateRepository, RuleConfigRepository
from backend.strategy.adaptive_engine import AdaptiveEngine
from backend.strategy.safety_guard import PowerSafetyGuard

logger = logging.getLogger(__name__)

_MANUAL_OVERRIDE_CAPS = frozenset({"target_temp", "mode", "fan_speed", "swing"})
_LIGHT_PREFIXES = ("light", "lamp", "bulb")
_AC_PREFIXES = ("ac", "air")


def to_capabilities(raw: Any) -> list[CapabilityMeta]:
    caps: list[CapabilityMeta] = []
    for item in raw or []:
        if isinstance(item, CapabilityMeta):
            caps.append(item)
        elif isinstance(item, dict):
            try:
                caps.append(CapabilityMeta(**item))
            except (TypeError, ValueError):
                continue
    return caps


def to_power_config(raw: dict[str, Any] | None) -> PowerSafetyConfig:
    if not raw:
        return PowerSafetyConfig()
    fields = set(PowerSafetyConfig.model_fields)
    return PowerSafetyConfig(**{k: v for k, v in raw.items() if k in fields})


class DeviceExecutionService:
    """跨设备并发准入控制 + 预占 + 远程执行 + 超时核对 + 单一数据源回写 + WS 广播。"""

    def __init__(
        self,
        dispatcher: CommandDispatcher,
        power_guard: PowerSafetyGuard,
        adaptive_engine: AdaptiveEngine,
        ws_manager: WSManager | None = None,
    ) -> None:
        self.dispatcher = dispatcher
        self.power_guard = power_guard
        self.adaptive_engine = adaptive_engine
        self.ws_manager = ws_manager
        self._admission_lock = asyncio.Lock()
        self._pending_startups: dict[str, dict[str, Any]] = {}
        self._inflight_requests: dict[str, asyncio.Future[dict[str, Any]]] = {}
        self._completed_requests: dict[str, dict[str, Any]] = {}

    def _should_mark_manual_override(self, device: dict[str, Any], cmd: DeviceCommandRequest, source: CommandSource) -> bool:
        if source != "manual":
            return False
        if cmd.capability in _MANUAL_OVERRIDE_CAPS:
            return True
        type_id = str(device.get("type_id") or "").lower()
        if type_id.startswith(_LIGHT_PREFIXES) and cmd.capability in {"power", "brightness", "color_temp"}:
            return True
        if type_id.startswith(_AC_PREFIXES) and cmd.capability == "power":
            return True
        return False

    def _merge_pending_devices(self, devices: list[dict[str, Any]]) -> list[dict[str, Any]]:
        merged: list[dict[str, Any]] = []
        seen: set[str] = set()
        for dev in devices:
            dev_id = str(dev.get("device_id") or "")
            seen.add(dev_id)
            if dev_id in self._pending_startups:
                merged.append(dict(self._pending_startups[dev_id]))
            else:
                merged.append(dev)
        for dev_id, pending in self._pending_startups.items():
            if dev_id not in seen:
                merged.append(dict(pending))
        return merged

    async def execute(
        self,
        cmd: DeviceCommandRequest,
        device_repo: DeviceStateRepository,
        rule_repo: RuleConfigRepository,
        *,
        source: CommandSource = "manual",
        now: datetime | None = None,
    ) -> dict[str, Any]:
        """统一执行入口：返回包含 code/message/data 所需字段的结果字典。"""
        req_key = f"{cmd.deviceId}:{cmd.requestId}" if cmd.requestId else ""
        if req_key:
            cached = self._completed_requests.get(req_key)
            if cached is not None:
                return dict(cached)
            inflight = self._inflight_requests.get(req_key)
            if inflight is not None:
                return dict(await asyncio.shield(inflight))
            loop = asyncio.get_running_loop()
            fut: asyncio.Future[dict[str, Any]] = loop.create_future()
            self._inflight_requests[req_key] = fut
        else:
            fut = None

        try:
            outcome = await self._execute_inner(cmd, device_repo, rule_repo, source=source, now=now)
            if req_key and outcome.get("status") == "success":
                self._completed_requests[req_key] = dict(outcome)
                if len(self._completed_requests) > 500:
                    oldest = next(iter(self._completed_requests))
                    self._completed_requests.pop(oldest, None)
            if fut is not None and not fut.done():
                fut.set_result(outcome)
            return outcome
        except Exception as exc:
            if fut is not None and not fut.done():
                fut.set_exception(exc)
            raise
        finally:
            if req_key:
                self._inflight_requests.pop(req_key, None)

    async def _execute_inner(
        self,
        cmd: DeviceCommandRequest,
        device_repo: DeviceStateRepository,
        rule_repo: RuleConfigRepository,
        *,
        source: CommandSource,
        now: datetime | None,
    ) -> dict[str, Any]:
        device = device_repo.get_device(cmd.deviceId)
        if device is None:
            return {
                "code": 4040,
                "message": f"设备不存在: {cmd.deviceId}",
                "status": "failed",
                "requestId": cmd.requestId,
                "deviceId": cmd.deviceId,
                "retries": 0,
                "state": {},
                "current_power_w": 0.0,
                "error": f"设备不存在: {cmd.deviceId}",
            }

        is_turning_on = cmd.capability == "power" and cmd.value is True
        power_cfg = to_power_config(rule_repo.get_power_safety_config())
        rated = float(device.get("rated_power_w", 0.0) or 0.0)
        is_high = bool(device.get("is_high_power")) or rated >= power_cfg.high_power_threshold_w
        reserved = False
        prev_high_start: datetime | None = None
        recorded_start: datetime | None = None

        # 1. 跨设备一致准入校验 + 预占（不在锁内等待远程 IO）
        if is_turning_on:
            async with self._admission_lock:
                check_now = now or datetime.now(timezone.utc)
                all_devices = self._merge_pending_devices(device_repo.list_devices())
                check = self.power_guard.check_startup(device, all_devices, power_cfg, now=check_now)
                if not check.allowed:
                    device_repo.record_command_failure(
                        cmd.deviceId,
                        request_id=cmd.requestId,
                        error=check.reason,
                        source="command_failed",
                    )
                    if self.ws_manager is not None:
                        await self.ws_manager.broadcast(
                            "power_overload_alert",
                            {
                                "deviceId": cmd.deviceId,
                                "reason": check.reason,
                                "suggested_delay_ms": check.suggested_delay_ms,
                            },
                        )
                    return {
                        "code": 5004,
                        "message": check.reason,
                        "status": "power_blocked",
                        "requestId": cmd.requestId,
                        "deviceId": cmd.deviceId,
                        "retries": 0,
                        "state": device.get("state", {}),
                        "current_power_w": device.get("current_power_w", 0.0),
                        "suggested_delay_ms": check.suggested_delay_ms,
                        "error": check.reason,
                    }

                # 通过准入：登记待执行预占，并提前占用高功率启动冷却时间戳
                self._pending_startups[cmd.deviceId] = {
                    **device,
                    "current_power_w": rated if rated > 0 else float(device.get("current_power_w", 0.0) or 0.0),
                }
                reserved = True
                if is_high:
                    recorded_start = check_now
                    prev_high_start = self.power_guard.record_high_power_start(now=check_now)

        # 2. 释放准入锁后下发设备控制指令（遇到模拟器未注册 404 时自动重同步再试一次）
        caps = to_capabilities(device.get("capabilities"))
        room_id = str(device.get("room_id") or "") or None
        on_manual = (
            self.adaptive_engine.mark_manual_override
            if self._should_mark_manual_override(device, cmd, source)
            else None
        )

        result = await self._dispatch_with_resync(cmd, device, caps, source=source, room_id=room_id, on_manual=on_manual)

        # 3. 若超时结果未知，先向设备层核对真实状态再决定释放还是落库
        if result.status == "timeout":
            remote = await self._reconcile_timeout(cmd.deviceId)
            if remote is not None:
                remote_state = remote.get("state") if isinstance(remote.get("state"), dict) else {}
                if is_turning_on and remote_state.get("power") is True:
                    result = DeviceCommandResult(
                        requestId=cmd.requestId,
                        deviceId=cmd.deviceId,
                        status="success",
                        retries=result.retries,
                        state=remote_state,
                        manual_override_until=on_manual(room_id) if (on_manual and room_id) else None,
                    )

        # 4. 释放预占，成功时持久化单一数据源并广播，失败时回滚启动时间戳
        if result.status != "success":
            device_repo.record_command_failure(
                cmd.deviceId,
                request_id=cmd.requestId,
                error=result.error or "指令执行失败",
                source="command_failed",
            )
            if reserved:
                async with self._admission_lock:
                    self._pending_startups.pop(cmd.deviceId, None)
                    if is_high and recorded_start is not None:
                        self.power_guard.restore_high_power_start(prev_high_start, expected_current=recorded_start)
            err_code = 5001 if result.status == "offline" else (5002 if result.status == "timeout" else 4001)
            return {
                "code": err_code,
                "message": result.error or "指令执行失败",
                "status": result.status,
                "requestId": cmd.requestId,
                "deviceId": cmd.deviceId,
                "retries": result.retries,
                "state": device.get("state", {}),
                "current_power_w": device.get("current_power_w", 0.0),
                "suggested_delay_ms": None,
                "error": result.error or "指令执行失败",
            }

        state_patch = dict(result.state or {cmd.capability: cmd.value})
        if cmd.capability == "power" and cmd.value is False:
            state_patch["power_w"] = 0.0
        elif is_turning_on:
            state_patch["power_w"] = float(state_patch.get("power_w", rated) or rated)

        async with self._admission_lock:
            updated = device_repo.update_device_state(cmd.deviceId, state_patch, online=True, source=source)
            if reserved:
                self._pending_startups.pop(cmd.deviceId, None)

        manual_override_until = result.manual_override_until
        if manual_override_until is None and on_manual is not None and room_id:
            manual_override_until = on_manual(room_id)

        if source == "manual" and room_id:
            self.adaptive_engine.mark_room_occupied(room_id)
            try:
                await self.dispatcher.gateway.update_room_occupancy({room_id: True})
            except Exception as exc:  # noqa: BLE001
                logger.warning("手动操作同步房间 %s 人体存在状态失败: %s", room_id, exc)
            try:
                latest_env = device_repo.get_latest_env() or {}
                room_env = next(
                    (
                        r
                        for r in (latest_env.get("rooms") or [])
                        if isinstance(r, dict) and str(r.get("room_id") or "") == room_id
                    ),
                    None,
                )
                if room_env is not None and room_env.get("occupancy") is not True:
                    device_repo.save_env_snapshot(
                        {
                            "room_id": room_id,
                            "season": latest_env.get("season") or "summer",
                            "outdoor_temp": latest_env.get("outdoor_temp"),
                            "temp": room_env.get("temp"),
                            "humidity": room_env.get("humidity"),
                            "illuminance": room_env.get("illuminance"),
                            "occupancy": True,
                            "sensor_online": bool(room_env.get("sensor_online", True)),
                        }
                    )
                    if self.ws_manager is not None:
                        refreshed_env = device_repo.get_latest_env() or {}
                        await self.ws_manager.broadcast(
                            "env_updated",
                            {
                                "season": refreshed_env.get("season"),
                                "outdoor_temp": refreshed_env.get("outdoor_temp"),
                                "rooms": refreshed_env.get("rooms") or [],
                            },
                        )
            except Exception as exc:  # noqa: BLE001
                logger.warning("手动操作回写房间 %s 在场快照失败: %s", room_id, exc)

        if updated is not None and self.ws_manager is not None:
            await self.ws_manager.broadcast(
                "device_state_updated",
                {
                    "deviceId": cmd.deviceId,
                    "online": updated["online"],
                    "current_power_w": updated["current_power_w"],
                    "state": updated["state"],
                    "updated_at": updated["updated_at"],
                },
            )
        if manual_override_until is not None and self.ws_manager is not None:
            await self.ws_manager.broadcast(
                "adaptive_override_changed",
                {
                    "room_id": room_id,
                    "until": manual_override_until.isoformat(),
                },
            )

        return {
            "code": 0,
            "message": "ok",
            "status": "success",
            "requestId": cmd.requestId,
            "deviceId": cmd.deviceId,
            "retries": result.retries,
            "state": updated["state"] if updated else state_patch,
            "current_power_w": updated["current_power_w"] if updated else float(state_patch.get("power_w", 0.0) or 0.0),
            "manual_override_until": (
                manual_override_until.isoformat() if manual_override_until else None
            ),
            "suggested_delay_ms": None,
            "error": None,
        }

    async def _dispatch_with_resync(
        self,
        cmd: DeviceCommandRequest,
        device: dict[str, Any],
        caps: list[CapabilityMeta],
        *,
        source: CommandSource,
        room_id: str | None,
        on_manual: Any,
    ) -> DeviceCommandResult:
        result = await self.dispatcher.dispatch(
            cmd,
            caps,
            source=source,
            room_id=room_id,
            on_manual_control=on_manual,
        )
        if result.status == "failed" and result.error and DeviceNotRegisteredError.MARKER in result.error:
            synced = await self.dispatcher.gateway.sync_device(device)
            if synced:
                logger.info("设备 %s 在模拟器侧重新同步成功，自动重试指令", cmd.deviceId)
                return await self.dispatcher.dispatch(
                    cmd,
                    caps,
                    source=source,
                    room_id=room_id,
                    on_manual_control=on_manual,
                )
        return result

    async def _reconcile_timeout(self, device_id: str) -> dict[str, Any] | None:
        try:
            return await self.dispatcher.gateway.get_device_state(device_id)
        except Exception:  # noqa: BLE001
            return None
