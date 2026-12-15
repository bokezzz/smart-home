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

import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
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

    def record_high_power_start(self, now: datetime | None = None) -> datetime | None:
        previous = self._last_high_power_start_at
        self._last_high_power_start_at = now or datetime.now(timezone.utc)
        return previous

    def restore_high_power_start(self, previous: datetime | None, expected_current: datetime | None = None) -> None:
        """开机预占失败时回滚启动时间戳，仅在尚未被更新的启动覆盖时生效。"""
        if expected_current is None or self._last_high_power_start_at == expected_current:
            self._last_high_power_start_at = previous

    def plan_staggered_actions(
        self,
        actions: list[dict[str, Any]],
        devices_by_id: dict[str, dict[str, Any]],
        config: PowerSafetyConfig,
    ) -> list[dict[str, Any]]:
        """为一键场景中的大功率电器开机动作按原始延时与 power_priority 自动注入错峰延时，避免同一时刻启动。"""
        planned = [dict(act) for act in actions]
        high_power_slots: list[tuple[int, int, int]] = []
        for idx, item in enumerate(planned):
            dev = devices_by_id.get(str(item.get("deviceId", "")), {})
            rated = float(dev.get("rated_power_w", 0.0) or 0.0)
            is_high = bool(dev.get("is_high_power")) or rated >= config.high_power_threshold_w
            is_turning_on = item.get("capability") == "power" and item.get("value") is True
            if is_high and is_turning_on:
                orig_delay = max(0, int(item.get("delay_ms", 0) or 0))
                priority = int(dev.get("power_priority", 5) or 5)
                high_power_slots.append((orig_delay, priority, idx))

        # 尊重原始延时顺序，同延时按优先级数值小者先启动，同优先级保持原动作顺序
        high_power_slots.sort(key=lambda item: (item[0], item[1], item[2]))
        last_scheduled_ms: int | None = None
        for orig_delay, _, idx in high_power_slots:
            if last_scheduled_ms is None:
                scheduled = orig_delay
            else:
                scheduled = max(orig_delay, last_scheduled_ms + config.stagger_interval_ms)
            planned[idx]["delay_ms"] = scheduled
            last_scheduled_ms = scheduled
        return planned


# ---------------------------------------------------------------------------
# M9 扩展：高危操作意图识别与二次确认令牌（评审 R06 整改，2026-12-14）
# ---------------------------------------------------------------------------

_DANGEROUS_KEYWORDS: tuple[str, ...] = (
    "全屋",
    "所有设备",
    "全部设备",
    "全部关闭",
    "一键关闭",
    "关闭全部",
    "关掉全部",
    "总断电",
    "总闸断电",
    "断掉总闸",
    "离家断电",
)
_DANGEROUS_ACTIONS: frozenset[str] = frozenset(
    {"power_off_all", "master_off", "whole_home_off", "shutdown_all", "cut_power"}
)
_ALL_SCOPE: frozenset[str] = frozenset({"all", "whole_home", "global", "house"})
_OFF_ACTIONS: frozenset[str] = frozenset({"off", "power_off", "turn_off", "disable"})
_BULK_TARGET_THRESHOLD = 3


@dataclass(frozen=True)
class ConfirmTokenRecord:
    user_id: str
    intent_digest: str
    expires_at: datetime


class HighRiskCommandGuard:
    """高危操作（全屋/批量关闭、总断电）意图识别 + 绑定用户与有效期的二次确认令牌。

    - ``is_dangerous(raw_text, parsed_quad)`` 同时检查原始文本关键词与结构化语义，
      避免「把家里电器都关了吧」这类委婉表达被漏判；
    - ``create_confirm_token(user_id, intent=...)`` 生成一次性令牌，默认 120 s TTL；
    - ``consume_confirm_token(token, user_id, intent=...)`` 校验归属 / 有效期 / 意图匹配，
      消费即失效，并顺带清理过期条目，防止令牌表随运行时间无界增长。
    """

    def __init__(self, ttl_seconds: int = 120) -> None:
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds 必须为正数")
        self.ttl_seconds = ttl_seconds
        self._pending_tokens: dict[str, ConfirmTokenRecord] = {}

    @staticmethod
    def _digest(intent: str) -> str:
        return hashlib.sha256((intent or "").strip().encode("utf-8")).hexdigest()[:16]

    # ---- 意图识别 -------------------------------------------------------
    def is_dangerous(self, raw_text: str = "", parsed_quad: dict[str, Any] | None = None) -> tuple[bool, str]:
        """返回 ``(是否高危, 判定依据)``；安全操作返回 ``(False, "")``。"""
        text = (raw_text or "").strip()
        for keyword in _DANGEROUS_KEYWORDS:
            if keyword in text:
                return True, f"命中高危关键词「{keyword}」"

        quad = parsed_quad or {}
        action = str(quad.get("action") or quad.get("intent") or "").strip().lower()
        scope = str(quad.get("scope") or quad.get("target_scope") or "").strip().lower()

        if action in _DANGEROUS_ACTIONS:
            return True, f"语义解析为高危动作 action={action}"
        if scope in _ALL_SCOPE and action in _OFF_ACTIONS:
            return True, f"语义解析为全屋关闭（scope={scope}, action={action}）"

        targets = quad.get("targets") or quad.get("device_ids") or []
        if isinstance(targets, list) and len(targets) >= _BULK_TARGET_THRESHOLD and action in _OFF_ACTIONS:
            return True, f"语义解析为批量关闭 {len(targets)} 台设备"
        return False, ""

    # ---- 确认令牌 -------------------------------------------------------
    def _purge_expired(self, now: datetime) -> None:
        expired = [token for token, record in self._pending_tokens.items() if record.expires_at <= now]
        for token in expired:
            self._pending_tokens.pop(token, None)

    def create_confirm_token(
        self,
        user_id: str,
        *,
        intent: str = "",
        now: datetime | None = None,
    ) -> str:
        now_ts = now or datetime.now(timezone.utc)
        self._purge_expired(now_ts)
        token = secrets.token_urlsafe(16)
        self._pending_tokens[token] = ConfirmTokenRecord(
            user_id=str(user_id),
            intent_digest=self._digest(intent),
            expires_at=now_ts + timedelta(seconds=self.ttl_seconds),
        )
        return token

    def consume_confirm_token(
        self,
        token: str,
        user_id: str,
        *,
        intent: str = "",
        now: datetime | None = None,
    ) -> tuple[bool, str]:
        now_ts = now or datetime.now(timezone.utc)
        self._purge_expired(now_ts)
        record = self._pending_tokens.get(token)
        if record is None:
            return False, "确认令牌无效或已被使用"
        if record.user_id != str(user_id):
            return False, "确认令牌不属于当前用户，拒绝越权确认"
        if now_ts >= record.expires_at:
            self._pending_tokens.pop(token, None)
            return False, "确认令牌已过期，请重新发起操作"
        if intent and record.intent_digest != self._digest(intent):
            return False, "确认令牌与当前操作意图不匹配"
        self._pending_tokens.pop(token, None)
        return True, "ok"

    def pending_count(self) -> int:
        """当前未消费的令牌数量（供观测，确认过期条目已被清理）。"""
        return len(self._pending_tokens)
