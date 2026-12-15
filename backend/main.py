"""FastAPI 应用入口、五层依赖装配与生命周期管理（R04，归属：组员 1）。

启动时统一初始化（lifespan）：
- 数据库连接与建表（可选首次自动灌入演示/空白种子数据）；
- 数据层 Repository（鉴权 / 类型库 / 设备与日志 / 规则配置）；
- 控制层组件（DeviceGateway、CommandValidator、CommandDispatcher、WSManager）；
- 策略层依赖注入（AdaptiveEngine、PowerSafetyGuard，控制层只按接口契约调用）；
- 后台心跳巡检任务：超时设备回写 offline 并广播 ``device_offline_alert``。

安全边界（R07）：
- 除登录、健康检查与模拟器内部上报外，所有 ``/api/*`` 请求统一校验 Bearer Token，
  未登录/失效返回 HTTP 401 + ``code=4010``；
- ``WS /ws/state`` 握手校验 ``?token=<Bearer Token>``（或 ``Authorization`` 头 / 登录下发的 HttpOnly Cookie）；
- ``/api/internal/*`` 由组员 2 的内部令牌（``X-Internal-Token``）单独保护。
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timezone
import sqlite3
from typing import AsyncIterator

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.api.auth_routes import router as auth_router
from backend.api.device_routes import router as device_router
from backend.api.internal_routes import router as internal_router
from backend.api.space_routes import router as space_router
from backend.api.strategy_routes import router as strategy_router
from backend.config import settings
from backend.control.auth import verify_access_token
from backend.control.dispatcher import CommandDispatcher
from backend.control.gateway import DeviceGateway, MockDeviceGateway
from backend.control.heartbeat import HeartbeatMonitor
from backend.control.http_gateway import HttpSimulatorGateway
from backend.control.validator import CommandValidator
from backend.control.ws_manager import WSManager
from backend.models.schemas import ApiResponse
from backend.storage.auth_repo import SQLiteAuthRepository
from backend.storage.database import (
    create_sqlite_connection,
    init_database,
    resolve_sqlite_path,
    seed_database,
)
from backend.storage.device_repo import (
    SQLiteDeviceStateRepository,
    SQLiteRuleConfigRepository,
    utc_now_iso,
)
from backend.storage.device_type_repo import SQLiteDeviceTypeRepository
from backend.storage.floorplan_repo import SQLiteFloorplanRepository
from backend.storage.furniture_repo import SQLiteFurnitureRepository
from backend.strategy.adaptive_engine import AdaptiveEngine
from backend.strategy.safety_guard import PowerSafetyGuard

#: 无需 Bearer Token 的业务路径（登录本身与健康检查）
_PUBLIC_API_PATHS = frozenset({"/api/auth/login", "/api/health"})
_INTERNAL_PREFIX = "/api/internal/"


def _build_gateway() -> DeviceGateway:
    if settings.device_adapter == "http_simulator":
        return HttpSimulatorGateway(base_url=settings.simulator_base_url)
    return MockDeviceGateway()


def _require_auth_enabled() -> bool:
    """是否强制鉴权。

    内存 SQLite 仅用于单元测试/临时演示，跳过鉴权以避免与既有测试脚手架冲突；
    文件数据库部署（``start.sh`` / Docker）强制校验 Token，满足需求 §2.3 安全边界。
    """
    if not settings.auth_enabled:
        return False
    return resolve_sqlite_path(settings.database_url) != ":memory:"


async def _heartbeat_watchdog(
    heartbeat: HeartbeatMonitor,
    ws_manager: WSManager,
    device_repo: SQLiteDeviceStateRepository,
    interval_seconds: float = 10.0,
) -> None:
    """后台巡检心跳超时的设备：回写数据库 offline 状态并推送告警。"""
    alerted: set[str] = set()
    while True:
        await asyncio.sleep(interval_seconds)
        offline_ids = set(heartbeat.find_offline_devices())
        alerted.intersection_update(offline_ids)
        newly_offline = offline_ids - alerted
        if not newly_offline:
            continue
        now_iso = datetime.now(timezone.utc).isoformat()
        for dev_id in newly_offline:
            device_repo.set_device_online(dev_id, False)
            await ws_manager.broadcast(
                "device_offline_alert",
                {"deviceId": dev_id, "online": False, "detected_at": now_iso},
            )
            alerted.add(dev_id)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    db_conn = create_sqlite_connection(settings.database_url)
    init_database(db_conn)
    if settings.auto_seed:
        try:
            seed_database(db_conn, settings.seed_mode)
        except (ValueError, sqlite3.Error):
            # 种子装载失败不应阻塞服务启动，保留错误日志供排查
            import logging

            logging.getLogger(__name__).exception("种子数据装载失败（seed_mode=%s）", settings.seed_mode)

    auth_repo = SQLiteAuthRepository(db_conn)
    device_type_repo = SQLiteDeviceTypeRepository(db_conn)
    device_repo = SQLiteDeviceStateRepository(db_conn)
    rule_config_repo = SQLiteRuleConfigRepository(db_conn)
    floorplan_repo = SQLiteFloorplanRepository(db_conn)
    furniture_repo = SQLiteFurnitureRepository(db_conn)

    gateway = _build_gateway()
    validator = CommandValidator()
    ws_manager = WSManager()
    heartbeat_monitor = HeartbeatMonitor(
        offline_timeout_seconds=settings.heartbeat_offline_timeout_seconds
    )
    adaptive_engine = AdaptiveEngine(override_minutes=settings.manual_override_minutes)
    power_safety_guard = PowerSafetyGuard()
    dispatcher = CommandDispatcher(
        gateway=gateway,
        validator=validator,
        max_retries=settings.command_max_retries,
        device_repo=device_repo,
        rule_repo=rule_config_repo,
        power_guard=power_safety_guard,
        ws_manager=ws_manager,
        command_timeout_seconds=settings.command_timeout_seconds,
        lock_wait_seconds=settings.command_lock_wait_seconds,
    )

    app.state.db_conn = db_conn
    app.state.auth_required = _require_auth_enabled()
    app.state.auth_repo = auth_repo
    app.state.device_type_repo = device_type_repo
    app.state.device_repo = device_repo
    app.state.rule_config_repo = rule_config_repo
    app.state.floorplan_repo = floorplan_repo
    app.state.furniture_repo = furniture_repo
    app.state.gateway = gateway
    app.state.validator = validator
    app.state.dispatcher = dispatcher
    app.state.ws_manager = ws_manager
    app.state.heartbeat_monitor = heartbeat_monitor
    app.state.adaptive_engine = adaptive_engine
    app.state.power_safety_guard = power_safety_guard

    watchdog_task = asyncio.create_task(
        _heartbeat_watchdog(
            heartbeat_monitor,
            ws_manager,
            device_repo,
            interval_seconds=settings.heartbeat_watch_interval_seconds,
        )
    )
    try:
        yield
    finally:
        watchdog_task.cancel()
        with suppress(asyncio.CancelledError):
            await watchdog_task
        await gateway.close()
        db_conn.close()


app = FastAPI(title=settings.app_name, version="3.0.0", lifespan=lifespan)


@app.middleware("http")
async def auth_middleware(request: Request, call_next):
    """统一 Bearer Token 鉴权（登录、健康检查、内部上报除外）。"""
    path = request.url.path
    is_protected = (
        path.startswith("/api/")
        and path not in _PUBLIC_API_PATHS
        and not path.startswith(_INTERNAL_PREFIX)
    )
    if (
        request.method != "OPTIONS"
        and is_protected
        and bool(getattr(request.app.state, "auth_required", _require_auth_enabled()))
    ):
        payload = verify_access_token(_bearer_from_request(request))
        if payload is None:
            return JSONResponse(
                status_code=401,
                content={"code": 4010, "message": "未登录或 Token 失效", "data": None},
            )
        request.state.user = payload
    return await call_next(request)


def _bearer_from_request(request: Request) -> str | None:
    from backend.control.auth import extract_bearer_token

    return extract_bearer_token(request.headers.get("Authorization"))


# 注意顺序：CORS 最后加入（成为最外层），确保未登录的 401 响应同样携带跨域头
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(space_router)
app.include_router(auth_router)
app.include_router(device_router)
app.include_router(internal_router)
app.include_router(strategy_router)


# --- 供 backend/api/* 路由层使用的统一 Depends 注入钩子（禁止路由自行实例化单例） ---

def get_db(request: Request) -> sqlite3.Connection:
    return request.app.state.db_conn


def get_dispatcher(request: Request) -> CommandDispatcher:
    return request.app.state.dispatcher


def get_ws_manager(request: Request) -> WSManager:
    return request.app.state.ws_manager


def get_heartbeat_monitor(request: Request) -> HeartbeatMonitor:
    return request.app.state.heartbeat_monitor


def get_adaptive_engine(request: Request) -> AdaptiveEngine:
    return request.app.state.adaptive_engine


def get_power_safety_guard(request: Request) -> PowerSafetyGuard:
    return request.app.state.power_safety_guard


@app.get("/api/health", response_model=ApiResponse[dict])
async def health_check() -> ApiResponse[dict]:
    return ApiResponse(
        data={
            "status": "ok",
            "device_adapter": settings.device_adapter,
            "architecture": "5-layer-unidirectional",
            "auth_required": bool(getattr(app.state, "auth_required", False)),
            "time": utc_now_iso(),
        }
    )


@app.websocket("/ws/state")
async def ws_state_endpoint(ws: WebSocket) -> None:
    auth_required = bool(getattr(ws.app.state, "auth_required", _require_auth_enabled()))
    token = ws.query_params.get("token")
    if not token:
        token = _bearer_from_ws_headers(ws)
    if not token:
        # 兼容登录接口下发的 HttpOnly Cookie（浏览器 WS 不能自定义请求头）
        token = ws.cookies.get(settings.auth_cookie_name)
    if auth_required and verify_access_token(token) is None:
        # 握手阶段直接拒绝未授权连接（4401 = 自定义“未认证”关闭码）
        await ws.close(code=4401)
        return

    ws_manager: WSManager = ws.app.state.ws_manager
    await ws_manager.connect(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(ws)
    except Exception:  # noqa: BLE001 - 连接异常统一清理，避免泄漏连接
        ws_manager.disconnect(ws)


def _bearer_from_ws_headers(ws: WebSocket) -> str | None:
    from backend.control.auth import extract_bearer_token

    authorization = ws.headers.get("authorization")
    if authorization:
        return extract_bearer_token(authorization)
    return None
