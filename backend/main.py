"""FastAPI 应用入口、五层依赖装配与生命周期管理（R04，归属：组员 1）。"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timezone
import sqlite3
from typing import AsyncIterator

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from backend.api.space_routes import router as space_router
from backend.config import settings
from backend.control.dispatcher import CommandDispatcher
from backend.control.gateway import DeviceGateway, MockDeviceGateway
from backend.control.heartbeat import HeartbeatMonitor
from backend.control.http_gateway import HttpSimulatorGateway
from backend.control.validator import CommandValidator
from backend.control.ws_manager import WSManager
from backend.models.schemas import ApiResponse
from backend.storage.database import create_sqlite_connection, init_database
from backend.storage.floorplan_repo import SQLiteFloorplanRepository
from backend.storage.furniture_repo import SQLiteFurnitureRepository
from backend.strategy.adaptive_engine import AdaptiveEngine
from backend.strategy.safety_guard import PowerSafetyGuard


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


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    db_conn = create_sqlite_connection(settings.database_url)
    init_database(db_conn)

    gateway = _build_gateway()
    validator = CommandValidator()
    dispatcher = CommandDispatcher(gateway=gateway, validator=validator)
    ws_manager = WSManager()
    heartbeat_monitor = HeartbeatMonitor()
    adaptive_engine = AdaptiveEngine(override_minutes=settings.manual_override_minutes)
    power_safety_guard = PowerSafetyGuard()

    app.state.db_conn = db_conn
    app.state.floorplan_repo = SQLiteFloorplanRepository(db_conn)
    app.state.furniture_repo = SQLiteFurnitureRepository(db_conn)
    app.state.gateway = gateway
    app.state.validator = validator
    app.state.dispatcher = dispatcher
    app.state.ws_manager = ws_manager
    app.state.heartbeat_monitor = heartbeat_monitor
    app.state.adaptive_engine = adaptive_engine
    app.state.power_safety_guard = power_safety_guard

    watchdog_task = asyncio.create_task(_heartbeat_watchdog(heartbeat_monitor, ws_manager, db_conn))
    try:
        yield
    finally:
        watchdog_task.cancel()
        with suppress(asyncio.CancelledError):
            await watchdog_task
        await gateway.close()
        db_conn.close()


app = FastAPI(title=settings.app_name, version="3.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(space_router)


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
        }
    )


@app.websocket("/ws/state")
async def ws_state_endpoint(ws: WebSocket) -> None:
    ws_manager: WSManager = ws.app.state.ws_manager
    await ws_manager.connect(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(ws)
