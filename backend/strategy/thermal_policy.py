"""M8.1 四季动态舒适温控计算器（归属：组员 2）。

对应指导书 F5 核心区分点：
- 禁止写死固定温度；
- 按季节（春/夏/秋/冬）与室内外温湿度动态计算目标温度；
- 支持 1℃ 滞回缓冲状态机，避免阈值附近频繁启停；
- 每次调节输出人类可读的调节依据文本。

评审 R05 整改（2026-12-14）：
1. 过渡季（春/秋）不再直接掉进冬季制热分支——室外 >26℃ 走制冷评估（秋老虎），
   室外 <18℃ 走制热评估，18~26℃ 才建议自然通风；
2. 夏季/冬季舒适区间、高湿阈值、睡眠补偿、冬季严寒补偿与滞回步长全部收敛到
   :class:`ThermalThresholds`，支持通过 ``from_rules()`` 从
   ``adaptive_configs.rules_json["thermal"]`` 注入，保留默认配置兜底；
3. 调节依据文本中的区间数字随配置同步生效（不再硬编码 24~28℃ / 18~22℃ 字样）。
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields
from typing import Any, Literal

Season = Literal["spring", "summer", "autumn", "winter"]


@dataclass(frozen=True)
class ThermalThresholds:
    """动态温控可配置阈值（默认值即 v3.0 需求规格书中的舒适区间）。"""

    # 夏季制冷舒适区间与基准
    summer_min: float = 24.0
    summer_max: float = 28.0
    summer_base: float = 26.0
    # 冬季制热舒适区间与基准
    winter_min: float = 18.0
    winter_max: float = 22.0
    winter_base: float = 20.0
    # 湿度：达到阈值后目标温度下探 humidity_offset（更凉爽、除湿）
    high_humidity_pct: float = 70.0
    humidity_offset: float = 1.0
    # 睡眠模式：夏夜取区间上限更省电，冬夜取区间下限更舒适
    sleep_offset: float = 1.0
    # 冬季室外严寒（<= outdoor_cold）时目标温度上抬
    outdoor_cold: float = 0.0
    outdoor_cold_offset: float = 1.0
    # 过渡季自然通风区间（室外温度落在此区间内不启停空调）
    vent_min: float = 18.0
    vent_max: float = 26.0
    # 滞回缓冲步长（℃）
    hysteresis: float = 1.0


@dataclass
class ThermalDecision:
    should_run_ac: bool
    mode: str  # cool | heat | dry | ventilation_advice | off
    target_temp: int | None
    reasoning: str


class DynamicThermalPolicy:
    """基于舒适区间与 1℃ 滞回缓冲的动态温控策略引擎。"""

    def __init__(
        self,
        hysteresis: float = 1.0,
        thresholds: ThermalThresholds | None = None,
    ) -> None:
        if thresholds is not None:
            self.thresholds = thresholds
        else:
            self.thresholds = ThermalThresholds(hysteresis=hysteresis)

    # ---- 配置注入 -------------------------------------------------------
    @classmethod
    def from_rules(cls, rules: dict[str, Any] | None) -> "DynamicThermalPolicy":
        """从 ``adaptive_configs.rules_json`` 构造策略。

        支持 ``{"thermal": {...}}`` 命名空间写法，也兼容把阈值直接平铺在顶层；
        未知字段忽略，缺失字段回落默认值，保证前端/组员 1 改一半配置时仍可运行。
        """
        rules = rules or {}
        raw = rules.get("thermal") if isinstance(rules.get("thermal"), dict) else rules
        known = {f.name for f in fields(ThermalThresholds)}
        overrides: dict[str, float] = {}
        for key, value in (raw or {}).items():
            if key not in known:
                continue
            try:
                overrides[key] = float(value)
            except (TypeError, ValueError):
                continue
        return cls(thresholds=ThermalThresholds(**overrides))

    def describe(self) -> dict[str, Any]:
        """输出当前生效阈值，便于前端「调节依据」页与答辩现场展示。"""
        return asdict(self.thresholds)

    # ---- 主流程 ---------------------------------------------------------
    def evaluate(
        self,
        *,
        season: Season,
        indoor_temp: float,
        outdoor_temp: float,
        humidity: float,
        currently_running: bool = False,
        is_sleep_mode: bool = False,
    ) -> ThermalDecision:
        t = self.thresholds

        if season in ("spring", "autumn"):
            if outdoor_temp > t.vent_max:
                return self._cool(
                    indoor_temp=indoor_temp,
                    outdoor_temp=outdoor_temp,
                    humidity=humidity,
                    currently_running=currently_running,
                    is_sleep_mode=is_sleep_mode,
                    note=(
                        f"过渡季室外 {outdoor_temp:.1f}℃ 偏热（秋老虎），"
                        f"超过自然通风上限 {t.vent_max:.0f}℃，改走制冷评估。"
                    ),
                )
            if outdoor_temp < t.vent_min:
                return self._heat(
                    indoor_temp=indoor_temp,
                    outdoor_temp=outdoor_temp,
                    humidity=humidity,
                    currently_running=currently_running,
                    is_sleep_mode=is_sleep_mode,
                    note=(
                        f"过渡季室外 {outdoor_temp:.1f}℃ 偏冷，"
                        f"低于自然通风下限 {t.vent_min:.0f}℃，改走制热评估。"
                    ),
                )
            return ThermalDecision(
                should_run_ac=False,
                mode="ventilation_advice",
                target_temp=None,
                reasoning=(
                    f"当前处于过渡季节（室外 {outdoor_temp:.1f}℃ 落在自然通风区间 "
                    f"{t.vent_min:.0f}~{t.vent_max:.0f}℃，室内 {indoor_temp:.1f}℃、湿度 {humidity:.0f}%），"
                    "优先建议开窗自然通风，无需开启空调。"
                ),
            )

        if season == "summer":
            return self._cool(
                indoor_temp=indoor_temp,
                outdoor_temp=outdoor_temp,
                humidity=humidity,
                currently_running=currently_running,
                is_sleep_mode=is_sleep_mode,
                note="",
            )
        return self._heat(
            indoor_temp=indoor_temp,
            outdoor_temp=outdoor_temp,
            humidity=humidity,
            currently_running=currently_running,
            is_sleep_mode=is_sleep_mode,
            note="",
        )

    # ---- 分支实现 -------------------------------------------------------
    def _cool(
        self,
        *,
        indoor_temp: float,
        outdoor_temp: float,
        humidity: float,
        currently_running: bool,
        is_sleep_mode: bool,
        note: str,
    ) -> ThermalDecision:
        t = self.thresholds
        base = t.summer_base
        reasons: list[str] = []
        if humidity >= t.high_humidity_pct:
            base -= t.humidity_offset
            reasons.append(f"湿度 {humidity:.0f}% 达到高湿阈值 {t.high_humidity_pct:.0f}%，目标温度下探 {t.humidity_offset:.1f}℃")
        if is_sleep_mode:
            base += t.sleep_offset
            reasons.append(f"睡眠模式取舒适区间上限，目标温度上抬 {t.sleep_offset:.1f}℃")
        target = int(max(t.summer_min, min(t.summer_max, round(base))))
        start_threshold = target + t.hysteresis
        stop_threshold = target - t.hysteresis
        should_run = indoor_temp >= start_threshold if not currently_running else indoor_temp > stop_threshold
        if should_run:
            reasons.insert(
                0,
                f"室温 {indoor_temp:.1f}℃ 高于启动阈值 {start_threshold:.1f}℃"
                if not currently_running
                else f"室温 {indoor_temp:.1f}℃ 仍高于停机阈值 {stop_threshold:.1f}℃，保持制冷",
            )
            action = f"开启制冷并设定目标温度 {target}℃"
        else:
            reasons.insert(
                0,
                f"室温 {indoor_temp:.1f}℃ 未达启动阈值 {start_threshold:.1f}℃"
                if not currently_running
                else f"室温 {indoor_temp:.1f}℃ 已低于停机阈值 {stop_threshold:.1f}℃，进入停机区间",
            )
            action = "处于舒适滞回区间，暂不启停空调"
        prefix = f"{note}" if note else ""
        return ThermalDecision(
            should_run_ac=should_run,
            mode="cool" if should_run else "off",
            target_temp=target,
            reasoning=(
                f"{prefix}当前室温 {indoor_temp:.1f}℃、湿度 {humidity:.0f}%、室外 {outdoor_temp:.1f}℃，"
                f"按夏季舒适区间（{t.summer_min:.0f}~{t.summer_max:.0f}℃）与 {t.hysteresis:.1f}℃ 滞回缓冲："
                f"{'；'.join(reasons)}，{action}。"
            ),
        )

    def _heat(
        self,
        *,
        indoor_temp: float,
        outdoor_temp: float,
        humidity: float,
        currently_running: bool,
        is_sleep_mode: bool,
        note: str,
    ) -> ThermalDecision:
        t = self.thresholds
        base = t.winter_base
        reasons: list[str] = []
        if outdoor_temp <= t.outdoor_cold:
            base += t.outdoor_cold_offset
            reasons.append(f"室外 {outdoor_temp:.1f}℃ 低于严寒阈值 {t.outdoor_cold:.0f}℃，目标温度上抬 {t.outdoor_cold_offset:.1f}℃")
        if is_sleep_mode:
            base -= t.sleep_offset
            reasons.append(f"睡眠模式取舒适区间下限，目标温度下探 {t.sleep_offset:.1f}℃")
        target = int(max(t.winter_min, min(t.winter_max, round(base))))
        start_threshold = target - t.hysteresis
        stop_threshold = target + t.hysteresis
        should_run = indoor_temp <= start_threshold if not currently_running else indoor_temp < stop_threshold
        if should_run:
            reasons.insert(
                0,
                f"室温 {indoor_temp:.1f}℃ 低于启动阈值 {start_threshold:.1f}℃"
                if not currently_running
                else f"室温 {indoor_temp:.1f}℃ 仍低于停机阈值 {stop_threshold:.1f}℃，保持制热",
            )
            action = f"开启制热并设定目标温度 {target}℃"
        else:
            reasons.insert(
                0,
                f"室温 {indoor_temp:.1f}℃ 高于启动阈值 {start_threshold:.1f}℃"
                if not currently_running
                else f"室温 {indoor_temp:.1f}℃ 已高于停机阈值 {stop_threshold:.1f}℃，进入停机区间",
            )
            action = "处于舒适滞回区间，暂不启停空调"
        prefix = f"{note}" if note else ""
        return ThermalDecision(
            should_run_ac=should_run,
            mode="heat" if should_run else "off",
            target_temp=target,
            reasoning=(
                f"{prefix}当前室温 {indoor_temp:.1f}℃、室外 {outdoor_temp:.1f}℃、湿度 {humidity:.0f}%，"
                f"按冬季舒适区间（{t.winter_min:.0f}~{t.winter_max:.0f}℃）与 {t.hysteresis:.1f}℃ 滞回缓冲："
                f"{'；'.join(reasons)}，{action}。"
            ),
        )
