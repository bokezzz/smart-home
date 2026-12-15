"""M4.1 单家庭访问令牌适配（归属：组员 1）。

令牌的签发/校验实现统一收敛在 ``backend/storage/auth_repo.py``（与登录路由、单元测试共用
同一格式）；本模块仅提供控制层/WebSocket 侧使用的便捷适配，避免出现两套互不兼容的 Token
格式。

令牌为无状态 ``base64url(payload).hex(HMAC-SHA256)``，payload 含 ``sub``/``username``/``exp``，
密钥统一来自 ``settings.auth_secret``（.env）。
"""

from __future__ import annotations

from typing import Any

from backend.config import settings
from backend.storage.auth_repo import issue_token, verify_token


def issue_access_token(user: dict[str, Any], *, ttl_minutes: int | None = None) -> tuple[str, int]:
    """为已通过口令校验的用户签发访问令牌，返回 ``(token, expires_in_seconds)``。"""
    ttl = int(ttl_minutes if ttl_minutes is not None else settings.auth_token_ttl_minutes)
    if ttl <= 0:
        raise ValueError("auth_token_ttl_minutes 必须为正数")
    token = issue_token(
        str(user.get("user_id") or ""),
        str(user.get("username") or ""),
        settings.auth_secret,
        ttl_seconds=ttl * 60,
    )
    return token, ttl * 60


def verify_access_token(token: str | None) -> dict[str, Any] | None:
    """校验令牌签名与有效期；合法返回 payload，非法/过期返回 ``None``。"""
    return verify_token(token or "", settings.auth_secret)


def extract_bearer_token(authorization: str | None) -> str | None:
    """从 ``Authorization: Bearer <token>`` 请求头中提取令牌。"""
    if not authorization:
        return None
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


def authenticate(authorization: str | None) -> dict[str, Any] | None:
    """请求头 → 已校验的令牌 payload（未携带或非法时返回 ``None``）。"""
    return verify_access_token(extract_bearer_token(authorization))
