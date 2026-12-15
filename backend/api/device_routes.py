"""M5 / M6 设备类型库、设备列表、直接控电器（含 M9 用电安全拦截）与历史曲线路由。"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from backend.api.auth_routes import verify_request_token
from backend.control.dispatcher import CommandDispatcher
from backend.control.execution_service import DeviceExecutionService
from backend.control.ws_manager import WSManager
from backend.models.schemas import (
    ApiResponse,
    CapabilityMeta,
    DeviceCommandRequest,
    PowerSafetyConfig,
)
from backend.storage.device_repo import DeviceStateRepository, RuleConfigRepository
from backend.storage.device_repo_sqlite import SQLiteDeviceStateRepository, SQLiteRuleConfigRepository
from backend.storage.device_type_repo import DeviceTypeRepository, SQLiteDeviceTypeRepository
from backend.strategy.adaptive_engine import AdaptiveEngine
from backend.strategy.safety_guard import PowerSafetyGuard

router = APIRouter(prefix="/api", tags=["devices"], dependencies=[Depends(verify_request_token)])


def _get_execution_service(request: Request) -> DeviceExecutionService | None:
    svc = getattr(request.app.state, "execution_service", None)
    if svc is not None:
        return svc
    dispatcher: CommandDispatcher | None = getattr(request.app.state, "dispatcher", None)
    if dispatcher is None:
        return None
    guard = getattr(request.app.state, "power_safety_guard", None)
    if guard is None:
        guard = PowerSafetyGuard()
        request.app.state.power_safety_guard = guard
    adaptive = getattr(request.app.state, "adaptive_engine", None)
    if adaptive is None:
        adaptive = AdaptiveEngine()
        request.app.state.adaptive_engine = adaptive
    ws_manager: WSManager | None = getattr(request.app.state, "ws_manager", None)
    svc = DeviceExecutionService(
        dispatcher=dispatcher,
        power_guard=guard,
        adaptive_engine=adaptive,
        ws_manager=ws_manager,
    )
    request.app.state.execution_service = svc
    return svc


def _get_type_repo(request: Request) -> DeviceTypeRepository:
    repo = getattr(request.app.state, "device_type_repo", None)
    if repo is not None:
        return repo
    conn = getattr(request.app.state, "db_conn", None)
    if conn is None:
        raise HTTPException(status_code=500, detail="服务未初始化数据库连接")
    repo = SQLiteDeviceTypeRepository(conn)
    request.app.state.device_type_repo = repo
    return repo


def _get_device_repo(request: Request) -> DeviceStateRepository:
    repo = getattr(request.app.state, "device_repo", None)
    if repo is not None:
        return repo
    conn = getattr(request.app.state, "db_conn", None)
    if conn is None:
        raise HTTPException(status_code=500, detail="服务未初始化数据库连接")
    repo = SQLiteDeviceStateRepository(conn)
    request.app.state.device_repo = repo
    return repo


def _get_rule_repo(request: Request) -> RuleConfigRepository:
    repo = getattr(request.app.state, "rule_config_repo", None)
    if repo is not None:
        return repo
    conn = getattr(request.app.state, "db_conn", None)
    if conn is None:
        raise HTTPException(status_code=500, detail="服务未初始化数据库连接")
    repo = SQLiteRuleConfigRepository(conn)
    request.app.state.rule_config_repo = repo
    return repo


def _to_capabilities(raw: Any) -> list[CapabilityMeta]:
    caps: list[CapabilityMeta] = []
    for item in raw or []:
        if isinstance(item, CapabilityMeta):
            caps.append(item)
        elif isinstance(item, dict):
            try:
                caps.append(CapabilityMeta(**item))
            except (TypeError, ValueError):
                continue
    return caps


def _to_power_config(raw: dict[str, Any]) -> PowerSafetyConfig:
    fields = set(PowerSafetyConfig.model_fields)
    return PowerSafetyConfig(**{k: v for k, v in raw.items() if k in fields})


class FurnitureTypeCreate(BaseModel):
    type_id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=64)
    category: str = Field(default="appliance", min_length=1, max_length=32)
    is_smart: bool = True
    rated_power_w: float = Field(default=0.0, ge=0.0)
    is_high_power: bool = False
    power_priority: int = Field(default=5, ge=1, le=10)
    default_size: dict[str, Any] = Field(default_factory=lambda: {"width": 0.5, "depth": 0.5, "height": 0.5})
    icon: str = ""
    preview_image: str = ""
    capabilities: list[dict[str, Any]] = Field(default_factory=list)


@router.get("/furniture-types", response_model=ApiResponse[list[dict[str, Any]]], summary="家具/设备类型库")
async def list_furniture_types(
    type_repo: DeviceTypeRepository = Depends(_get_type_repo),
) -> ApiResponse[list[dict[str, Any]]]:
    return ApiResponse(data=type_repo.list_types())


@router.post("/furniture-types", response_model=ApiResponse[dict[str, Any]], summary="配置化注册新设备类型")
async def register_furniture_type(
    payload: FurnitureTypeCreate,
    type_repo: DeviceTypeRepository = Depends(_get_type_repo),
) -> ApiResponse[dict[str, Any]]:
    try:
        created = type_repo.register_type(payload.model_dump())
    except ValueError as exc:
        return ApiResponse(code=4001, message=str(exc), data=None)
    return ApiResponse(data=created)


@router.get("/devices", response_model=ApiResponse[list[dict[str, Any]]], summary="全屋智能设备列表与实时功耗")
async def list_devices(
    device_repo: DeviceStateRepository = Depends(_get_device_repo),
) -> ApiResponse[list[dict[str, Any]]]:
    return ApiResponse(data=device_repo.list_devices())


@router.post(
    "/devices/{device_id}/commands",
    response_model=ApiResponse[dict[str, Any]],
    summary="下发统一四元组控制指令（含 M9 并发用电安全准入拦截）",
)
async def send_device_command(
    device_id: str,
    payload: DeviceCommandRequest,
    request: Request,
    device_repo: DeviceStateRepository = Depends(_get_device_repo),
    rule_repo: RuleConfigRepository = Depends(_get_rule_repo),
) -> ApiResponse[dict[str, Any]]:
    exec_svc = _get_execution_service(request)
    if exec_svc is None:
        return ApiResponse(code=5003, message="控制层未装配，无法下发控制指令", data=None)

    cmd = payload.model_copy(update={"deviceId": device_id})
    outcome = await exec_svc.execute(cmd, device_repo, rule_repo, source="manual")
    code = int(outcome.pop("code", 0))
    message = str(outcome.pop("message", "ok"))
    return ApiResponse(code=code, message=message, data=outcome if code != 4040 else None)


@router.get(
    "/devices/{device_id}/state-logs",
    response_model=ApiResponse[list[dict[str, Any]]],
    summary="设备历史状态与功率时间序列",
)
async def get_device_state_logs(
    device_id: str,
    limit: int = Query(default=50, ge=1, le=200),
    device_repo: DeviceStateRepository = Depends(_get_device_repo),
) -> ApiResponse[list[dict[str, Any]]]:
    if device_repo.get_device(device_id) is None:
        return ApiResponse(code=4040, message=f"设备不存在: {device_id}", data=[])
    return ApiResponse(data=device_repo.get_state_logs(device_id, limit=limit))
