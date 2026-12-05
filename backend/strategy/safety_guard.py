"""M9 居家用电安全与防大功率并发过载引擎（v3.0 核心亮点，归属：组员 2）。

核心职责（纯策略计算，不直连数据库、不直接发 HTTP）：
1. 汇总全屋实时总功率与分电路回路负载率（正常 / 预警 / 过载）；
2. 防多台大功率电器同一时刻启动：
   - 限制同时运行的大功率电器台数；
   - 校验全屋总功率上限与分回路功率上限（如厨房回路 4000W）；
   - 限制大功率电器瞬时并发启动间隔（错峰窗口），返回建议延时；
3. 为 F5 一键场景自动编排大功率电器错峰延时启动队列。
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from backend.models.schemas import CircuitLoad, PowerCheckResult, PowerLoadSummary, PowerSafetyConfig


class PowerSafetyGuard:
    """居家用电安全守卫：过载拦截、并发台数限制与大功率错峰调度。"""

    def __init__(self) -> None:
        self._last_high_power_start_at: datetime | None = None

    def summarize_load(
        self,
        devices: list[dict[str, Any]],
        config: PowerSafetyConfig,
    ) -> PowerLoadSummary:
        circuit_power: dict[str, float] = {k: 0.0 for k in config.circuit_limits}
        circuit_devices: dict[str, list[str]] = {k: [] for k in config.circuit_limits}
        total_power = 0.0
        active_high_power = 0

        for dev in devices:
            power = float(dev.get("current_power_w", 0.0) or 0.0)
            if power <= 0:
                continue
            total_power += power
            circuit = str(dev.get("circuit") or "general")
            circuit_power[circuit] = circuit_power.get(circuit, 0.0) + power
            circuit_devices.setdefault(circuit, []).append(str(dev.get("name") or dev.get("device_id")))
            rated = float(dev.get("rated_power_w", power) or power)
            if dev.get("is_high_power") or rated >= config.high_power_threshold_w:
                active_high_power += 1

        circuits: list[CircuitLoad] = []
        for c_name, c_power in circuit_power.items():
            limit = float(config.circuit_limits.get(c_name, config.max_total_power_w))
            ratio = round(c_power / limit, 4) if limit > 0 else 0.0
            c_status = "overload" if c_power > limit else ("warning" if ratio >= config.warn_ratio else "normal")
            circuits.append(
                CircuitLoad(
                    circuit=c_name,
                    current_power_w=round(c_power, 1),
                    limit_power_w=limit,
                    load_ratio=ratio,
                    status=c_status,
                    active_devices=circuit_devices.get(c_name, []),
                )
            )

        total_ratio = round(total_power / config.max_total_power_w, 4) if config.max_total_power_w > 0 else 0.0
        total_status = (
            "overload"
            if total_power > config.max_total_power_w
            else ("warning" if total_ratio >= config.warn_ratio else "normal")
        )
        return PowerLoadSummary(
            total_power_w=round(total_power, 1),
            max_total_power_w=config.max_total_power_w,
            load_ratio=total_ratio,
            status=total_status,
            active_high_power_count=active_high_power,
            max_concurrent_high_power=config.max_concurrent_high_power,
            circuits=circuits,
        )

    def check_startup(
        self,
        target_device: dict[str, Any],
        running_devices: list[dict[str, Any]],
        config: PowerSafetyConfig,
        *,
        now: datetime | None = None,
    ) -> PowerCheckResult:
        """在电器开机前校验总功率、分回路上限、并发台数与瞬时错峰窗口。"""
        now_ts = now or datetime.now(timezone.utc)
        target_id = str(target_device.get("device_id", ""))
        target_name = str(target_device.get("name") or target_id)
        target_rated = float(target_device.get("rated_power_w", 0.0) or 0.0)
        target_circuit = str(target_device.get("circuit") or "general")
        is_target_high = bool(target_device.get("is_high_power")) or target_rated >= config.high_power_threshold_w

        other_running = [d for d in running_devices if str(d.get("device_id")) != target_id and float(d.get("current_power_w", 0.0) or 0.0) > 0]
        cur_total = sum(float(d.get("current_power_w", 0.0) or 0.0) for d in other_running)
        cur_circuit = sum(
            float(d.get("current_power_w", 0.0) or 0.0)
            for d in other_running
            if str(d.get("circuit") or "general") == target_circuit
        )
        projected_total = round(cur_total + target_rated, 1)
        projected_circuit = round(cur_circuit + target_rated, 1)

        high_power_running = [
            d
            for d in other_running
            if d.get("is_high_power") or float(d.get("rated_power_w", d.get("current_power_w", 0.0)) or 0.0) >= config.high_power_threshold_w
        ]
        conflict_names = [str(d.get("name") or d.get("device_id")) for d in high_power_running]

        # 1. 分回路功率上限校验（如厨房回路 4000W）
        circuit_limit = float(config.circuit_limits.get(target_circuit, config.max_total_power_w))
        if projected_circuit > circuit_limit:
            circuit_conflicts = [
                str(d.get("name") or d.get("device_id"))
                for d in other_running
                if str(d.get("circuit") or "general") == target_circuit
            ]
            return PowerCheckResult(
                allowed=False,
                reason=(
                    f"用电安全拦截：开启「{target_name}」({target_rated:.0f}W) 将使 {target_circuit} 回路功率达 "
                    f"{projected_circuit:.0f}W，超过安全上限 {circuit_limit:.0f}W。"
                ),
                projected_total_power_w=projected_total,
                projected_circuit_power_w=projected_circuit,
                conflict_devices=circuit_conflicts,
            )

        # 2. 全屋总功率上限校验
        if projected_total > config.max_total_power_w:
            return PowerCheckResult(
                allowed=False,
                reason=(
                    f"用电安全拦截：开启「{target_name}」({target_rated:.0f}W) 将使全屋总功率达 "
                    f"{projected_total:.0f}W，超过总闸上限 {config.max_total_power_w:.0f}W。"
                ),
                projected_total_power_w=projected_total,
                projected_circuit_power_w=projected_circuit,
                conflict_devices=conflict_names,
            )

        # 3. 大功率电器同时运行台数限制
        if is_target_high and len(high_power_running) >= config.max_concurrent_high_power:
            return PowerCheckResult(
                allowed=False,
                reason=(
                    f"用电安全拦截：当前已有 {len(high_power_running)} 台大功率电器运行中"
                    f"（{', '.join(conflict_names)}），达到并发上限 {config.max_concurrent_high_power} 台，请先关闭其一再开启「{target_name}」。"
                ),
                projected_total_power_w=projected_total,
                projected_circuit_power_w=projected_circuit,
                conflict_devices=conflict_names,
            )

        # 4. 大功率电器瞬时并发启动错峰窗口校验
        if is_target_high and self._last_high_power_start_at is not None and config.stagger_interval_ms > 0:
            elapsed_ms = int((now_ts - self._last_high_power_start_at).total_seconds() * 1000)
            if 0 <= elapsed_ms < config.stagger_interval_ms:
                remain_ms = config.stagger_interval_ms - elapsed_ms
                return PowerCheckResult(
                    allowed=False,
                    reason=(
                        f"错峰启动保护：刚有大功率电器启动，为避免瞬时冲击电流过载，"
                        f"请延时 {remain_ms}ms 后再启动「{target_name}」。"
                    ),
                    projected_total_power_w=projected_total,
                    projected_circuit_power_w=projected_circuit,
                    suggested_delay_ms=remain_ms,
                    conflict_devices=conflict_names,
                )

        return PowerCheckResult(
            allowed=True,
            reason=f"用电安全校验通过：预计总功率 {projected_total:.0f}W / {config.max_total_power_w:.0f}W。",
            projected_total_power_w=projected_total,
            projected_circuit_power_w=projected_circuit,
        )

    def record_high_power_start(self, now: datetime | None = None) -> None:
        self._last_high_power_start_at = now or datetime.now(timezone.utc)

    def plan_staggered_actions(
        self,
        actions: list[dict[str, Any]],
        devices_by_id: dict[str, dict[str, Any]],
        config: PowerSafetyConfig,
    ) -> list[dict[str, Any]]:
        """为一键场景中的大功率电器开机动作自动注入错峰延时，避免同一时刻启动。"""
        planned: list[dict[str, Any]] = []
        high_power_index = 0
        for act in actions:
            item = dict(act)
            dev = devices_by_id.get(str(item.get("deviceId", "")), {})
            rated = float(dev.get("rated_power_w", 0.0) or 0.0)
            is_high = bool(dev.get("is_high_power")) or rated >= config.high_power_threshold_w
            is_turning_on = item.get("capability") == "power" and item.get("value") is True
            if is_high and is_turning_on:
                min_delay = high_power_index * config.stagger_interval_ms
                item["delay_ms"] = max(int(item.get("delay_ms", 0) or 0), min_delay)
                high_power_index += 1
            planned.append(item)
        return planned
