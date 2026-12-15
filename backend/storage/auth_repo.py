"""M4.1 单家庭口令鉴权仓储（v3.0 精简版，归属：组员 1）。

数据层只负责「用户读取 + 口令哈希比对」：

- 新口令统一使用标准库 :func:`hashlib.scrypt` 加盐哈希，存储格式
  ``scrypt$<salt_hex>$<hash_hex>``；
- 兼容早期演示种子中的 SHA-256 十六进制哈希（64 位 hex），保证旧数据库可直接登录；
- 访问令牌的签发与校验属于控制层安全能力，见 ``backend/control/auth.py``。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
import hashlib
import hmac
import secrets
import sqlite3
from typing import Any

#: scrypt 参数：n=2^14, r=8, p=1（约 16 MB 内存），单机单家庭登录足够安全且延迟 <50 ms
_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 32
_SCRYPT_MAXMEM = 64 * 1024 * 1024


def hash_password(password: str, *, salt: bytes | None = None) -> str:
    """生成 ``scrypt$salt$hash`` 口令哈希（盐缺省时随机生成）。"""
    salt_bytes = salt if salt is not None else secrets.token_bytes(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt_bytes,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_SCRYPT_DKLEN,
        maxmem=_SCRYPT_MAXMEM,
    )
    return f"scrypt${salt_bytes.hex()}${derived.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """校验明文口令与存储哈希是否匹配（支持 scrypt 与旧版 SHA-256 种子）。"""
    if not stored_hash:
        return False
    stored = str(stored_hash)
    if stored.startswith("scrypt$"):
        parts = stored.split("$")
        if len(parts) != 3:
            return False
        _, salt_hex, digest_hex = parts
        try:
            salt = bytes.fromhex(salt_hex)
            expected = bytes.fromhex(digest_hex)
        except ValueError:
            return False
        try:
            derived = hashlib.scrypt(
                password.encode("utf-8"),
                salt=salt,
                n=_SCRYPT_N,
                r=_SCRYPT_R,
                p=_SCRYPT_P,
                dklen=len(expected),
                maxmem=_SCRYPT_MAXMEM,
            )
        except ValueError:
            return False
        return hmac.compare_digest(derived, expected)

    # 兼容旧版演示种子：SHA-256 十六进制摘要（不区分大小写）
    legacy = hashlib.sha256(password.encode("utf-8")).hexdigest()
    return hmac.compare_digest(legacy, stored.lower())


class AuthRepository(ABC):
    @abstractmethod
    def verify_user(self, username: str, password: str) -> dict[str, Any] | None:
        """校验家庭账号密码，通过返回用户信息，失败返回 None。"""

    @abstractmethod
    def get_user_by_id(self, user_id: str) -> dict[str, Any] | None:
        """按 user_id 获取当前登录用户信息。"""


class SQLiteAuthRepository(AuthRepository):
    """``AuthRepository`` 的 SQLite 实现（数据层不含令牌签发等业务判断）。"""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    @staticmethod
    def _to_public_user(row: sqlite3.Row) -> dict[str, Any]:
        # 绝不向前端返回 password_hash
        return {
            "user_id": row["user_id"],
            "username": row["username"],
            "display_name": row["display_name"],
            "created_at": row["created_at"],
        }

    def verify_user(self, username: str, password: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            """
            SELECT user_id, username, password_hash, display_name, created_at
              FROM users
             WHERE username = ?
            """,
            (str(username),),
        ).fetchone()
        if row is None:
            return None
        if not verify_password(str(password), str(row["password_hash"])):
            return None
        return self._to_public_user(row)

    def get_user_by_id(self, user_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            """
            SELECT user_id, username, password_hash, display_name, created_at
              FROM users
             WHERE user_id = ?
            """,
            (str(user_id),),
        ).fetchone()
        return None if row is None else self._to_public_user(row)
