"""M5.2 设备实例、状态日志、环境日志与规则配置仓储（归属：组员 1）。"""

from abc import ABC, abstractmethod
from typing import Any


class DeviceStateRepository(ABC):
    @abstractmethod
    def list_devices(self) -> list[dict[str, Any]]:
        """获取全部设备实例及其最新状态与在线标志。"""

    @abstractmethod
    def get_device(self, device_id: str) -> dict[str, Any] | None:
        """查询单个设备实例。"""

    @abstractmethod
    def update_device_state(self, device_id: str, state_patch: dict[str, Any], online: bool = True) -> dict[str, Any]:
        """更新单一数据源设备状态并写入历史状态日志。"""

    @abstractmethod
    def get_state_logs(self, device_id: str, limit: int = 50) -> list[dict[str, Any]]:
        """查询设备状态时间序列日志（供 F4 历史曲线使用）。"""

    @abstractmethod
    def save_env_snapshot(self, env_data: dict[str, Any]) -> None:
        """记录房间环境传感快照。"""

    @abstractmethod
    def get_latest_env(self) -> dict[str, Any]:
        """获取最新室内外环境参数。"""


class RuleConfigRepository(ABC):
    @abstractmethod
    def list_scenes(self) -> list[dict[str, Any]]:
        """读取可配置场景列表（回家/离家/睡眠及自定义场景）。"""

    @abstractmethod
    def upsert_scene(self, scene_data: dict[str, Any]) -> dict[str, Any]:
        """新增或修改场景配置（支持现场即兴修改）。"""

    @abstractmethod
    def delete_scene(self, scene_id: str) -> bool:
        """删除自定义场景。"""

    @abstractmethod
    def get_adaptive_config(self) -> dict[str, Any]:
        """读取 E1 环境自适应阈值与冲突优先级配置。"""

    @abstractmethod
    def update_adaptive_config(self, config: dict[str, Any]) -> dict[str, Any]:
        """更新 E1 环境自适应配置。"""

    @abstractmethod
    def get_power_safety_config(self) -> dict[str, Any]:
        """读取居家用电安全阈值与分回路功率上限配置。"""

    @abstractmethod
    def update_power_safety_config(self, config: dict[str, Any]) -> dict[str, Any]:
        """更新居家用电安全阈值与分回路功率上限配置（支持现场即兴修改生效）。"""
