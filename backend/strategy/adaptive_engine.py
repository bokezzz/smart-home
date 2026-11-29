"""M8.3 E1 环境自适应与冲突仲裁引擎（归属：组员 2）。

核心职责：
1. 根据房间光照、湿度、人体存在状态触发自动开灯、高湿除湿、无人关闭；
2. 明确多目标冲突仲裁优先级（如安全/离家 > 手动接管 > 除湿 > 节能无人关闭 > 光照补光）；
3. 维护房间级“手动接管让位窗口”（用户手动操作后自动策略暂停 N 分钟，支持主动释放）。
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any


class AdaptiveEngine:
    def __init__(self, override_minutes: int = 30) -> None:
        self.override_minutes = override_minutes
        self._manual_overrides: dict[str, datetime] = {}

    def mark_manual_override(self, room_id: str) -> datetime:
        until = datetime.now(timezone.utc) + timedelta(minutes=self.override_minutes)
        self._manual_overrides[room_id] = until
        return until

    def release_manual_override(self, room_id: str) -> None:
        self._manual_overrides.pop(room_id, None)

    def is_overridden(self, room_id: str) -> bool:
        until = self._manual_overrides.get(room_id)
        if until is None:
            return False
        if datetime.now(timezone.utc) >= until:
            self._manual_overrides.pop(room_id, None)
            return False
        return True

    def evaluate_room(self, room_env: dict[str, Any], config: dict[str, Any]) -> list[dict[str, Any]]:
        """返回建议下发的四元组指令列表（若处于手动接管窗口则返回空列表）。"""
        room_id = room_env.get("room_id", "")
        if self.is_overridden(room_id):
            return []
        # TODO(组员2): 实现光照/高湿/无人联动规则与冲突仲裁优先级
        return []
