"""M4.3 家具物品与导入导出仓储（归属：组长，含 JSON/CSV 批量导入导出）。"""

from abc import ABC, abstractmethod
from typing import Any


class FurnitureRepository(ABC):
    @abstractmethod
    def list_furniture(self, room_id: str | None = None, category: str | None = None, q: str | None = None) -> list[dict[str, Any]]:
        """按房间、类别筛选及关键字搜索家具物品。"""

    @abstractmethod
    def create_furniture(self, data: dict[str, Any]) -> dict[str, Any]:
        """新增家具实例；若为智能设备，同步创建绑定设备实例。"""

    @abstractmethod
    def update_furniture(self, furniture_id: str, data: dict[str, Any]) -> dict[str, Any] | None:
        """更新家具坐标、朝向或属性。"""

    @abstractmethod
    def delete_furniture(self, furniture_id: str) -> bool:
        """删除家具及关联设备实例。"""

    @abstractmethod
    def export_furniture(self, fmt: str = "json") -> str:
        """批量导出 JSON 或 CSV 字符串。"""

    @abstractmethod
    def import_furniture(self, raw_content: str, fmt: str = "json") -> int:
        """批量事务导入 JSON 或 CSV，返回成功导入条数。"""
