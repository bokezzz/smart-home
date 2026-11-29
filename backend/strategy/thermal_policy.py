"""M8.1 四季动态舒适温控计算器（归属：组员 2）。

对应指导书 F5 核心区分点：
- 禁止写死固定温度；
- 按季节（春/夏/秋/冬）与室内外温湿度动态计算目标温度；
- 支持 1℃ 滞回缓冲状态机，避免阈值附近频繁启停；
- 每次调节输出人类可读的调节依据文本。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Season = Literal["spring", "summer", "autumn", "winter"]


@dataclass
class ThermalDecision:
    should_run_ac: bool
    mode: str  # cool | heat | dry | ventilation_advice | off
    target_temp: int | None
    reasoning: str


class DynamicThermalPolicy:
    """基于舒适区间与 1℃ 滞回缓冲的动态温控策略引擎。"""

    def __init__(self, hysteresis: float = 1.0) -> None:
        self.hysteresis = hysteresis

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
        # TODO(组员2): 结合可配置阈值完善四季区间、睡眠补偿与滞回状态机细节
        if season in ("spring", "autumn") and 18.0 <= outdoor_temp <= 26.0:
            return ThermalDecision(
                should_run_ac=False,
                mode="ventilation_advice",
                target_temp=None,
                reasoning=(
                    f"当前处于过渡季节（室外 {outdoor_temp:.1f}℃，室内 {indoor_temp:.1f}℃），"
                    "优先建议开窗自然通风，无需开启空调。"
                ),
            )

        if season == "summer":
            base = 26.0 - (1.0 if humidity >= 70.0 else 0.0) + (1.0 if is_sleep_mode else 0.0)
            target = max(24, min(28, round(base)))
            start_threshold = target + self.hysteresis
            stop_threshold = target - self.hysteresis
            should_run = indoor_temp >= start_threshold if not currently_running else indoor_temp > stop_threshold
            return ThermalDecision(
                should_run_ac=should_run,
                mode="cool" if should_run else "off",
                target_temp=target,
                reasoning=(
                    f"当前室温 {indoor_temp:.1f}℃、湿度 {humidity:.0f}%、室外 {outdoor_temp:.1f}℃，"
                    f"按夏季舒适区间（24~28℃）与 {self.hysteresis:.1f}℃ 滞回缓冲，"
                    f"{'开启制冷并设定目标温度 ' + str(target) + '℃' if should_run else '处于舒适滞回区间，暂不启停空调'}。"
                ),
            )

        # winter 默认区间 18~22℃
        base = 20.0 + (1.0 if outdoor_temp <= 0.0 else 0.0) - (1.0 if is_sleep_mode else 0.0)
        target = max(18, min(22, round(base)))
        start_threshold = target - self.hysteresis
        stop_threshold = target + self.hysteresis
        should_run = indoor_temp <= start_threshold if not currently_running else indoor_temp < stop_threshold
        return ThermalDecision(
            should_run_ac=should_run,
            mode="heat" if should_run else "off",
            target_temp=target,
            reasoning=(
                f"当前室温 {indoor_temp:.1f}℃、室外 {outdoor_temp:.1f}℃，"
                f"按冬季舒适区间（18~22℃）与 {self.hysteresis:.1f}℃ 滞回缓冲，"
                f"{'开启制热并设定目标温度 ' + str(target) + '℃' if should_run else '处于舒适滞回区间，暂不启停空调'}。"
            ),
        )
