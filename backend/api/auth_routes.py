"""M4.1 单家庭口令登录与 Bearer Token 鉴权路由。"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field

from backend.config import settings
from backend.models.schemas import ApiResponse
from backend.storage.auth_repo import AuthRepository, SQLiteAuthRepository, issue_token, verify_token

router = APIRouter(prefix="/api/auth", tags=["auth"])


def get_auth_repo(request: Request) -> AuthRepository:
    repo = getattr(request.app.state, "auth_repo", None)
    if repo is not None:
        return repo
    conn = getattr(request.app.state, "db_conn", None)
    if conn is None:
        raise HTTPException(status_code=500, detail="服务未初始化数据库连接")
    repo = SQLiteAuthRepository(
        conn,
        default_username=settings.default_home_username,
        default_password=settings.default_home_password,
    )
    request.app.state.auth_repo = repo
    return repo


def _extract_bearer(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return None


def verify_request_token(
    authorization: str | None = Header(default=None),
) -> dict[str, Any] | None:
    """校验 Bearer Token：
    - 若携带了 Authorization 头，无论是否开启强制鉴权均严格校验其合法性；
    - 若开启 settings.require_auth=True 且未携带有效 Token，返回 401。
    """
    token = _extract_bearer(authorization)
    if token:
        payload = verify_token(token, settings.auth_secret)
        if payload is None:
            raise HTTPException(status_code=401, detail="登录状态已失效，请重新登录")
        return payload
    if settings.require_auth:
        raise HTTPException(status_code=401, detail="请先登录后再执行操作")
    return None


class LoginPayload(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


@router.post("/login", response_model=ApiResponse[dict[str, Any]], summary="单家庭口令登录")
async def login(
    payload: LoginPayload,
    auth_repo: AuthRepository = Depends(get_auth_repo),
) -> ApiResponse[dict[str, Any]]:
    user = auth_repo.verify_user(payload.username.strip(), payload.password)
    if user is None:
        return ApiResponse(code=4010, message="账号或口令错误", data=None)
    token = issue_token(
        user["user_id"],
        user["username"],
        settings.auth_secret,
        ttl_seconds=settings.auth_token_ttl_minutes * 60,
    )
    return ApiResponse(data={"token": token, "user": user})


@router.get("/me", response_model=ApiResponse[dict[str, Any]], summary="获取当前登录账户")
async def get_me(
    authorization: str | None = Header(default=None),
    auth_repo: AuthRepository = Depends(get_auth_repo),
) -> ApiResponse[dict[str, Any]]:
    token = _extract_bearer(authorization)
    payload = verify_token(token or "", settings.auth_secret)
    if payload is None:
        return ApiResponse(code=4010, message="未登录或登录已过期", data=None)
    user = auth_repo.get_user_by_id(str(payload.get("sub", "")))
    if user is None:
        return ApiResponse(code=4010, message="账户不存在或已失效", data=None)
    return ApiResponse(data=user)
