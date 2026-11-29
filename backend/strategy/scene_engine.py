"""M8.2 场景编排与延时动作执行器（归属：组员 2）。"""

from __future__ import annotations

from typing import Any
from backend.control.dispatcher import CommandDispatcher
from backend.strategy.thermal_policy import DynamicThermalPolicy


class SceneEngine:
    """解析可配置场景（条件 + 动作集 + 延时），结合动态温控生成指令并交由控制层执行。"""

    def __init__(self, dispatcher: CommandDispatcher, thermal_policy: DynamicThermalPolicy) -> None:
        self.dispatcher = dispatcher
        self.thermal_policy = thermal_policy

    async def trigger_scene(self, scene_config: dict[str, Any], env_snapshot: dict[str, Any]) -> dict[str, Any]:
        # TODO(组员2): 按 scene_config 动作集与 delay_ms 顺序编排并调用 dispatcher.dispatch
        return {
            "scene_id": scene_config.get("scene_id", ""),
            "scene_name": scene_config.get("name", ""),
            "season": env_snapshot.get("season", "summer"),
            "reasoning": "待组员 2 接入完整动态场景编排逻辑",
            "actions": [],
        }
