"""M7.1 内部上报链路（归属：组员 2）。

模拟器 → 后端的单向内部接口（见 `docs/api-contract.md` §9）：

    POST /api/internal/devices/{device_id}/report   设备状态 / 实时功率 / 在线心跳
    POST /api/internal/env/report                   环境读数（5s 周期上报）

安全与清洗（对应 `docs/02-需求规格说明书.md` §2 安全、§4.1.1 环境数据模拟与上报）：
    1. 每个请求都必须携带 `X-Internal-Token`，缺失或不匹配一律 403，
       防止外部伪造传感器/设备数据污染单一数据源；
    2. 环境读数逐项过 `HeartbeatMonitor.validate_env_reading` 的物理区间校验，
       越界读数**整条丢弃并记 warning**，绝不入库（防止脏数据污染历史曲线与自适应规则）；
       室外温度额外按 −30~45℃ 校验（物理区间表里没有该键）；
    3. 设备上报的 device_id 必须已在 `devices` 表登记，否则返回 code 4040，
       避免模拟器凭空造出前端无法控制的幽灵设备。

本模块只做"校验 → 落库 → 广播"的管道工作，不含任何业务判断（AGENTS.md 第 2 节）。
"""

from __future__ import annotations

import logging
import math
import os
import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field

from backend.config import settings
from backend.control.heartbeat import HeartbeatMonitor
from backend.control.ws_manager import WSManager
from backend.models.schemas import ApiResponse
from backend.storage.device_repo import DeviceStateRepository
from backend.storage.device_repo_sqlite import SQLiteDeviceStateRepository

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/internal", tags=["internal"])

INTERNAL_TOKEN_HEADER = "X-Internal-Token"
#: 允许的开发期默认令牌：`.env` 未配置时可让本地联调直接跑通，
#: 同时保证"不带令牌 → 403"这一验收项始终成立。
DEFAULT_DEV_INTERNAL_TOKEN = "dev-internal-token"
#: 室外温度合理区间（`docs/02-需求规格说明书.md` §4.1.1）
OUTDOOR_TEMP_BOUNDS = (-30.0, 45.0)

#: 仅在 app.state 未装配心跳监视器时兜底使用的纯校验实例（validate_env_reading 不依赖状态）
_DEFAULT_VALIDATOR = HeartbeatMonitor()


# --------------------------------------------------------------------------- 依赖


def _expected_internal_token() -> str:
    """优先取后端 Settings，其次环境变量，最后落到开发期默认令牌。

    注意：`backend/config.py` 由组员 1 维护，当前**尚无** `internal_api_token` 字段，
    这里用 getattr 兼容"组员 1 已补字段"和"尚未补"两种状态，避免阻塞联调。
    """
    configured = getattr(settings, "internal_api_token", "") or os.getenv("INTERNAL_API_TOKEN", "")
    return str(configured) or DEFAULT_DEV_INTERNAL_TOKEN


def verify_internal_token(
    x_internal_token: str | None = Header(default=None, alias=INTERNAL_TOKEN_HEADER),
) -> None:
    """内部接口来源校验：常量时间比较，避免令牌被时序侧信道试探。"""
    expected = _expected_internal_token()
    provided = x_internal_token or ""
    if not provided or not _constant_time_equals(provided, expected):
        raise HTTPException(
            status_code=403,
            detail="内部接口调用来源校验失败：X-Internal-Token 缺失或不匹配",
        )


def get_device_repo(request: Request) -> DeviceStateRepository:
    """取设备状态仓储；app.state 未装配时基于数据库连接懒构造并缓存。

    这样组员 1 只需在 `main.py` 里 `app.include_router(internal_router)` 两行即可启用，
    不必等待 `DeviceStateRepository` 的正式 SQLite 实现就位。
    """
    repo = getattr(request.app.state, "device_repo", None)
    if repo is not None:
        return repo

    cached = getattr(request.app.state, "_fallback_device_repo", None)
    if cached is not None:
        return cached

    conn = getattr(request.app.state, "db_conn", None)
    if conn is None:
        raise HTTPException(status_code=500, detail="服务未初始化数据库连接，无法处理内部上报")
    cached = SQLiteDeviceStateRepository(conn)
    request.app.state._fallback_device_repo = cached
    return cached


def _get_ws_manager(request: Request) -> WSManager | None:
    return getattr(request.app.state, "ws_manager", None)


def _get_heartbeat_monitor(request: Request) -> HeartbeatMonitor:
    return getattr(request.app.state, "heartbeat_monitor", None) or _DEFAULT_VALIDATOR


# --------------------------------------------------------------------------- 请求模型


class DeviceReportPayload(BaseModel):
    """模拟器上报的单台设备快照。"""

    state: dict[str, Any] = Field(default_factory=dict, description="设备状态补丁（power/brightness/...）")
    online: bool = Field(default=True, description="设备是否在线")
    current_power_w: float | None = Field(
        default=None, ge=0.0, allow_inf_nan=False, description="模拟器实测实时功率（W）"
    )
    source: str = Field(default="simulator", description="状态变更来源，写入 device_state_logs.source")
    reported_at: str | None = Field(default=None, description="模拟器侧采集时间（仅记录，不参与判定）")


class RoomEnvReading(BaseModel):
    """单个房间的环境读数。"""

    room_id: str = Field(min_length=1)
    temp: float | None = Field(default=None, allow_inf_nan=False)
    humidity: float | None = Field(default=None, allow_inf_nan=False)
    illuminance: float | None = Field(default=None, allow_inf_nan=False)
    occupancy: bool | None = None
    sensor_online: bool = True


class EnvReportPayload(BaseModel):
    """模拟器一个上报周期的环境快照。"""

    season: str = Field(default="summer", description="summer | winter | spring | autumn")
    outdoor_temp: float | None = Field(default=None, allow_inf_nan=False)
    rooms: list[RoomEnvReading] = Field(default_factory=list, min_length=1)


# --------------------------------------------------------------------------- 路由


@router.post(
    "/devices/{device_id}/report",
    response_model=ApiResponse[dict[str, Any]],
    dependencies=[Depends(verify_internal_token)],
    summary="设备状态与心跳上报",
)
async def report_device_state(
    device_id: str,
    payload: DeviceReportPayload,
    request: Request,
    repo: DeviceStateRepository = Depends(get_device_repo),
) -> ApiResponse[dict[str, Any]]:
    device = repo.get_device(device_id)
    if device is None:
        logger.warning("内部上报被拒绝：设备 %s 未在 devices 表登记", device_id)
        return ApiResponse(code=4040, message=f"未登记的设备: {device_id}", data=None)

    patch, error = _sanitize_state(payload.state)
    if error is not None:
        logger.warning("内部上报被拒绝：设备 %s 状态非法（%s）", device_id, error)
        return ApiResponse(code=4001, message=error, data=None)

    if payload.current_power_w is not None:
        patch["power_w"] = float(payload.current_power_w)

    updated = repo.update_device_state(device_id, patch, online=payload.online, source=payload.source)
    if updated is None:
        return ApiResponse(code=4040, message=f"未登记的设备: {device_id}", data=None)

    _get_heartbeat_monitor(request).mark_heartbeat(device_id)

    ws_manager = _get_ws_manager(request)
    if ws_manager is not None:
        await ws_manager.broadcast(
            "device_state_updated",
            {
                "deviceId": device_id,
                "online": updated["online"],
                "current_power_w": updated["current_power_w"],
                "state": updated["state"],
                "updated_at": updated["updated_at"],
            },
        )

    return ApiResponse(
        data={
            "device_id": device_id,
            "online": updated["online"],
            "current_power_w": updated["current_power_w"],
            "state": updated["state"],
            "updated_at": updated["updated_at"],
        }
    )


@router.post(
    "/env/report",
    response_model=ApiResponse[dict[str, Any]],
    dependencies=[Depends(verify_internal_token)],
    summary="环境读数上报（脏数据在此拦截）",
)
async def report_env(
    payload: EnvReportPayload,
    request: Request,
    repo: DeviceStateRepository = Depends(get_device_repo),
) -> ApiResponse[dict[str, Any]]:
    monitor = _get_heartbeat_monitor(request)

    outdoor_temp = payload.outdoor_temp
    if outdoor_temp is not None and not _in_bounds(outdoor_temp, OUTDOOR_TEMP_BOUNDS):
        logger.warning(
            "传感器读数越界已丢弃: outdoor_temp=%s 不在 [%s, %s] 范围内",
            outdoor_temp,
            OUTDOOR_TEMP_BOUNDS[0],
            OUTDOOR_TEMP_BOUNDS[1],
        )
        outdoor_temp = None

    accepted: list[str] = []
    rejected: list[dict[str, str]] = []

    for reading in payload.rooms:
        candidate = {
            "room_id": reading.room_id,
            "temp": reading.temp,
            "humidity": reading.humidity,
            "illuminance": reading.illuminance,
            "occupancy": reading.occupancy,
            "sensor_online": reading.sensor_online,
        }
        ok, reason = monitor.validate_env_reading(candidate)
        if not ok:
            message = reason or "传感器读数越界"
            logger.warning("传感器读数越界已丢弃: room=%s %s", reading.room_id, message)
            rejected.append({"room_id": reading.room_id, "reason": message})
            continue

        try:
            repo.save_env_snapshot(
                {
                    **candidate,
                    "season": payload.season,
                    "outdoor_temp": outdoor_temp,
                }
            )
        except (sqlite3.IntegrityError, ValueError) as exc:
            logger.warning("环境快照无法落库: room=%s (%s)", reading.room_id, exc)
            rejected.append({"room_id": reading.room_id, "reason": f"房间未登记或数据无效: {exc}"})
            continue
        accepted.append(reading.room_id)

    if not accepted:
        return ApiResponse(
            code=5003,
            message="传感器数据异常：全部读数越界或房间无效，已拦截入库",
            data={"accepted": [], "rejected": rejected},
        )

    latest = repo.get_latest_env()
    ws_manager = _get_ws_manager(request)
    if ws_manager is not None:
        await ws_manager.broadcast(
            "env_updated",
            {
                "season": latest["season"],
                "outdoor_temp": latest["outdoor_temp"],
                "rooms": latest["rooms"],
            },
        )

    # P1-01：有效环境上报后自动评估并执行 E1 自适应规则（复用统一并发准入与执行协调器）
    adaptive_summary: dict[str, Any] | None = None
    try:
        from backend.api.strategy_routes import (
            _get_adaptive_engine,
            get_execution_service,
            get_rule_repo,
            run_adaptive_for_rooms,
        )

        exec_svc = get_execution_service(request)
        if exec_svc is not None:
            adaptive_summary = await run_adaptive_for_rooms(
                engine=_get_adaptive_engine(request),
                exec_svc=exec_svc,
                device_repo=repo,
                rule_repo=get_rule_repo(request),
                room_ids=accepted,
                dry_run=False,
            )
    except Exception as exc:  # noqa: BLE001
        logger.warning("环境上报后自动执行 E1 自适应跳过: %s", exc)

    return ApiResponse(
        data={
            "accepted": accepted,
            "rejected": rejected,
            "season": latest["season"],
            "outdoor_temp": latest["outdoor_temp"],
            "stale": False,
            "adaptive": adaptive_summary,
        }
    )


# --------------------------------------------------------------------------- 内部辅助


def _constant_time_equals(left: str, right: str) -> bool:
    """定长比较；先做 hmac.compare_digest 兼容不同长度字符串。"""
    import hmac

    return hmac.compare_digest(left.encode("utf-8"), right.encode("utf-8"))


def _in_bounds(value: float, bounds: tuple[float, float]) -> bool:
    return bounds[0] <= value <= bounds[1]


def _sanitize_state(state: dict[str, Any]) -> tuple[dict[str, Any], str | None]:
    """拦截 NaN / Inf 等非法数值（R10），其余字段原样透传由业务层解释。"""
    cleaned: dict[str, Any] = {}
    for key, value in state.items():
        if isinstance(value, float) and not math.isfinite(value):
            return {}, f"设备状态字段 {key} 为非有限数值（NaN/Inf），已拦截"
        cleaned[key] = value
    return cleaned, None
