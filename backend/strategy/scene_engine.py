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

    # ---- 主流程 ---------------------------------------------------------
    async def trigger_scene(
        self,
        scene_config: dict[str, Any],
        env_snapshot: dict[str, Any],
        devices_by_id: dict[str, dict[str, Any]] | None = None,
        power_config: PowerSafetyConfig | None = None,
        *,
        source: str = "scene",
    ) -> dict[str, Any]:
        scene_id = str(scene_config.get("scene_id") or scene_config.get("id") or "")
        scene_name = str(scene_config.get("name") or scene_id)
        season = str(env_snapshot.get("season") or "summer")
        devices_by_id = devices_by_id or {}
        actions = [dict(a) for a in (scene_config.get("actions") or []) if isinstance(a, dict)]

        reasoning_parts: list[str] = []
        if scene_config.get("use_dynamic_thermal") and actions:
            actions, decision, notes = self._apply_thermal(
                actions,
                env_snapshot,
                devices_by_id,
                is_sleep_mode=bool(scene_config.get("is_sleep_mode")),
            )
            reasoning_parts.extend(notes)
        else:
            decision = None

        if scene_config.get("auto_stagger_high_power") and self.power_guard is not None and power_config is not None:
            before = {str(a.get("deviceId") or ""): int(a.get("delay_ms", 0) or 0) for a in actions}
            actions = self.power_guard.plan_staggered_actions(actions, devices_by_id, power_config)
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
        for order, (_, act) in enumerate(ordered):
            device_id = str(act.get("deviceId") or act.get("device_id") or "")
            capability = str(act.get("capability") or "")
            value = act.get("value")
            delay_ms = max(0, min(int(act.get("delay_ms", 0) or 0), self.max_total_delay_ms))
            gap_ms = max(0, delay_ms - previous_delay_ms)
            previous_delay_ms = delay_ms
            if gap_ms > 0:
                await self._sleep(gap_ms / 1000)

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

            dev = devices_by_id.get(device_id)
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
