"""M4.2 房间与平面图仓储（归属：组长，与前端 3D 平面图 JSON 及米制坐标垂直打通）。"""

from abc import ABC, abstractmethod
from typing import Any


class FloorplanRepository(ABC):
    @abstractmethod
    def get_floorplan(self) -> dict[str, Any]:
        """读取当前家庭完整平面图 JSON（统一米制坐标）。"""

    @abstractmethod
    def save_floorplan(self, payload: dict[str, Any]) -> dict[str, Any]:
        """事务保存平面图 JSON 并同步更新房间与家具坐标。"""

    @abstractmethod
    def list_rooms(self) -> list[dict[str, Any]]:
        """获取全部房间列表。"""

    @abstractmethod
    def create_room(self, room_data: dict[str, Any]) -> dict[str, Any]:
        """新建房间记录。"""
