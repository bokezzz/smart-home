"""FastAPI 应用入口、五层依赖装配与生命周期管理（R04，归属：组员 1）。"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timezone
from pathlib import Path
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
from backend.control.auth import extract_bearer_token, verify_access_token
from backend.control.dispatcher import CommandDispatcher
from backend.control.execution_service import DeviceExecutionService
from backend.control.gateway import DeviceGateway, MockDeviceGateway
from backend.control.heartbeat import HeartbeatMonitor
from backend.control.http_gateway import HttpSimulatorGateway
from backend.control.validator import CommandValidator
from backend.control.ws_manager import WSManager
from backend.models.schemas import ApiResponse
from backend.storage.auth_repo import SQLiteAuthRepository
from backend.storage.database import create_sqlite_connection, init_database
from backend.storage.device_repo_sqlite import SQLiteDeviceStateRepository, SQLiteRuleConfigRepository
from backend.storage.device_type_repo import SQLiteDeviceTypeRepository
from backend.storage.floorplan_repo import SQLiteFloorplanRepository
from backend.storage.furniture_repo import SQLiteFurnitureRepository
from backend.strategy.adaptive_engine import AdaptiveEngine
from backend.strategy.safety_guard import PowerSafetyGuard

#: 无需 Bearer Token 的业务路径（登录本身与健康检查）；内部上报由 X-Internal-Token 单独保护
_PUBLIC_API_PATHS = frozenset({"/api/auth/login", "/api/health"})
_INTERNAL_PREFIX = "/api/internal/"


def _build_gateway() -> DeviceGateway:
    if settings.device_adapter == "http_simulator":
        return HttpSimulatorGateway(base_url=settings.simulator_base_url)
    return MockDeviceGateway()


async def _heartbeat_watchdog(
    heartbeat: HeartbeatMonitor,
    ws_manager: WSManager,
    db_conn: sqlite3.Connection,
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
            db_conn.execute(
                "UPDATE devices SET online = 0, updated_at = ? WHERE device_id = ?",
                (now_iso, dev_id),
            )
            await ws_manager.broadcast(
                "device_offline_alert",
                {"deviceId": dev_id, "online": False, "detected_at": now_iso},
            )
            alerted.add(dev_id)
        db_conn.commit()


def _maybe_seed_database(db_conn: sqlite3.Connection) -> str:
    mode = (settings.seed_mode or "none").strip().lower()
    if mode not in {"demo", "empty"}:
        room_count = db_conn.execute("SELECT COUNT(*) FROM rooms").fetchone()[0]
        return "existing_demo" if room_count > 0 else "existing_empty"
    type_count = db_conn.execute("SELECT COUNT(*) FROM furniture_types").fetchone()[0]
    room_count = db_conn.execute("SELECT COUNT(*) FROM rooms").fetchone()[0]
    sql_dir = Path(__file__).resolve().parents[1] / "sql"
    # 仅在目标数据为空时按 SEED_MODE 无损初始化（INSERT OR IGNORE），绝不覆盖已有数据
    if mode == "empty":
        if type_count == 0:
            sql_path = sql_dir / "seed_empty.sql"
            if sql_path.exists():
                db_conn.executescript(sql_path.read_text(encoding="utf-8"))
                db_conn.commit()
        return "empty" if room_count == 0 else "existing_data_preserved"
    if type_count == 0 or room_count == 0:
        sql_path = sql_dir / "seed_demo.sql"
        if sql_path.exists():
            db_conn.executescript(sql_path.read_text(encoding="utf-8"))
            db_conn.commit()
        return "demo"
    return "existing_demo"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    db_conn = create_sqlite_connection(settings.database_url)
    init_database(db_conn)
    actual_seed_mode = _maybe_seed_database(db_conn)

    gateway = _build_gateway()
    validator = CommandValidator()
    dispatcher = CommandDispatcher(gateway=gateway, validator=validator)
    ws_manager = WSManager()
    heartbeat_monitor = HeartbeatMonitor(
        offline_timeout_seconds=settings.heartbeat_offline_timeout_seconds
    )
    adaptive_engine = AdaptiveEngine(override_minutes=settings.manual_override_minutes)
    power_safety_guard = PowerSafetyGuard()
    execution_service = DeviceExecutionService(
        dispatcher=dispatcher,
        power_guard=power_safety_guard,
        adaptive_engine=adaptive_engine,
        ws_manager=ws_manager,
    )

    device_repo = SQLiteDeviceStateRepository(db_conn)
    app.state.db_conn = db_conn
    app.state.actual_seed_mode = actual_seed_mode
    app.state.auth_repo = SQLiteAuthRepository(
        db_conn,
        default_username=settings.default_home_username,
        default_password=settings.default_home_password,
    )
    app.state.device_type_repo = SQLiteDeviceTypeRepository(db_conn)
    app.state.device_repo = device_repo
    app.state.rule_config_repo = SQLiteRuleConfigRepository(db_conn)
    app.state.floorplan_repo = SQLiteFloorplanRepository(db_conn)
    app.state.furniture_repo = SQLiteFurnitureRepository(db_conn)
    app.state.gateway = gateway
    app.state.validator = validator
    app.state.dispatcher = dispatcher
    app.state.execution_service = execution_service
    app.state.ws_manager = ws_manager
    app.state.heartbeat_monitor = heartbeat_monitor
    app.state.adaptive_engine = adaptive_engine
    app.state.power_safety_guard = power_safety_guard

    if settings.device_adapter == "http_simulator":
        with suppress(Exception):
            await gateway.sync_all_devices(device_repo.list_devices(), replace=True)
            room_ids = [str(r["room_id"]) for r in app.state.floorplan_repo.list_rooms() if r.get("room_id")]
            await gateway.sync_rooms(room_ids)

    watchdog_task = asyncio.create_task(
        _heartbeat_watchdog(
            heartbeat_monitor,
            ws_manager,
            db_conn,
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
    """统一 Bearer Token 鉴权（登录、健康检查、内部上报除外），失败返回 4010 信封。"""
    path = request.url.path
    is_protected = (
        path.startswith("/api/")
        and path not in _PUBLIC_API_PATHS
        and not path.startswith(_INTERNAL_PREFIX)
    )
    if request.method != "OPTIONS" and is_protected and settings.require_auth:
        payload = verify_access_token(extract_bearer_token(request.headers.get("Authorization")))
        if payload is None:
            return JSONResponse(
                status_code=401,
                content={"code": 4010, "message": "未登录或 Token 失效", "data": None},
            )
        request.state.user = payload
    return await call_next(request)


# 注意顺序：CORS 最后加入（成为最外层），确保未登录的 401 响应同样携带跨域头
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(auth_router)
app.include_router(space_router)
app.include_router(device_router)
app.include_router(strategy_router)
app.include_router(internal_router)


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
async def health_check(request: Request) -> ApiResponse[dict]:
    return ApiResponse(
        data={
            "status": "ok",
            "device_adapter": settings.device_adapter,
            "seed_mode": settings.seed_mode,
            "actual_seed_mode": getattr(request.app.state, "actual_seed_mode", "unknown"),
            "require_auth": settings.require_auth,
            "architecture": "5-layer-unidirectional",
        }
    )


@app.websocket("/ws/state")
async def ws_state_endpoint(ws: WebSocket) -> None:
    token = ws.query_params.get("token")
    if token:
        if verify_access_token(token) is None:
            await ws.close(code=4401)
            return
    elif settings.require_auth:
        await ws.close(code=4401)
        return

    ws_manager: WSManager = ws.app.state.ws_manager
    await ws_manager.connect(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(ws)
