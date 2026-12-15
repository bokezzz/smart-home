"""M5.1 / M6 / M7 设备与类型库薄路由（归属：组员 1）。

严格按 AGENTS.md 第 2 节：本文件只做请求参数解析、依赖注入与响应包装，不写 SQL、
不做温控/过载计算，也不直接访问模拟器（统一经控制层 ``CommandDispatcher``）。

覆盖 ``docs/api-contract.md`` 第 4.1 / 5 节：

==============================  ====================================================
GET  /api/furniture-types       家具/设备类型库（类型—功率—能力元数据）
POST /api/furniture-types       配置化注册新设备类型（新增类型免改核心代码）
GET  /api/devices               全部设备实例（含回路、在线、实时功率与状态）
POST /api/devices/{id}/commands 统一下发四元组指令（含 M9 用电安全前置拦截）
GET  /api/devices/{id}/state-logs 历史状态与功率时间序列
==============================  ====================================================
"""

from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, Field

from backend.control.dispatcher import CommandDispatcher
from backend.models.schemas import (
    ApiResponse,
    CapabilityMeta,
    DeviceCommandRequest,
    DeviceCommandResult,
)
from backend.storage.device_repo import DeviceStateRepository, SQLiteDeviceStateRepository
from backend.storage.device_type_repo import (
    DeviceTypeRepository,
    SQLiteDeviceTypeRepository,
)

router = APIRouter(prefix="/api", tags=["devices"])

_COMMAND_ERROR_CODES: dict[str, int] = {
    "failed": 4001,
    "offline": 5001,
    "timeout": 5002,
    "power_blocked": 5004,
}


# --------------------------------------------------------------------------- 依赖


def _device_repo(request: Request) -> DeviceStateRepository:
    repo = getattr(request.app.state, "device_repo", None)
    if repo is not None:
        return repo
    cached = getattr(request.app.state, "_fallback_device_repo", None)
    if cached is not None:
        return cached
    conn = _require_db(request)
    cached = SQLiteDeviceStateRepository(conn)
    request.app.state._fallback_device_repo = cached
    return cached


def _type_repo(request: Request) -> DeviceTypeRepository:
    repo = getattr(request.app.state, "device_type_repo", None)
    if repo is not None:
        return repo
    cached = getattr(request.app.state, "_fallback_type_repo", None)
    if cached is not None:
        return cached
    conn = _require_db(request)
    cached = SQLiteDeviceTypeRepository(conn)
    request.app.state._fallback_type_repo = cached
    return cached


def _require_db(request: Request) -> sqlite3.Connection:
    conn = getattr(request.app.state, "db_conn", None)
    if conn is None:
        from fastapi import HTTPException

        raise HTTPException(status_code=500, detail="服务未初始化数据库连接")
    return conn


# --------------------------------------------------------------------------- 请求模型


class FurnitureTypeCreatePayload(BaseModel):
    """``POST /api/furniture-types`` 载荷（与契约 4.1 示例一致）。"""

    type_id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=64)
    category: str = Field(default="appliance", max_length=32)
    is_smart: bool = False
    rated_power_w: float = Field(default=0.0, ge=0.0, allow_inf_nan=False)
    is_high_power: bool = False
    power_priority: int = Field(default=5, ge=1, le=99)
    default_size: dict[str, float] = Field(default_factory=dict)
    icon: str = ""
    preview_image: str = ""
    capabilities: list[dict[str, Any]] = Field(default_factory=list)


# --------------------------------------------------------------------------- 类型库


@router.get(
    "/furniture-types",
    response_model=ApiResponse[list[dict[str, Any]]],
    summary="家具/设备类型库与能力元数据",
)
async def list_furniture_types(request: Request) -> ApiResponse[list[dict[str, Any]]]:
    return ApiResponse(data=_type_repo(request).list_types())


@router.post(
    "/furniture-types",
    response_model=ApiResponse[dict[str, Any]],
    summary="配置化注册新设备类型",
)
async def register_furniture_type(
    payload: FurnitureTypeCreatePayload, request: Request
) -> ApiResponse[dict[str, Any]]:
    try:
        capabilities = [
            CapabilityMeta(**item).model_dump(exclude_none=True)
            for item in payload.capabilities
        ]
        type_def = payload.model_dump()
        type_def["capabilities"] = capabilities
        created = _type_repo(request).register_type(type_def)
    except (ValueError, TypeError) as exc:
        return ApiResponse(code=4001, message=f"设备类型元数据校验失败: {exc}", data=None)
    except sqlite3.IntegrityError as exc:
        return ApiResponse(code=4001, message=f"设备类型已存在或关联数据非法: {exc}", data=None)
    return ApiResponse(data=created)


# --------------------------------------------------------------------------- 设备


@router.get(
    "/devices",
    response_model=ApiResponse[list[dict[str, Any]]],
    summary="全部设备实例与实时参数",
)
async def list_devices(request: Request) -> ApiResponse[list[dict[str, Any]]]:
    return ApiResponse(data=_device_repo(request).list_devices())


@router.post(
    "/devices/{device_id}/commands",
    response_model=ApiResponse[DeviceCommandResult],
    summary="下发统一四元组设备控制指令",
)
async def send_device_command(
    device_id: str,
    payload: DeviceCommandRequest,
    request: Request,
) -> ApiResponse[DeviceCommandResult]:
    if payload.deviceId != device_id:
        return ApiResponse(
            code=4001,
            message="请求体 deviceId 与路径参数不一致",
            data=None,
        )

    repo = _device_repo(request)
    device = repo.get_device(device_id)
    if device is None:
        return ApiResponse(code=4040, message=f"设备不存在: {device_id}", data=None)

    dispatcher: CommandDispatcher | None = getattr(request.app.state, "dispatcher", None)
    if dispatcher is None:
        return ApiResponse(code=5003, message="控制层未装配，无法下发指令", data=None)

    adaptive_engine = getattr(request.app.state, "adaptive_engine", None)
    on_manual_control = (
        adaptive_engine.mark_manual_override if adaptive_engine is not None else None
    )

    result = await dispatcher.dispatch(
        payload,
        device.get("capabilities", []),
        source="manual",
        room_id=device.get("room_id"),
        on_manual_control=on_manual_control,
    )

    if result.status == "success":
        return ApiResponse(data=result)
    return ApiResponse(
        code=_COMMAND_ERROR_CODES.get(result.status, 4001),
        message=result.error or "指令执行失败",
        data=result,
    )


@router.get(
    "/devices/{device_id}/state-logs",
    response_model=ApiResponse[list[dict[str, Any]]],
    summary="设备历史状态与功率时间序列",
)
async def get_device_state_logs(
    device_id: str,
    request: Request,
    limit: int = Query(default=50, ge=1, le=500),
) -> ApiResponse[list[dict[str, Any]]]:
    repo = _device_repo(request)
    if repo.get_device(device_id) is None:
        return ApiResponse(code=4040, message=f"设备不存在: {device_id}", data=None)
    return ApiResponse(data=repo.get_state_logs(device_id, limit=limit))
