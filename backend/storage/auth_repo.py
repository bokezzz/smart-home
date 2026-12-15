"""M4.1 单家庭口令鉴权仓储与 Token 签发/校验（v3.0 精简版）。"""

from __future__ import annotations

import base64
from abc import ABC, abstractmethod
from datetime import datetime, timezone
import hashlib
import hmac
import json
import secrets
import sqlite3
import time
from typing import Any


class AuthRepository(ABC):
    @abstractmethod
    def verify_user(self, username: str, password: str) -> dict[str, Any] | None:
        """校验家庭账号密码，通过返回用户信息，失败返回 None。"""

    @abstractmethod
    def get_user_by_id(self, user_id: str) -> dict[str, Any] | None:
        """按 user_id 获取当前登录用户信息。"""


_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 32
_SCRYPT_MAXMEM = 64 * 1024 * 1024


def hash_password(password: str, *, salt: str | None = None) -> str:
    """使用标准库 ``hashlib.scrypt`` 生成加盐口令哈希（``scrypt$salt$hash``）。"""
    salt_bytes = bytes.fromhex(salt) if salt else secrets.token_bytes(16)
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
    if not stored_hash:
        return False
    stored = str(stored_hash)
    parts = stored.split("$")
    if len(parts) == 3 and parts[0] == "scrypt":
        try:
            salt = bytes.fromhex(parts[1])
            expected = bytes.fromhex(parts[2])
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
    if len(parts) == 3 and parts[0] == "pbkdf2_sha256":
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), parts[1].encode("utf-8"), 100_000
        )
        expected = f"pbkdf2_sha256${parts[1]}${digest.hex()}"
        return hmac.compare_digest(expected, stored)
    if len(stored) == 64 and all(c in "0123456789abcdefABCDEF" for c in stored):
        sha256_hex = hashlib.sha256(password.encode("utf-8")).hexdigest()
        return hmac.compare_digest(sha256_hex, stored.lower())
    return False


def issue_token(user_id: str, username: str, secret: str, *, ttl_seconds: int = 86_400 * 7) -> str:
    """签发无状态 HMAC-SHA256 Bearer Token。"""
    payload = {
        "sub": user_id,
        "username": username,
        "exp": int(time.time()) + ttl_seconds,
    }
    raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    body = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(secret.encode("utf-8"), body.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{body}.{sig}"


def verify_token(token: str, secret: str) -> dict[str, Any] | None:
    """校验签名与有效期，合法返回 payload，否则返回 None。"""
    if not token or "." not in token:
        return None
    body, provided_sig = token.rsplit(".", 1)
    expected_sig = hmac.new(secret.encode("utf-8"), body.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(provided_sig, expected_sig):
        return None
    padding = "=" * (-len(body) % 4)
    try:
        payload = json.loads(base64.urlsafe_b64decode(body + padding).decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    exp = payload.get("exp")
    if not isinstance(exp, int) or exp < int(time.time()):
        return None
    return payload


class SQLiteAuthRepository(AuthRepository):
    """单家庭主控账户 SQLite 仓储实现。"""

    def __init__(
        self,
        conn: sqlite3.Connection,
        *,
        default_username: str = "home",
        default_password: str = "home123",
    ) -> None:
        self._conn = conn
        self._ensure_default_account(default_username, default_password)

    def _ensure_default_account(self, username: str, password: str) -> None:
        row = self._conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone()
        if row is not None:
            return
        now_iso = datetime.now(timezone.utc).isoformat()
        self._conn.execute(
            """
            INSERT OR IGNORE INTO users (user_id, username, password_hash, display_name, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            ("u-home", username, hash_password(password), "家庭主控账户", now_iso),
        )
        self._conn.commit()

    def verify_user(self, username: str, password: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT user_id, username, password_hash, display_name, created_at FROM users WHERE username = ?",
            (username,),
        ).fetchone()
        if row is None or not verify_password(password, str(row["password_hash"])):
            return None
        return {
            "user_id": row["user_id"],
            "username": row["username"],
            "display_name": row["display_name"],
        }

    def get_user_by_id(self, user_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT user_id, username, display_name FROM users WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        if row is None:
            return None
        return {
            "user_id": row["user_id"],
            "username": row["username"],
            "display_name": row["display_name"],
        }
