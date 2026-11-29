"""M4.1 用户与鉴权仓储（归属：组员 1）。"""

from abc import ABC, abstractmethod
from typing import Any


class AuthRepository(ABC):
    @abstractmethod
    def verify_credentials(self, username: str, password: str) -> dict[str, Any] | None:
        """校验账号密码并返回用户信息（含 role）。"""

    @abstractmethod
    def get_user_by_token(self, token: str) -> dict[str, Any] | None:
        """解析 Token 返回当前登录用户信息。"""
