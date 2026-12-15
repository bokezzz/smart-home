"""M8.2 场景编排与延时动作执行器（归属：组员 2）。

职责边界（五层单向架构）：
- 只做「该做什么」：解析可配置场景（``scenes.config_json``）、调用温控策略决定空调
  是否真的开机以及目标温度、调用 :class:`PowerSafetyGuard` 为大功率电器注入错峰延时；
- 不写 SQL、不发 HTTP：真实下发一律经 :class:`CommandDispatcher`（控制层）。

场景配置约定（与 ``sql/seed_demo.sql`` 一致）::

    {
      "use_dynamic_thermal": true,        # 是否用 F5 动态温控覆盖空调动作
      "is_sleep_mode": false,             # 睡眠模式（传给温控策略做区间补偿）
      "auto_stagger_high_power": true,    # 是否对多台大功率电器自动错峰
      "actions": [
        {"deviceId": "dev-ac-living", "capability": "power", "value": true, "delay_ms": 0}
      ]
    }
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from backend.control.dispatcher import CommandDispatcher
from backend.models.schemas import CapabilityMeta, DeviceCommandRequest, PowerSafetyConfig
from backend.strategy.safety_guard import PowerSafetyGuard
from backend.strategy.thermal_policy import DynamicThermalPolicy, ThermalDecision

SleepFn = Callable[[float], Awaitable[Any]]

_AC_TYPES = {"ac_wall", "ac_floor", "air_conditioner"}


def _as_capabilities(raw: Any) -> list[CapabilityMeta]:
    """把 devices_by_id 里的能力描述（dict 列表或 CapabilityMeta 列表）归一化。"""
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


class SceneEngine:
    """解析可配置场景（条件 + 动作集 + 延时），结合动态温控生成指令并交由控制层执行。"""

    def __init__(
        self,
        dispatcher: CommandDispatcher,
        thermal_policy: DynamicThermalPolicy,
        power_guard: PowerSafetyGuard | None = None,
        *,
        sleep_fn: SleepFn = asyncio.sleep,
        max_total_delay_ms: int = 60_000,
    ) -> None:
        self.dispatcher = dispatcher
        self.thermal_policy = thermal_policy
        self.power_guard = power_guard
        self._sleep = sleep_fn
        self.max_total_delay_ms = max_total_delay_ms

    # ---- 环境匹配 -------------------------------------------------------
    @staticmethod
    def _room_env_for(device: dict[str, Any], env_snapshot: dict[str, Any]) -> dict[str, Any]:
        """按设备所属房间找环境快照；找不到时回落到首个房间，再回落到全屋字段。"""
        rooms = [r for r in (env_snapshot.get("rooms") or []) if isinstance(r, dict)]
        room_id = str(device.get("room_id") or "")
        for room in rooms:
            if str(room.get("room_id") or "") == room_id:
                return room
        if rooms:
            return rooms[0]
        return {
            "temp": env_snapshot.get("indoor_temp", env_snapshot.get("temp", 26.0)),
            "humidity": env_snapshot.get("humidity", 55.0),
        }

    # ---- 动态温控注入 ---------------------------------------------------
    def _apply_thermal(
        self,
        actions: list[dict[str, Any]],
        env_snapshot: dict[str, Any],
        devices_by_id: dict[str, dict[str, Any]],
        *,
        is_sleep_mode: bool,
    ) -> tuple[list[dict[str, Any]], ThermalDecision | None, list[str]]:
        """对场景中的空调开机动作应用 F5 动态温控：覆盖目标温度/模式，或判定无需开机。"""
        season = str(env_snapshot.get("season") or "summer")
        outdoor = float(env_snapshot.get("outdoor_temp", 30.0) or 30.0)
        planned: list[dict[str, Any]] = []
        decision: ThermalDecision | None = None
        notes: list[str] = []

        for act in actions:
            device_id = str(act.get("deviceId") or act.get("device_id") or "")
            dev = devices_by_id.get(device_id, {})
            is_ac_on = act.get("capability") == "power" and act.get("value") is True and (
                str(dev.get("type_id") or "") in _AC_TYPES or act.get("device_type") in _AC_TYPES
            )
            if not is_ac_on:
                planned.append(dict(act))
                continue

            room_env = self._room_env_for(dev, env_snapshot)
            decision = self.thermal_policy.evaluate(
                season=season,  # type: ignore[arg-type]
                indoor_temp=float(room_env.get("temp", 26.0) or 26.0),
                outdoor_temp=outdoor,
                humidity=float(room_env.get("humidity", 55.0) or 55.0),
                currently_running=bool(dev.get("state", {}).get("power")),
                is_sleep_mode=is_sleep_mode,
            )
            notes.append(decision.reasoning)

            if not decision.should_run_ac:
                skipped = dict(act)
                skipped["skipped"] = True
                skipped["skip_reason"] = "动态温控判定当前室温处于舒适滞回区间，无需开机"
                planned.append(skipped)
                continue

            on_action = dict(act)
            planned.append(on_action)
            if decision.target_temp is not None:
                planned.append(
                    {
                        "deviceId": device_id,
                        "capability": "target_temp",
                        "value": decision.target_temp,
                        "delay_ms": int(act.get("delay_ms", 0) or 0),
                        "derived_by": "thermal_policy",
                    }
                )
            planned.append(
                {
                    "deviceId": device_id,
                    "capability": "mode",
                    "value": decision.mode,
                    "delay_ms": int(act.get("delay_ms", 0) or 0),
                    "derived_by": "thermal_policy",
                }
            )
        return planned, decision, notes

    @staticmethod
    def _evaluate_condition(
        condition: dict[str, Any] | None,
        env_snapshot: dict[str, Any],
    ) -> tuple[bool, str | None]:
        """校验可选场景触发条件（无 condition 或空字典默认满足，兼容既有三场景）。"""
        if not isinstance(condition, dict) or not condition:
            return True, None
        season = str(env_snapshot.get("season") or "summer")
        if condition.get("season") and str(condition["season"]) != season:
            return False, f"场景条件不满足：要求季节为 {condition['season']}，当前为 {season}"
        rooms = [r for r in (env_snapshot.get("rooms") or []) if isinstance(r, dict)]
        target_room = None
        if condition.get("room_id"):
            target_room = next((r for r in rooms if str(r.get("room_id")) == str(condition["room_id"])), None)
        elif rooms:
            target_room = rooms[0]
        if target_room is not None:
            temp = target_room.get("temp")
            hum = target_room.get("humidity")
            if condition.get("min_temp") is not None and temp is not None and float(temp) < float(condition["min_temp"]):
                return False, f"场景条件不满足：室温 {temp}℃ 低于触发下限 {condition['min_temp']}℃"
            if condition.get("max_temp") is not None and temp is not None and float(temp) > float(condition["max_temp"]):
                return False, f"场景条件不满足：室温 {temp}℃ 高于触发上限 {condition['max_temp']}℃"
            if condition.get("min_humidity") is not None and hum is not None and float(hum) < float(condition["min_humidity"]):
                return False, f"场景条件不满足：湿度 {hum}% 低于触发下限 {condition['min_humidity']}%"
            if condition.get("occupied") is not None and bool(target_room.get("occupancy")) != bool(condition["occupied"]):
                return False, f"场景条件不满足：人体存在状态与要求({condition['occupied']})不符"
        return True, None

    # ---- 主流程 ---------------------------------------------------------
    async def trigger_scene(
        self,
        scene_config: dict[str, Any],
        env_snapshot: dict[str, Any],
        devices_by_id: dict[str, dict[str, Any]] | None = None,
        power_config: PowerSafetyConfig | None = None,
        *,
        source: str = "scene",
        on_state_updated: Callable[[str, dict[str, Any]], Awaitable[Any]] | None = None,
        execute_fn: Callable[[DeviceCommandRequest, datetime], Awaitable[dict[str, Any]]] | None = None,
    ) -> dict[str, Any]:
        scene_id = str(scene_config.get("scene_id") or scene_config.get("id") or "")
        scene_name = str(scene_config.get("name") or scene_id)
        season = str(env_snapshot.get("season") or "summer")
        # 浅拷贝每个设备快照，便于同场景内串行开机时实时累计预计负荷
        live_devices: dict[str, dict[str, Any]] = {
            dev_id: {**dev, "state": dict(dev.get("state") or {})}
            for dev_id, dev in (devices_by_id or {}).items()
        }
        actions = [dict(a) for a in (scene_config.get("actions") or []) if isinstance(a, dict)]

        cond_ok, cond_reason = self._evaluate_condition(scene_config.get("condition"), env_snapshot)
        if not cond_ok:
            skipped_actions = [
                {
                    "deviceId": str(a.get("deviceId") or a.get("device_id") or ""),
                    "capability": str(a.get("capability") or ""),
                    "value": a.get("value"),
                    "delay_ms": int(a.get("delay_ms", 0) or 0),
                    "status": "skipped",
                    "error": cond_reason,
                }
                for a in actions
            ]
            return {
                "scene_id": scene_id,
                "scene_name": scene_name,
                "season": season,
                "reasoning": cond_reason or "场景触发条件不满足，已跳过全部动作。",
                "thermal": None,
                "actions": skipped_actions,
                "summary": {"total": len(skipped_actions), "success": 0, "failed": 0, "skipped": len(skipped_actions)},
            }

        reasoning_parts: list[str] = []
        if scene_config.get("use_dynamic_thermal") and actions:
            actions, decision, notes = self._apply_thermal(
                actions,
                env_snapshot,
                live_devices,
                is_sleep_mode=bool(scene_config.get("is_sleep_mode")),
            )
            reasoning_parts.extend(notes)
        else:
            decision = None

        if scene_config.get("auto_stagger_high_power") and self.power_guard is not None and power_config is not None:
            before = {str(a.get("deviceId") or ""): int(a.get("delay_ms", 0) or 0) for a in actions}
            actions = self.power_guard.plan_staggered_actions(actions, live_devices, power_config)
            staggered = [
                f"{a.get('deviceId')} +{int(a.get('delay_ms', 0) or 0)}ms"
                for a in actions
                if int(a.get("delay_ms", 0) or 0) > before.get(str(a.get("deviceId") or ""), 0)
            ]
            if staggered:
                reasoning_parts.append(
                    f"检测到多台大功率电器并发启动（{', '.join(staggered)}），"
                    f"已按 {power_config.stagger_interval_ms}ms 间隔自动错峰。"
                )

        executed: list[dict[str, Any]] = []
        ordered = sorted(enumerate(actions), key=lambda pair: (int(pair[1].get("delay_ms", 0) or 0), pair[0]))
        previous_delay_ms = 0
        accumulated_sleep_ms = 0
        base_now = datetime.now(timezone.utc)
        for order, (_, act) in enumerate(ordered):
            device_id = str(act.get("deviceId") or act.get("device_id") or "")
            capability = str(act.get("capability") or "")
            value = act.get("value")
            planned_delay_ms = max(0, int(act.get("delay_ms", 0) or 0))
            if planned_delay_ms > self.max_total_delay_ms:
                # 绝不把超时的动作截断到同一时刻造成并发冲击，明确跳过并说明原因
                skip_msg = f"计划错峰延时 {planned_delay_ms}ms 超出场景最大时限 {self.max_total_delay_ms}ms，为避免并发启动已跳过"
                reasoning_parts.append(skip_msg)
                executed.append(
                    {
                        "deviceId": device_id,
                        "capability": capability,
                        "value": value,
                        "delay_ms": planned_delay_ms,
                        "derived_by": act.get("derived_by"),
                        "status": "skipped",
                        "error": skip_msg,
                    }
                )
                continue

            delay_ms = planned_delay_ms
            gap_ms = max(0, delay_ms - previous_delay_ms)
            previous_delay_ms = delay_ms
            if gap_ms > 0:
                await self._sleep(gap_ms / 1000)
                accumulated_sleep_ms += gap_ms

            sim_now = base_now + timedelta(milliseconds=accumulated_sleep_ms)
            record: dict[str, Any] = {
                "deviceId": device_id,
                "capability": capability,
                "value": value,
                "delay_ms": delay_ms,
                "derived_by": act.get("derived_by"),
            }
            if act.get("skipped"):
                record.update(status="skipped", error=act.get("skip_reason"))
                executed.append(record)
                continue

            dev = live_devices.get(device_id)
            if dev is None:
                record.update(status="failed", error=f"场景引用了不存在的设备 {device_id}")
                executed.append(record)
                continue

            cmd = DeviceCommandRequest(
                deviceId=device_id,
                capability=capability,
                value=value,
                requestId=f"scene-{scene_id or 'adhoc'}-{order}-{uuid.uuid4().hex[:8]}",
            )

            # 优先走统一并发准入执行协调器（延时结束后按最新数据库负荷重新校验与预占）
            if execute_fn is not None:
                outcome = await execute_fn(cmd, sim_now)
                record.update(
                    status=outcome.get("status", "failed"),
                    retries=outcome.get("retries", 0),
                    state=outcome.get("state"),
                    error=outcome.get("error"),
                    suggested_delay_ms=outcome.get("suggested_delay_ms"),
                )
                if outcome.get("status") == "power_blocked" and outcome.get("error"):
                    reasoning_parts.append(str(outcome["error"]))
                executed.append(record)
                continue

            # 兼容独立单测直接实例化 SceneEngine 而不注入 execute_fn 的路径
            is_turning_on = capability == "power" and value is True
            if is_turning_on and self.power_guard is not None and power_config is not None:
                check = self.power_guard.check_startup(
                    dev,
                    list(live_devices.values()),
                    power_config,
                    now=sim_now,
                )
                if not check.allowed:
                    record.update(
                        status="power_blocked",
                        retries=0,
                        error=check.reason,
                        suggested_delay_ms=check.suggested_delay_ms,
                    )
                    reasoning_parts.append(check.reason)
                    executed.append(record)
                    continue

            result = await self.dispatcher.dispatch(
                cmd,
                _as_capabilities(dev.get("capabilities")),
                source="scene" if source == "scene" else source,  # type: ignore[arg-type]
                room_id=str(dev.get("room_id") or "") or None,
            )
            record.update(
                status=result.status,
                retries=result.retries,
                state=result.state,
                error=result.error,
            )
            if result.status == "success":
                state_patch = dict(result.state or {capability: value})
                rated = float(dev.get("rated_power_w", 0.0) or 0.0)
                if capability == "power" and value is False:
                    state_patch["power_w"] = 0.0
                    dev["current_power_w"] = 0.0
                elif is_turning_on:
                    power_w = float(state_patch.get("power_w", rated) or rated)
                    state_patch["power_w"] = power_w
                    dev["current_power_w"] = power_w
                    if self.power_guard is not None and power_config is not None:
                        is_high = bool(dev.get("is_high_power")) or rated >= power_config.high_power_threshold_w
                        if is_high:
                            self.power_guard.record_high_power_start(now=sim_now)
                dev["state"].update(state_patch)
                if on_state_updated is not None:
                    await on_state_updated(device_id, state_patch)
            executed.append(record)

        success = sum(1 for r in executed if r.get("status") == "success")
        failed = sum(1 for r in executed if r.get("status") in {"failed", "timeout", "offline", "power_blocked"})
        skipped = sum(1 for r in executed if r.get("status") == "skipped")
        reasoning_parts.append(f"场景共 {len(executed)} 个动作：成功 {success}、失败 {failed}、跳过 {skipped}。")

        return {
            "scene_id": scene_id,
            "scene_name": scene_name,
            "season": season,
            "reasoning": " ".join(reasoning_parts),
            "thermal": (
                {
                    "mode": decision.mode,
                    "target_temp": decision.target_temp,
                    "should_run_ac": decision.should_run_ac,
                }
                if decision is not None
                else None
            ),
            "actions": executed,
            "summary": {"total": len(executed), "success": success, "failed": failed, "skipped": skipped},
        }
