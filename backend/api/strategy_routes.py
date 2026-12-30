"""M8 / M9 策略层薄路由（归属：组员 2）。

严格按 AGENTS.md 第 2 节：本文件只做「请求参数解析 → 调用策略层/仓储层 → 响应包装」，
不写 SQL、不做温控与过载计算，也不直接访问模拟器。

覆盖 `docs/api-contract.md` 中的策略域端点：

============================  ====================================================
GET  /api/power/summary       全屋与分回路实时负荷（M9）
GET  /api/power/config        用电安全阈值配置
PUT  /api/power/config        在线修改阈值（答辩现场调低上限触发拦截）
GET  /api/scenes              场景列表（config_json 扁平展开）
POST /api/scenes              新增场景
PUT  /api/scenes/{id}         修改场景（部分字段合并，支撑现场即兴修改）
DELETE /api/scenes/{id}       删除场景（内置场景需 ?force=true）
POST /api/scenes/{id}/trigger 一键触发：动态温控 + 大功率错峰 + 执行明细
GET  /api/env/latest          最新室内外环境
GET  /api/adaptive/status     E1 开关、规则阈值、仲裁优先级、房间接管窗口
PUT  /api/adaptive/config     在线修改 E1 阈值
POST /api/adaptive/override/release 提前释放房间手动接管
============================  ====================================================

说明：状态回写由控制层 + 模拟器上报链路（`/api/internal/*`）负责，本路由只返回执行结果，
避免策略层重复写设备状态导致单一数据源冲突。
"""

from __future__ import annotations

import logging
import sqlite3
import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from backend.api.auth_routes import verify_request_token
from backend.control.dispatcher import CommandDispatcher
from backend.control.execution_service import DeviceExecutionService
from backend.control.ws_manager import WSManager
from backend.models.schemas import ApiResponse, DeviceCommandRequest, PowerSafetyConfig
from backend.storage.device_repo import DeviceStateRepository, RuleConfigRepository
from backend.storage.device_repo_sqlite import SQLiteDeviceStateRepository, SQLiteRuleConfigRepository
from backend.strategy.adaptive_engine import AdaptiveEngine
from backend.strategy.scene_engine import SceneEngine
from backend.strategy.safety_guard import PowerSafetyGuard
from backend.strategy.thermal_policy import DynamicThermalPolicy

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["strategy"], dependencies=[Depends(verify_request_token)])

BUILTIN_SCENES = frozenset({"scene-home", "scene-away", "scene-sleep"})
_CONFLICT_PRIORITY = ("power_safety", "manual_override", "comfort", "energy_saving")


# --------------------------------------------------------------------------- 依赖


def _repo_from_state(request: Request, attr: str, cache_attr: str, factory: Any) -> Any:
    repo = getattr(request.app.state, attr, None)
    if repo is not None:
        return repo
    cached = getattr(request.app.state, cache_attr, None)
    if cached is not None:
        return cached
    conn = getattr(request.app.state, "db_conn", None)
    if conn is None:
        from fastapi import HTTPException

        raise HTTPException(status_code=500, detail="服务未初始化数据库连接")
    cached = factory(conn)
    setattr(request.app.state, cache_attr, cached)
    return cached


def get_device_repo(request: Request) -> DeviceStateRepository:
    return _repo_from_state(request, "device_repo", "_fallback_device_repo", SQLiteDeviceStateRepository)


def get_rule_repo(request: Request) -> RuleConfigRepository:
    return _repo_from_state(request, "rule_config_repo", "_fallback_rule_repo", SQLiteRuleConfigRepository)


def _get_guard(request: Request) -> PowerSafetyGuard:
    guard = getattr(request.app.state, "power_safety_guard", None)
    if guard is not None:
        return guard
    cached = getattr(request.app.state, "_fallback_power_safety_guard", None)
    if cached is None:
        cached = PowerSafetyGuard()
        request.app.state._fallback_power_safety_guard = cached
    return cached


def _get_dispatcher(request: Request) -> CommandDispatcher | None:
    return getattr(request.app.state, "dispatcher", None)


def _get_ws_manager(request: Request) -> WSManager | None:
    return getattr(request.app.state, "ws_manager", None)


def _get_adaptive_engine(request: Request) -> AdaptiveEngine:
    engine = getattr(request.app.state, "adaptive_engine", None)
    if engine is not None:
        return engine
    cached = getattr(request.app.state, "_fallback_adaptive_engine", None)
    if cached is None:
        cached = AdaptiveEngine()
        request.app.state._fallback_adaptive_engine = cached
    return cached


def get_execution_service(request: Request) -> DeviceExecutionService | None:
    svc = getattr(request.app.state, "execution_service", None)
    if svc is not None:
        return svc
    dispatcher = _get_dispatcher(request)
    if dispatcher is None:
        return None
    svc = DeviceExecutionService(
        dispatcher=dispatcher,
        power_guard=_get_guard(request),
        adaptive_engine=_get_adaptive_engine(request),
        ws_manager=_get_ws_manager(request),
    )
    request.app.state.execution_service = svc
    return svc


def _to_power_config(raw: dict[str, Any]) -> PowerSafetyConfig:
    fields = set(PowerSafetyConfig.model_fields)
    return PowerSafetyConfig(**{k: v for k, v in raw.items() if k in fields})


# --------------------------------------------------------------------------- 请求模型


class PowerConfigUpdate(BaseModel):
    """``PUT /api/power/config`` 的部分更新载荷（缺省字段保持原值）。"""

    max_total_power_w: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    warn_ratio: float | None = Field(default=None, gt=0, le=1.0, allow_inf_nan=False)
    high_power_threshold_w: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    max_concurrent_high_power: int | None = Field(default=None, ge=1, le=16)
    stagger_interval_ms: int | None = Field(default=None, ge=0, le=60_000)
    unattended_cutoff_minutes: int | None = Field(default=None, ge=0, le=240)
    circuit_limits: dict[str, float] | None = None


class ScenePayload(BaseModel):
    """``POST|PUT /api/scenes`` 的扁平场景载荷（后端打包进 ``config_json``）。"""

    scene_id: str | None = Field(default=None, description="新增时缺省自动生成")
    name: str = Field(min_length=1, max_length=64)
    use_dynamic_thermal: bool = False
    auto_stagger_high_power: bool = False
    is_sleep_mode: bool = False
    condition: dict[str, Any] | None = None
    actions: list[dict[str, Any]] = Field(default_factory=list, max_length=32)


class AdaptiveConfigUpdate(BaseModel):
    enabled: bool | None = None
    rules: dict[str, Any] | None = None


class OverrideReleasePayload(BaseModel):
    room_id: str = Field(min_length=1)


class RoomOccupancyPayload(BaseModel):
    occupied: bool = Field(description="该房间是否检测到有人")


class AdaptiveApplyPayload(BaseModel):
    """``POST /api/adaptive/apply``：按房间预演或真实下发 E1 自适应动作。"""

    room_ids: list[str] | None = Field(default=None, description="缺省为全部上报房间")
    dry_run: bool = Field(default=False, description="true 时只返回建议动作，不下发指令")


# --------------------------------------------------------------------------- 用电安全 M9


@router.get("/power/summary", response_model=ApiResponse[dict[str, Any]], summary="全屋与分回路实时负荷")
async def power_summary(
    request: Request,
    device_repo: DeviceStateRepository = Depends(get_device_repo),
    rule_repo: RuleConfigRepository = Depends(get_rule_repo),
) -> ApiResponse[dict[str, Any]]:
    devices = device_repo.list_devices()
    config = _to_power_config(rule_repo.get_power_safety_config())
    summary = _get_guard(request).summarize_load(devices, config)
    return ApiResponse(data=summary.model_dump())


@router.get("/power/config", response_model=ApiResponse[dict[str, Any]], summary="读取用电安全阈值")
async def power_config(rule_repo: RuleConfigRepository = Depends(get_rule_repo)) -> ApiResponse[dict[str, Any]]:
    return ApiResponse(data=rule_repo.get_power_safety_config())


@router.put("/power/config", response_model=ApiResponse[dict[str, Any]], summary="在线修改用电安全阈值")
async def update_power_config(
    payload: PowerConfigUpdate,
    request: Request,
    rule_repo: RuleConfigRepository = Depends(get_rule_repo),
) -> ApiResponse[dict[str, Any]]:
    patch = payload.model_dump(exclude_none=True)
    if not patch:
        return ApiResponse(code=4001, message="没有需要更新的字段", data=None)
    updated = rule_repo.update_power_safety_config(patch)
    logger.info("用电安全阈值已更新: %s", {k: patch[k] for k in patch})
    ws_manager = _get_ws_manager(request)
    if ws_manager is not None:
        await ws_manager.broadcast("power_config_changed", {"changed": patch, "config": updated})
    return ApiResponse(data=updated)


# --------------------------------------------------------------------------- 场景 M8.2


@router.get("/scenes", response_model=ApiResponse[list[dict[str, Any]]], summary="场景列表")
async def list_scenes(rule_repo: RuleConfigRepository = Depends(get_rule_repo)) -> ApiResponse[list[dict[str, Any]]]:
    return ApiResponse(data=rule_repo.list_scenes())


@router.post("/scenes", response_model=ApiResponse[dict[str, Any]], summary="新增场景")
async def create_scene(
    payload: ScenePayload,
    rule_repo: RuleConfigRepository = Depends(get_rule_repo),
) -> ApiResponse[dict[str, Any]]:
    scene_id = (payload.scene_id or "").strip() or f"scene-custom-{uuid.uuid4().hex[:8]}"
    if rule_repo.list_scenes() and any(s["scene_id"] == scene_id for s in rule_repo.list_scenes()):
        return ApiResponse(code=4009, message=f"场景已存在: {scene_id}", data=None)
    created = rule_repo.upsert_scene({**payload.model_dump(), "scene_id": scene_id})
    return ApiResponse(data=created)


@router.put("/scenes/{scene_id}", response_model=ApiResponse[dict[str, Any]], summary="修改场景（部分合并）")
async def update_scene(
    scene_id: str,
    payload: ScenePayload,
    rule_repo: RuleConfigRepository = Depends(get_rule_repo),
) -> ApiResponse[dict[str, Any]]:
    scenes = rule_repo.list_scenes()
    existing = next((s for s in scenes if s["scene_id"] == scene_id), None)
    if existing is None:
        return ApiResponse(code=4040, message=f"场景不存在: {scene_id}", data=None)
    merged_config = dict(existing.get("config") or {})
    patch = payload.model_dump(exclude={"scene_id"}, exclude_none=True)
    merged_config.update(patch)
    updated = rule_repo.upsert_scene(
        {"scene_id": scene_id, "name": payload.name, "config": merged_config}
    )
    return ApiResponse(data=updated)


@router.delete("/scenes/{scene_id}", response_model=ApiResponse[dict[str, Any]], summary="删除场景")
async def delete_scene(
    scene_id: str,
    rule_repo: RuleConfigRepository = Depends(get_rule_repo),
    force: bool = Query(default=False, description="内置场景需显式 force=true 才允许删除"),
) -> ApiResponse[dict[str, Any]]:
    if scene_id in BUILTIN_SCENES and not force:
        return ApiResponse(code=4001, message=f"{scene_id} 为内置演示场景，如需删除请加 ?force=true", data=None)
    deleted = rule_repo.delete_scene(scene_id)
    if not deleted:
        return ApiResponse(code=4040, message=f"场景不存在: {scene_id}", data=None)
    return ApiResponse(data={"scene_id": scene_id, "deleted": True})


async def _apply_rooms_occupancy(
    room_occupancy: dict[str, bool],
    *,
    engine: AdaptiveEngine,
    device_repo: DeviceStateRepository,
    dispatcher: CommandDispatcher | None,
    ws_manager: WSManager | None,
) -> dict[str, Any]:
    cleaned = {str(rid).strip(): bool(val) for rid, val in room_occupancy.items() if str(rid).strip()}
    if not cleaned:
        return device_repo.get_latest_env() or {}

    for rid, occupied in cleaned.items():
        if occupied:
            engine.mark_room_occupied(rid)
        else:
            engine.mark_room_unoccupied(rid)

    if dispatcher is not None:
        try:
            await dispatcher.gateway.update_room_occupancy(cleaned)
        except Exception as exc:  # noqa: BLE001
            logger.warning("同步房间人体存在状态至设备层失败: %s", exc)

    latest = device_repo.get_latest_env() or {}
    existing_rooms = {
        str(r.get("room_id") or ""): r
        for r in (latest.get("rooms") or [])
        if isinstance(r, dict) and r.get("room_id")
    }
    season = str(latest.get("season") or "summer")
    outdoor_temp = latest.get("outdoor_temp")

    for rid, occupied in cleaned.items():
        cur = existing_rooms.get(rid) or {}
        try:
            device_repo.save_env_snapshot(
                {
                    "room_id": rid,
                    "season": season,
                    "outdoor_temp": outdoor_temp,
                    "temp": cur.get("temp", 26.0),
                    "humidity": cur.get("humidity", 60.0),
                    "illuminance": cur.get("illuminance", 260.0),
                    "occupancy": occupied,
                    "sensor_online": bool(cur.get("sensor_online", True)),
                }
            )
        except (sqlite3.IntegrityError, ValueError) as exc:
            logger.warning("写入房间 %s 人体存在快照跳过: %s", rid, exc)

    refreshed = device_repo.get_latest_env() or {}
    if ws_manager is not None:
        await ws_manager.broadcast(
            "env_updated",
            {
                "season": refreshed.get("season"),
                "outdoor_temp": refreshed.get("outdoor_temp"),
                "rooms": refreshed.get("rooms") or [],
            },
        )
    return refreshed


def _room_exists(request: Request, device_repo: DeviceStateRepository, room_id: str) -> bool:
    conn = getattr(request.app.state, "db_conn", None)
    if conn is not None:
        row = conn.execute("SELECT 1 FROM rooms WHERE room_id = ?", (room_id,)).fetchone()
        return row is not None
    env_rooms = {
        str(r.get("room_id") or "")
        for r in ((device_repo.get_latest_env() or {}).get("rooms") or [])
        if isinstance(r, dict)
    }
    dev_rooms = {str(d.get("room_id") or "") for d in device_repo.list_devices()}
    return room_id in (env_rooms | dev_rooms)


@router.post("/scenes/{scene_id}/trigger", response_model=ApiResponse[dict[str, Any]], summary="一键触发场景")
async def trigger_scene(
    scene_id: str,
    request: Request,
    rule_repo: RuleConfigRepository = Depends(get_rule_repo),
    device_repo: DeviceStateRepository = Depends(get_device_repo),
) -> ApiResponse[dict[str, Any]]:
    scene = next((s for s in rule_repo.list_scenes() if s["scene_id"] == scene_id), None)
    if scene is None:
        return ApiResponse(code=4040, message=f"场景不存在: {scene_id}", data=None)

    dispatcher = _get_dispatcher(request)
    if dispatcher is None:
        return ApiResponse(code=5003, message="控制层未装配，无法下发场景指令", data=None)

    devices = device_repo.list_devices()
    devices_by_id = {str(d["device_id"]): d for d in devices}
    env = device_repo.get_latest_env() or {}
    ws_manager = _get_ws_manager(request)
    engine_adaptive = _get_adaptive_engine(request)

    if scene_id == "scene-away":
        all_room_ids = {
            str(r.get("room_id") or "")
            for r in (env.get("rooms") or [])
            if isinstance(r, dict) and r.get("room_id")
        } | {str(d.get("room_id") or "") for d in devices if d.get("room_id")}
        if all_room_ids:
            env = await _apply_rooms_occupancy(
                {rid: False for rid in all_room_ids},
                engine=engine_adaptive,
                device_repo=device_repo,
                dispatcher=dispatcher,
                ws_manager=ws_manager,
            )
    else:
        occupied_room_ids: set[str] = set()
        for act in (scene.get("config") or {}).get("actions") or []:
            if not isinstance(act, dict):
                continue
            if act.get("capability") == "power" and act.get("value") is True:
                dev_id = str(act.get("deviceId") or act.get("device_id") or "")
                room_id = str((devices_by_id.get(dev_id) or {}).get("room_id") or "")
                if room_id:
                    occupied_room_ids.add(room_id)
        if scene_id == "scene-home":
            candidate_rooms = {
                str(r.get("room_id") or "")
                for r in (env.get("rooms") or [])
                if isinstance(r, dict) and r.get("room_id")
            } | {str(d.get("room_id") or "") for d in devices if d.get("room_id")}
            for rid in candidate_rooms:
                if "living" in rid.lower():
                    occupied_room_ids.add(rid)
        if occupied_room_ids:
            env = await _apply_rooms_occupancy(
                {rid: True for rid in occupied_room_ids},
                engine=engine_adaptive,
                device_repo=device_repo,
                dispatcher=dispatcher,
                ws_manager=ws_manager,
            )

    if not env.get("rooms"):
        logger.warning("触发场景 %s 时缺少环境数据，温控按默认夏季参数评估", scene_id)
        env = {"season": "summer", "outdoor_temp": 30.0, "rooms": []}

    exec_svc = get_execution_service(request)

    async def _exec_scene_cmd(cmd: DeviceCommandRequest, sim_now: Any) -> dict[str, Any]:
        assert exec_svc is not None
        return await exec_svc.execute(cmd, device_repo, rule_repo, source="scene", now=sim_now)

    adaptive_rules = (rule_repo.get_adaptive_config() or {}).get("rules") or {}
    engine = SceneEngine(
        dispatcher=dispatcher,
        thermal_policy=DynamicThermalPolicy.from_rules(adaptive_rules),
        power_guard=_get_guard(request),
    )
    result = await engine.trigger_scene(
        scene_config={**scene.get("config", {}), "scene_id": scene_id, "name": scene.get("name", scene_id)},
        env_snapshot=env,
        devices_by_id=devices_by_id,
        power_config=_to_power_config(rule_repo.get_power_safety_config()),
        execute_fn=_exec_scene_cmd if exec_svc is not None else None,
    )

    if ws_manager is not None:
        await ws_manager.broadcast(
            "scene_executed",
            {
                "sceneId": scene_id,
                "sceneName": result["scene_name"],
                "summary": result["summary"],
                "actions": result["actions"],
            },
        )
    return ApiResponse(data=result)


# --------------------------------------------------------------------------- 环境与自适应 E1


@router.get("/env/latest", response_model=ApiResponse[dict[str, Any]], summary="最新室内外环境")
async def env_latest(device_repo: DeviceStateRepository = Depends(get_device_repo)) -> ApiResponse[dict[str, Any]]:
    return ApiResponse(data=device_repo.get_latest_env() or {})


@router.put(
    "/env/rooms/{room_id}/occupancy",
    response_model=ApiResponse[dict[str, Any]],
    summary="更新房间人体存在感应状态",
)
async def update_room_occupancy(
    room_id: str,
    payload: RoomOccupancyPayload,
    request: Request,
    rule_repo: RuleConfigRepository = Depends(get_rule_repo),
    device_repo: DeviceStateRepository = Depends(get_device_repo),
) -> ApiResponse[dict[str, Any]]:
    clean_room_id = room_id.strip()
    if not clean_room_id or not _room_exists(request, device_repo, clean_room_id):
        return ApiResponse(code=4040, message=f"房间不存在: {room_id}", data=None)

    engine = _get_adaptive_engine(request)
    updated_env = await _apply_rooms_occupancy(
        {clean_room_id: payload.occupied},
        engine=engine,
        device_repo=device_repo,
        dispatcher=_get_dispatcher(request),
        ws_manager=_get_ws_manager(request),
    )

    adaptive_summary: dict[str, Any] | None = None
    if payload.occupied:
        adaptive_summary = await run_adaptive_for_rooms(
            engine=engine,
            exec_svc=get_execution_service(request),
            device_repo=device_repo,
            rule_repo=rule_repo,
            room_ids=[clean_room_id],
            dry_run=False,
        )

    return ApiResponse(
        data={
            "room_id": clean_room_id,
            "occupied": payload.occupied,
            "env": updated_env,
            "adaptive": adaptive_summary,
        }
    )


@router.get("/adaptive/status", response_model=ApiResponse[dict[str, Any]], summary="E1 自适应状态")
async def adaptive_status(
    request: Request,
    rule_repo: RuleConfigRepository = Depends(get_rule_repo),
    device_repo: DeviceStateRepository = Depends(get_device_repo),
) -> ApiResponse[dict[str, Any]]:
    config = rule_repo.get_adaptive_config() or {}
    engine = _get_adaptive_engine(request)
    overrides = engine.get_active_overrides()
    return ApiResponse(
        data={
            "enabled": bool(config.get("enabled", True)),
            "rules": config.get("rules", {}),
            "priority": list(_CONFLICT_PRIORITY),
            "override_minutes": getattr(engine, "override_minutes", 30),
            "manual_overrides": overrides,
            "unoccupied_since": engine.get_unoccupied_since(),
            "env": device_repo.get_latest_env() or {},
            "updated_at": config.get("updated_at"),
        }
    )


@router.put("/adaptive/config", response_model=ApiResponse[dict[str, Any]], summary="在线修改 E1 阈值")
async def update_adaptive_config(
    payload: AdaptiveConfigUpdate,
    request: Request,
    rule_repo: RuleConfigRepository = Depends(get_rule_repo),
) -> ApiResponse[dict[str, Any]]:
    patch = payload.model_dump(exclude_none=True)
    if not patch:
        return ApiResponse(code=4001, message="没有需要更新的字段", data=None)
    updated = rule_repo.update_adaptive_config(patch)
    ws_manager = _get_ws_manager(request)
    if ws_manager is not None:
        await ws_manager.broadcast("adaptive_config_changed", {"config": updated})
    return ApiResponse(data=updated)


@router.post("/adaptive/override/release", response_model=ApiResponse[dict[str, Any]], summary="释放手动接管")
async def release_override(
    payload: OverrideReleasePayload,
    request: Request,
) -> ApiResponse[dict[str, Any]]:
    engine = _get_adaptive_engine(request)
    engine.release_manual_override(payload.room_id)
    ws_manager = _get_ws_manager(request)
    if ws_manager is not None:
        await ws_manager.broadcast("adaptive_override_changed", {"room_id": payload.room_id, "released": True})
    return ApiResponse(data={"room_id": payload.room_id, "released": True})


async def run_adaptive_for_rooms(
    *,
    engine: AdaptiveEngine,
    exec_svc: DeviceExecutionService | None,
    device_repo: DeviceStateRepository,
    rule_repo: RuleConfigRepository,
    room_ids: list[str] | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """公共 E1 评估与执行入口：供 POST /api/adaptive/apply 与内部环境上报自动触发共用。"""
    from collections import defaultdict

    config = rule_repo.get_adaptive_config() or {}
    if not bool(config.get("enabled", True)):
        return {"enabled": False, "evaluated_rooms": 0, "actions": [], "dry_run": dry_run}

    env = device_repo.get_latest_env() or {}
    devices = device_repo.list_devices()
    by_room: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for dev in devices:
        by_room[str(dev.get("room_id") or "")].append(dev)

    results: list[dict[str, Any]] = []
    evaluated = 0
    for room_env in env.get("rooms", []):
        room_id = str(room_env.get("room_id") or "")
        if room_ids and room_id not in room_ids:
            continue
        evaluated += 1
        for action in engine.evaluate_room(room_env, config, devices=by_room.get(room_id, [])):
            item = {**action, "roomId": room_id}
            if dry_run or exec_svc is None:
                item["status"] = "planned"
                results.append(item)
                continue
            command = DeviceCommandRequest(
                deviceId=action["deviceId"],
                capability=action["capability"],
                value=action["value"],
                requestId=f"adaptive-{room_id}-{uuid.uuid4().hex[:8]}",
            )
            outcome = await exec_svc.execute(command, device_repo, rule_repo, source="adaptive")
            item.update(
                status=outcome.get("status", "failed"),
                retries=outcome.get("retries", 0),
                error=outcome.get("error"),
                suggested_delay_ms=outcome.get("suggested_delay_ms"),
            )
            results.append(item)

    summary = {
        "total": len(results),
        "success": sum(1 for r in results if r.get("status") == "success"),
        "planned": sum(1 for r in results if r.get("status") == "planned"),
        "failed": sum(1 for r in results if r.get("status") in {"failed", "power_blocked", "offline", "timeout"}),
    }
    return {
        "enabled": True,
        "dry_run": dry_run,
        "evaluated_rooms": evaluated,
        "actions": results,
        "summary": summary,
    }


@router.post("/adaptive/apply", response_model=ApiResponse[dict[str, Any]], summary="执行 E1 自适应（可预演）")
async def apply_adaptive(
    payload: AdaptiveApplyPayload,
    request: Request,
    rule_repo: RuleConfigRepository = Depends(get_rule_repo),
    device_repo: DeviceStateRepository = Depends(get_device_repo),
) -> ApiResponse[dict[str, Any]]:
    """按房间调用 ``AdaptiveEngine.evaluate_room``：预演返回建议，否则经统一执行协调器下发。"""
    exec_svc = get_execution_service(request) if not payload.dry_run else None
    if exec_svc is None and not payload.dry_run:
        return ApiResponse(code=5003, message="控制层未装配，无法执行自适应动作", data=None)

    data = await run_adaptive_for_rooms(
        engine=_get_adaptive_engine(request),
        exec_svc=exec_svc,
        device_repo=device_repo,
        rule_repo=rule_repo,
        room_ids=payload.room_ids,
        dry_run=payload.dry_run,
    )
    return ApiResponse(data=data)
