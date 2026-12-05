"""M4.1 单家庭口令鉴权仓储（v3.0 精简版，归属：组员 1）。"""

from abc import ABC, abstractmethod
from typing import Any


class AuthRepository(ABC):
    @abstractmethod
    def verify_user(self, username: str, password: str) -> dict[str, Any] | None:
        """校验家庭账号密码，通过返回用户信息，失败返回 None。"""

    @abstractmethod
    def get_user_by_id(self, user_id: str) -> dict[str, Any] | None:
        """按 user_id 获取当前登录用户信息。"""
