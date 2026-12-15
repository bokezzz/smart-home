"""M4.1 单家庭访问令牌签发与校验（归属：组员 1）。

本模块只负责**无状态访问令牌**的签发、解析与签名校验：

- 采用标准库 ``hmac`` + ``hashlib`` 实现 HMAC-SHA256 签名，不引入第三方 JWT 依赖；
- 令牌格式为 ``base64url(payload).base64url(signature)``，payload 含 ``sub`` /
  ``username`` / ``iat`` / ``exp``，密钥统一来自 ``settings.auth_secret``（.env）；
- 密码哈希与用户仓储位于 ``backend/storage/auth_repo.py``（数据层），本模块不访问数据库。

对应 ``docs/api-contract.md`` 第 2 节与 ``docs/02-需求规格说明书.md`` 第 1.3 节。
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from typing import Any

from backend.config import settings


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode((text + padding).encode("ascii"))


def _sign(body: str) -> str:
    secret = str(settings.auth_secret or "").encode("utf-8")
    digest = hmac.new(secret, body.encode("ascii"), hashlib.sha256).digest()
    return _b64encode(digest)


def issue_access_token(user: dict[str, Any], *, ttl_minutes: int | None = None) -> tuple[str, int]:
    """为已通过口令校验的用户签发访问令牌，返回 ``(token, expires_in_seconds)``。"""
    ttl = int(ttl_minutes if ttl_minutes is not None else settings.auth_token_ttl_minutes)
    if ttl <= 0:
        raise ValueError("auth_token_ttl_minutes 必须为正数")
    now = int(time.time())
    exp = now + ttl * 60
    payload = {
        "sub": str(user.get("user_id") or ""),
        "username": str(user.get("username") or ""),
        "iat": now,
        "exp": exp,
    }
    body = _b64encode(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    )
    return f"{body}.{_sign(body)}", ttl * 60


def verify_access_token(token: str | None) -> dict[str, Any] | None:
    """校验令牌签名与有效期；合法返回 payload，非法/过期返回 ``None``。"""
    if not token:
        return None
    try:
        body, signature = token.split(".", 1)
    except ValueError:
        return None
    if not body or not signature:
        return None
    if not hmac.compare_digest(_sign(body), signature):
        return None
    try:
        payload = json.loads(_b64decode(body).decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    exp = payload.get("exp")
    if not isinstance(exp, (int, float)) or int(exp) <= int(time.time()):
        return None
    if not payload.get("sub"):
        return None
    return payload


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
