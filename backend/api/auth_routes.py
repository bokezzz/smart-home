"""M4.1 单家庭口令登录薄路由（归属：组员 1）。

对应 ``docs/api-contract.md`` 第 2 节：

- ``POST /api/auth/login``：校验单家庭账号口令并签发 Bearer Token（唯一公开业务接口）；
- ``GET  /api/auth/me``：返回当前登录用户信息。

本文件只做参数解析、调用鉴权仓储/令牌能力与统一 ``ApiResponse`` 包装。
"""

from __future__ import annotations

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field

from backend.control.auth import (
    extract_bearer_token,
    issue_access_token,
    verify_access_token,
)
from backend.models.schemas import ApiResponse
from backend.storage.auth_repo import AuthRepository, SQLiteAuthRepository

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginPayload(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


def _get_auth_repo(request: Request) -> AuthRepository:
    repo = getattr(request.app.state, "auth_repo", None)
    if repo is not None:
        return repo
    conn = getattr(request.app.state, "db_conn", None)
    if conn is None:
        from fastapi import HTTPException

        raise HTTPException(status_code=500, detail="服务未初始化数据库连接")
    repo = SQLiteAuthRepository(conn)
    request.app.state.auth_repo = repo
    return repo


@router.post("/login", response_model=ApiResponse[dict], summary="单家庭口令登录")
async def login(payload: LoginPayload, request: Request, response: Response) -> ApiResponse[dict]:
    repo = _get_auth_repo(request)
    user = repo.verify_user(payload.username.strip(), payload.password)
    if user is None:
        return ApiResponse(code=4010, message="账号或口令错误", data=None)
    try:
        token, expires_in = issue_access_token(user)
    except ValueError as exc:
        return ApiResponse(code=5003, message=f"令牌签发失败: {exc}", data=None)
    # 兼容现有前端 WebSocket 连接方式：浏览器 WS 无法附加 Authorization 头，
    # 登录时同时写入 HttpOnly + SameSite=Lax Cookie，供 /ws/state 握手兜底校验；
    # REST 接口仍以 Authorization: Bearer 为准。
    from backend.config import settings

    response.set_cookie(
        key=settings.auth_cookie_name,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=expires_in,
        path="/",
    )
    return ApiResponse(
        data={
            "token": token,
            "token_type": "Bearer",
            "expires_in": expires_in,
            "user": user,
        }
    )


@router.get("/me", response_model=ApiResponse[dict], summary="当前登录用户信息")
async def current_user(request: Request) -> ApiResponse[dict]:
    token = extract_bearer_token(request.headers.get("Authorization"))
    payload = verify_access_token(token)
    if payload is None:
        return ApiResponse(code=4010, message="未登录或 Token 失效", data=None)
    user = _get_auth_repo(request).get_user_by_id(str(payload.get("sub") or ""))
    if user is None:
        return ApiResponse(code=4010, message="Token 对应用户不存在", data=None)
    return ApiResponse(data=user)
