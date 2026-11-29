"""M5.1 设备类型与能力元数据仓储（归属：组员 1）。"""

from abc import ABC, abstractmethod
from typing import Any


class DeviceTypeRepository(ABC):
    @abstractmethod
    def list_types(self) -> list[dict[str, Any]]:
        """获取全部家具/设备类型模板与 capabilities 元数据。"""

    @abstractmethod
    def get_type(self, type_id: str) -> dict[str, Any] | None:
        """按 type_id 查询单个类型的能力定义。"""

    @abstractmethod
    def register_type(self, type_def: dict[str, Any]) -> dict[str, Any]:
        """配置化注册新设备类型，无需修改控制层与前端核心代码。"""
