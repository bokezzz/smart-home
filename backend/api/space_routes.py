"""空间与家具资产薄路由层（M4.2 / M4.3，归属：组长）。

职责：仅负责请求参数校验、JSON/CSV 格式编解码、调用仓储层与统一 ApiResponse 包装。
"""

from __future__ import annotations

import csv
import io
import json
import sqlite3
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from backend.api.auth_routes import verify_request_token
from backend.control.gateway import DeviceGateway
from backend.models.schemas import ApiResponse
from backend.storage.device_repo import DeviceStateRepository
from backend.storage.floorplan_repo import FloorplanRepository
from backend.storage.furniture_repo import FurnitureRepository
from backend.storage.house_presets import activate_house_preset, list_house_presets

router = APIRouter(prefix="/api", tags=["space-and-furniture"], dependencies=[Depends(verify_request_token)])


def _get_gateway(request: Request) -> DeviceGateway | None:
    return getattr(request.app.state, "gateway", None)


def _get_device_repo(request: Request) -> DeviceStateRepository | None:
    return getattr(request.app.state, "device_repo", None)


async def _sync_devices_to_gateway(
    request: Request,
    device_ids: list[str],
    *,
    replace: bool = False,
) -> bool:
    """将数据库新写入/更新的智能设备经控制层网关幂等同步至设备层（Repository 绝不发 HTTP）。"""
    gateway = _get_gateway(request)
    device_repo = _get_device_repo(request)
    if gateway is None or device_repo is None or (not replace and not device_ids):
        return True
    devices = [d for dev_id in device_ids if (d := device_repo.get_device(dev_id)) is not None]
    if not devices and not replace:
        return True
    ok = await gateway.sync_all_devices(devices, replace=replace)
    if not ok:
        # 同步失败时不伪造在线成功，标记设备离线以便前端准确显示并触发后续自动重同步恢复
        for dev in devices:
            device_repo.update_device_state(str(dev["device_id"]), {}, online=False, source="sync_failed")
    return ok


async def _remove_devices_from_gateway(request: Request, device_ids: list[str]) -> None:
    gateway = _get_gateway(request)
    if gateway is None:
        return
    for dev_id in device_ids:
        if dev_id:
            await gateway.remove_device(dev_id)


def _get_floorplan_repo(request: Request) -> FloorplanRepository:
    return request.app.state.floorplan_repo


def _get_furniture_repo(request: Request) -> FurnitureRepository:
    return request.app.state.furniture_repo


class RoomCreatePayload(BaseModel):
    room_id: str | None = None
    floorplan_id: str | None = None
    floor_id: str = "floor-1"
    name: str = Field(min_length=1, max_length=64)
    area: float = Field(default=0.0, ge=0.0)
    polygon: list[list[float]] = Field(default_factory=list)


class FurnitureCreatePayload(BaseModel):
    furniture_id: str | None = None
    type_id: str = Field(min_length=1)
    room_id: str | None = None
    name: str | None = None
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0
    rotation: float = 0.0
    circuit: str | None = None
    extra: dict[str, Any] = Field(default_factory=dict)


class FurnitureUpdatePayload(BaseModel):
    room_id: str | None = None
    name: str | None = None
    x: float | None = None
    y: float | None = None
    z: float | None = None
    rotation: float | None = None
    circuit: str | None = None
    extra: dict[str, Any] | None = None


class FurnitureImportPayload(BaseModel):
    format: Literal["json", "csv"] = "json"
    content: str | None = None
    items: list[dict[str, Any]] | None = None


@router.get("/floorplan", response_model=ApiResponse[dict[str, Any]])
def get_floorplan(repo: FloorplanRepository = Depends(_get_floorplan_repo)) -> ApiResponse[dict[str, Any]]:
    return ApiResponse(data=repo.get_floorplan())


@router.get("/floorplan/presets", response_model=ApiResponse[list[dict[str, Any]]])
def get_floorplan_presets(request: Request) -> ApiResponse[list[dict[str, Any]]]:
    return ApiResponse(data=list_house_presets(request.app.state.db_conn))


@router.post("/floorplan/presets/{preset_id}/activate", response_model=ApiResponse[dict[str, Any]])
async def switch_floorplan_preset(
    preset_id: str,
    request: Request,
    repo: FloorplanRepository = Depends(_get_floorplan_repo),
    furn_repo: FurnitureRepository = Depends(_get_furniture_repo),
) -> ApiResponse[dict[str, Any]]:
    before_dev_ids = [str(f["device_id"]) for f in furn_repo.list_furniture() if f.get("device_id")]
    try:
        meta = activate_house_preset(request.app.state.db_conn, preset_id)
    except ValueError as exc:
        return ApiResponse(code=4040, message=str(exc), data=None)

    after_dev_ids = [str(f["device_id"]) for f in furn_repo.list_furniture() if f.get("device_id")]
    removed = [d for d in before_dev_ids if d not in set(after_dev_ids)]
    await _remove_devices_from_gateway(request, removed)
    synced = await _sync_devices_to_gateway(request, after_dev_ids, replace=True)

    fp = repo.get_floorplan()
    gateway = _get_gateway(request)
    if gateway is not None:
        room_ids = [str(r["room_id"]) for r in fp.get("rooms", []) if r.get("room_id")]
        await gateway.sync_rooms(room_ids)

    ws_manager = getattr(request.app.state, "ws_manager", None)
    if ws_manager is not None:
        await ws_manager.broadcast("floorplan_preset_switched", {"preset_id": preset_id, "name": meta["name"]})

    return ApiResponse(
        data={
            "preset": meta,
            "floorplan": fp,
            "synced_devices": len(after_dev_ids),
            "gateway_synced": synced,
        }
    )


@router.put("/floorplan", response_model=ApiResponse[dict[str, Any]])
async def save_floorplan(
    payload: dict[str, Any],
    request: Request,
    repo: FloorplanRepository = Depends(_get_floorplan_repo),
    furn_repo: FurnitureRepository = Depends(_get_furniture_repo),
) -> ApiResponse[dict[str, Any]]:
    # 先记录将要删除的家具对应 device_id，事务提交后同步注销模拟器侧设备
    before_furn = {f["furniture_id"]: f.get("device_id") for f in furn_repo.list_furniture()}
    before_dev_ids = {d for d in before_furn.values() if d}
    try:
        saved = repo.save_floorplan(payload)
    except (ValueError, sqlite3.IntegrityError) as exc:
        return ApiResponse(code=4001, message=str(exc), data=None)

    after_dev_ids = {f.get("device_id") for f in saved.get("furniture", []) if f.get("device_id")}
    added_dev_ids = sorted(after_dev_ids - before_dev_ids)
    removed_dev_ids = sorted(before_dev_ids - after_dev_ids)
    await _remove_devices_from_gateway(request, removed_dev_ids)
    synced = await _sync_devices_to_gateway(request, added_dev_ids)
    if not synced:
        saved = repo.get_floorplan()
        saved["sync_warning"] = "新设备已入库，但模拟器暂不可达，将在控制时自动重试同步"
    return ApiResponse(data=saved)


@router.get("/rooms", response_model=ApiResponse[list[dict[str, Any]]])
def list_rooms(repo: FloorplanRepository = Depends(_get_floorplan_repo)) -> ApiResponse[list[dict[str, Any]]]:
    return ApiResponse(data=repo.list_rooms())


@router.post("/rooms", response_model=ApiResponse[dict[str, Any]])
def create_room(
    payload: RoomCreatePayload,
    repo: FloorplanRepository = Depends(_get_floorplan_repo),
) -> ApiResponse[dict[str, Any]]:
    return ApiResponse(data=repo.create_room(payload.model_dump()))


@router.delete("/rooms/{room_id}", response_model=ApiResponse[dict[str, bool]])
def delete_room(
    room_id: str,
    repo: FloorplanRepository = Depends(_get_floorplan_repo),
) -> ApiResponse[dict[str, bool]]:
    try:
        deleted = repo.delete_room(room_id)
    except ValueError as exc:
        return ApiResponse(code=4001, message=str(exc), data=None)
    if not deleted:
        return ApiResponse(code=4040, message=f"未找到房间: {room_id}", data=None)
    return ApiResponse(data={"deleted": True})


@router.get("/furniture", response_model=ApiResponse[list[dict[str, Any]]])
def list_furniture(
    room_id: str | None = Query(default=None),
    category: str | None = Query(default=None),
    q: str | None = Query(default=None),
    repo: FurnitureRepository = Depends(_get_furniture_repo),
) -> ApiResponse[list[dict[str, Any]]]:
    return ApiResponse(data=repo.list_furniture(room_id=room_id, category=category, q=q))


@router.get("/furniture/export")
def export_furniture(
    format: Literal["json", "csv"] = Query(default="json"),
    repo: FurnitureRepository = Depends(_get_furniture_repo),
) -> PlainTextResponse:
    items = repo.list_furniture()
    if format == "csv":
        buf = io.StringIO()
        fieldnames = ["furniture_id", "type_id", "room_id", "name", "x", "y", "z", "rotation", "circuit"]
        writer = csv.DictWriter(buf, fieldnames=fieldnames)
        writer.writeheader()
        for it in items:
            writer.writerow({k: it.get(k, "") for k in fieldnames})
        return PlainTextResponse(content=buf.getvalue(), media_type="text/csv; charset=utf-8")

    return PlainTextResponse(
        content=json.dumps(items, ensure_ascii=False, indent=2),
        media_type="application/json; charset=utf-8",
    )


@router.post("/furniture/import", response_model=ApiResponse[dict[str, Any]])
async def import_furniture(
    payload: FurnitureImportPayload,
    request: Request,
    repo: FurnitureRepository = Depends(_get_furniture_repo),
) -> ApiResponse[dict[str, Any]]:
    before_dev_ids = {f.get("device_id") for f in repo.list_furniture() if f.get("device_id")}
    try:
        if payload.items is not None:
            parsed_items = payload.items
        elif payload.content is not None:
            if payload.format == "csv":
                reader = csv.DictReader(io.StringIO(payload.content))
                parsed_items = [dict(row) for row in reader]
            else:
                raw = json.loads(payload.content)
                if not isinstance(raw, list):
                    return ApiResponse(code=4001, message="JSON 导入内容必须为数组", data=None)
                parsed_items = raw
        else:
            return ApiResponse(code=4001, message="请提供 items 或 content 导入数据", data=None)

        imported = repo.bulk_create_furniture(parsed_items)
        after_dev_ids = {f.get("device_id") for f in repo.list_furniture() if f.get("device_id")}
        new_dev_ids = sorted(after_dev_ids - before_dev_ids)
        synced = await _sync_devices_to_gateway(request, new_dev_ids)
        return ApiResponse(data={"imported": imported, "synced_devices": len(new_dev_ids), "gateway_synced": synced})
    except (json.JSONDecodeError, ValueError, KeyError, sqlite3.IntegrityError) as exc:
        return ApiResponse(code=4001, message=f"导入数据格式非法或存在重复/无效外键: {exc}", data=None)


@router.post("/furniture", response_model=ApiResponse[dict[str, Any]])
async def create_furniture(
    payload: FurnitureCreatePayload,
    request: Request,
    repo: FurnitureRepository = Depends(_get_furniture_repo),
) -> ApiResponse[dict[str, Any]]:
    try:
        created = repo.create_furniture(payload.model_dump(exclude_none=True))
    except (ValueError, sqlite3.IntegrityError) as exc:
        return ApiResponse(code=4001, message=str(exc), data=None)
    dev_id = created.get("device_id")
    if dev_id:
        synced = await _sync_devices_to_gateway(request, [str(dev_id)])
        if not synced:
            created = repo.get_furniture(str(created["furniture_id"])) or created
            created["sync_warning"] = "设备已入库，模拟器暂未同步，控制时将自动重试同步"
    return ApiResponse(data=created)


@router.put("/furniture/{furniture_id}", response_model=ApiResponse[dict[str, Any]])
async def update_furniture(
    furniture_id: str,
    payload: FurnitureUpdatePayload,
    request: Request,
    repo: FurnitureRepository = Depends(_get_furniture_repo),
) -> ApiResponse[dict[str, Any]]:
    updated = repo.update_furniture(furniture_id, payload.model_dump(exclude_unset=True))
    if updated is None:
        return ApiResponse(code=4040, message=f"未找到家具: {furniture_id}", data=None)
    if updated.get("device_id"):
        await _sync_devices_to_gateway(request, [str(updated["device_id"])])
    return ApiResponse(data=updated)


@router.delete("/furniture/{furniture_id}", response_model=ApiResponse[dict[str, bool]])
async def delete_furniture(
    furniture_id: str,
    request: Request,
    repo: FurnitureRepository = Depends(_get_furniture_repo),
) -> ApiResponse[dict[str, bool]]:
    existing = repo.get_furniture(furniture_id)
    if existing is None:
        return ApiResponse(code=4040, message=f"未找到家具: {furniture_id}", data=None)
    dev_id = existing.get("device_id")
    deleted = repo.delete_furniture(furniture_id)
    if not deleted:
        return ApiResponse(code=4040, message=f"未找到家具: {furniture_id}", data=None)
    if dev_id:
        await _remove_devices_from_gateway(request, [str(dev_id)])
    return ApiResponse(data={"deleted": True})
