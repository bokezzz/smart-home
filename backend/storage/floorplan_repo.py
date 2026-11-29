"""M4.2 房间与平面图仓储（归属：组长，与前端 3D 平面图 JSON 及米制坐标垂直打通）。"""

from abc import ABC, abstractmethod
from typing import Any


class FloorplanRepository(ABC):
    @abstractmethod
    def get_floorplan(self) -> dict[str, Any]:
        """读取建筑结构 JSON 并拼接 rooms / furniture 关系表最新数据返回（统一米制坐标）。"""

    @abstractmethod
    def save_floorplan(self, payload: dict[str, Any]) -> dict[str, Any]:
        """在同一事务中保存建筑结构 JSON（墙体/门窗），并对房间与家具按 ID 增量更新（禁止清空重建以保留设备绑定）。"""

    @abstractmethod
    def list_rooms(self) -> list[dict[str, Any]]:
        """获取全部房间列表。"""

    @abstractmethod
    def create_room(self, room_data: dict[str, Any]) -> dict[str, Any]:
        """新建房间记录。"""
