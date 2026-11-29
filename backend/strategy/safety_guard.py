"""M9.2 E3 白名单校验与高危操作二次确认守卫（归属：组员 2）。"""

from __future__ import annotations

import secrets
from typing import Any

DANGEROUS_KEYWORDS = ("关闭全屋", "全屋关闭", "全部关闭", "总断电", "解除安防")


class SafetyGuard:
    def __init__(self) -> None:
        self._pending_tokens: dict[str, dict[str, Any]] = {}

    def is_dangerous(self, text: str, parsed_quad: dict[str, Any] | None) -> bool:
        return any(kw in text for kw in DANGEROUS_KEYWORDS)

    def create_confirm_token(self, payload: dict[str, Any]) -> str:
        token = f"cfm-{secrets.token_hex(6)}"
        self._pending_tokens[token] = payload
        return token

    def consume_confirm_token(self, token: str | None) -> dict[str, Any] | None:
        if not token:
            return None
        return self._pending_tokens.pop(token, None)
