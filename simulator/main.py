"""M10 独立设备与环境模拟器服务入口（默认端口 8001，归属：组员 2）。

进程职责（完全独立于后端，可单独启动、单独崩溃，用于演示离线/超时/脏数据）：
    - M10.1 虚拟设备执行：按能力元数据校验并计算实时功率；
    - M10.2 环境物理演进：5 个房间温湿度照度 + 空调制冷制热步进；
    - M10.3 故障注入：离线(503) / 命令超时 / 传感器脏数据；
    - 上报链路：每 5s 主动推送设备状态与环境读数到后端 `/api/internal/*`。

启动方式（仓库根目录）：
    uvicorn simulator.main:app --port 8001
环境变量：
    BACKEND_BASE_URL          后端地址，默认 http://localhost:8000
    INTERNAL_API_TOKEN        与后端共享的内部令牌，默认 dev-internal-token
    SIM_REPORT_INTERVAL_SECONDS  上报周期，默认 5
    SIM_REPORT_ENABLED        置 0 可关闭周期上报（单测/离线调试用）
"""

from __future__ import annotations

import asyncio
import collections
import logging
import os
import time
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from simulator.device_catalog import DEVICES, DEVICE_TYPES, rated_power_of
from simulator.device_engine import VirtualDeviceEngine
from simulator.env_engine import EnvironmentEngine
from simulator.fault_injector import FaultInjector, FaultType
from simulator.reporter import DEFAULT_INTERVAL_SECONDS, BackendReporter

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("simulator")

#: 注入 timeout 故障时的阻塞时长，需大于 HttpSimulatorGateway 的 3s 超时
SIM_TIMEOUT_DELAY_SECONDS = 5.0
#: requestId 幂等缓存容量（R10：固定 500 条）
EXECUTION_CACHE_SIZE = 500


class ExecutionCache:
    """固定容量的 requestId → 执行结果缓存，实现指令幂等（重复 requestId 不重复执行）。"""

    def __init__(self, maxsize: int = EXECUTION_CACHE_SIZE) -> None:
        self._maxsize = maxsize
        self._data: collections.OrderedDict[str, dict[str, Any]] = collections.OrderedDict()
        self.hits = 0

    def get(self, key: str) -> dict[str, Any] | None:
        cached = self._data.get(key)
        if cached is None:
            return None
        self._data.move_to_end(key)
        self.hits += 1
        return dict(cached)

    def put(self, key: str, value: dict[str, Any]) -> None:
        self._data[key] = dict(value)
        self._data.move_to_end(key)
        while len(self._data) > self._maxsize:
            self._data.popitem(last=False)

    def clear(self) -> None:
        self._data.clear()

    def __len__(self) -> int:
        return len(self._data)


device_engine = VirtualDeviceEngine()
env_engine = EnvironmentEngine()
fault_injector = FaultInjector()
execution_cache = ExecutionCache()
device_rooms: dict[str, str] = {
    dev_id: str(meta["room_id"])
    for dev_id, meta in DEVICES.items()
    if meta.get("room_id")
}


def bootstrap_devices() -> int:
    """按设备目录注册全部演示设备（后端 devices 表与这里必须一致，否则上报会被 4040 拒收）。"""
    for device_id, meta in DEVICES.items():
        type_id = str(meta["type_id"])
        device_engine.register_device(
            device_id,
            rated_power_of(type_id),
            dict(meta.get("initial_state") or {}),
            type_id=type_id,
        )
    logger.info("已注册 %d 台虚拟设备（%d 种类型）", len(DEVICES), len(DEVICE_TYPES))
    return len(DEVICES)


def _build_reporter() -> BackendReporter:
    return BackendReporter(
        device_engine=device_engine,
        env_engine=env_engine,
        fault_injector=fault_injector,
        backend_base_url=os.getenv("BACKEND_BASE_URL", "http://localhost:8000"),
        token=os.getenv("INTERNAL_API_TOKEN", "dev-internal-token"),
        interval_seconds=float(os.getenv("SIM_REPORT_INTERVAL_SECONDS", DEFAULT_INTERVAL_SECONDS)),
        device_rooms=device_rooms,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    bootstrap_devices()
    reporter = _build_reporter()
    app.state.reporter = reporter
    if os.getenv("SIM_REPORT_ENABLED", "1") != "0":
        await reporter.start()
    else:
        logger.info("SIM_REPORT_ENABLED=0：跳过周期上报（仅保留执行与调参接口）")
    try:
        yield
    finally:
        await reporter.stop()
        logger.info("模拟器上报任务已停止")


app = FastAPI(title="Smart Home Device Simulator", version="2.0.0", lifespan=lifespan)


# --------------------------------------------------------------------------- 请求模型


class DeviceSyncItem(BaseModel):
    device_id: str = Field(min_length=1)
    type_id: str = Field(min_length=1)
    room_id: str | None = None
    rated_power_w: float | None = Field(default=None, ge=0.0)
    capabilities: list[dict[str, Any]] | dict[str, Any] | None = None
    state: dict[str, Any] = Field(default_factory=dict)


class DeviceSyncPayload(BaseModel):
    devices: list[DeviceSyncItem] = Field(default_factory=list)
    replace: bool = False


class RoomSyncPayload(BaseModel):
    room_ids: list[str] = Field(default_factory=list)


class ExecutePayload(BaseModel):
    deviceId: str | None = None
    capability: str
    value: Any
    requestId: str = ""


class FaultPayload(BaseModel):
    device_id: str
    fault_type: FaultType = "none"


class EnvOverridePayload(BaseModel):
    season: str | None = None
    outdoor_temp: float | None = Field(default=None, allow_inf_nan=False)
    room_id: str | None = None
    temp: float | None = Field(default=None, allow_inf_nan=False)
    humidity: float | None = Field(default=None, allow_inf_nan=False)
    illuminance: float | None = Field(default=None, allow_inf_nan=False)
    occupancy: bool | None = None
    rooms: dict[str, dict[str, Any]] | None = None


# --------------------------------------------------------------------------- M10.1 执行


@app.post("/sim/devices/{device_id}/execute")
async def execute_device_command(device_id: str, payload: ExecutePayload) -> dict[str, Any]:
    started = time.perf_counter()
    cache_key = f"{device_id}:{payload.requestId}" if payload.requestId else ""

    if cache_key:
        cached = execution_cache.get(cache_key)
        if cached is not None:
            logger.info("命中 requestId 幂等缓存：%s", cache_key)
            return {**cached, "deduplicated": True}

    if not device_engine.has_device(device_id):
        raise HTTPException(status_code=404, detail=f"模拟器未注册设备: {device_id}")

    fault = fault_injector.get_fault(device_id)
    if fault == "offline_503":
        raise HTTPException(status_code=503, detail=f"模拟故障：设备 {device_id} 离线")
    if fault == "timeout":
        await asyncio.sleep(SIM_TIMEOUT_DELAY_SECONDS)

    try:
        state = device_engine.apply_command(device_id, payload.capability, payload.value)
        accepted, error = True, None
    except (KeyError, ValueError) as exc:
        # 非法取值/不支持的能力属于"设备拒绝执行"，如实回给控制层，不冒充成功
        state = device_engine.get_state(device_id)
        accepted, error = False, str(exc)

    result: dict[str, Any] = {
        "requestId": payload.requestId,
        "accepted": accepted,
        "state": state,
        "latency_ms": int((time.perf_counter() - started) * 1000),
    }
    if error is not None:
        result["error"] = error

    if cache_key:
        execution_cache.put(cache_key, result)
    return result


@app.get("/sim/devices")
async def list_devices() -> dict[str, Any]:
    return {
        "devices": [
            {
                "device_id": device_id,
                "type_id": device_engine.get_type(device_id),
                "room_id": (DEVICES.get(device_id) or {}).get("room_id"),
                "rated_power_w": device_engine.rated_power(device_id),
                "state": device_engine.get_state(device_id),
                "fault": fault_injector.get_fault(device_id),
            }
            for device_id in device_engine.device_ids()
        ]
    }


@app.post("/sim/devices/sync")
async def sync_devices(payload: DeviceSyncPayload) -> dict[str, Any]:
    """幂等注册或同步动态新增/修改的智能设备及其能力元数据。"""
    synced: list[str] = []
    for item in payload.devices:
        device_engine.register_device(
            item.device_id,
            item.rated_power_w,
            item.state,
            type_id=item.type_id,
            capabilities=item.capabilities,
            preserve_existing=True,
        )
        if item.room_id:
            device_rooms[item.device_id] = item.room_id
        synced.append(item.device_id)
    removed: list[str] = []
    if payload.replace:
        synced_set = set(synced)
        for old_id in list(device_engine.device_ids()):
            if old_id not in synced_set:
                device_engine.unregister_device(old_id)
                device_rooms.pop(old_id, None)
                fault_injector.set_fault(old_id, "none")
                removed.append(old_id)
    logger.info(
        "模拟器已幂等同步 %d 台设备 (replace=%s, 移除 %d 台): %s",
        len(synced),
        payload.replace,
        len(removed),
        synced,
    )
    return {"synced": synced, "count": len(synced), "removed": removed}


@app.post("/sim/rooms/sync")
async def sync_rooms(payload: RoomSyncPayload) -> dict[str, Any]:
    """按后端当前活跃户型同步模拟环境引擎的房间列表。"""
    rooms = env_engine.sync_rooms(payload.room_ids)
    logger.info("模拟器已同步 %d 个环境房间: %s", len(rooms), rooms)
    return {"rooms": rooms, "count": len(rooms)}


@app.delete("/sim/devices/{device_id}")
async def unregister_device(device_id: str) -> dict[str, Any]:
    """幂等注销设备并清除其故障注入状态。"""
    removed = device_engine.unregister_device(device_id)
    fault_injector.set_fault(device_id, "none")
    device_rooms.pop(device_id, None)
    logger.info("模拟器注销设备 %s（原存在=%s）", device_id, removed)
    return {"device_id": device_id, "removed": removed}


@app.get("/sim/devices/{device_id}")
async def get_device(device_id: str) -> dict[str, Any]:
    if not device_engine.has_device(device_id):
        raise HTTPException(status_code=404, detail=f"模拟器未注册设备: {device_id}")
    return {
        "device_id": device_id,
        "type_id": device_engine.get_type(device_id),
        "state": device_engine.get_state(device_id),
        "fault": fault_injector.get_fault(device_id),
    }


# --------------------------------------------------------------------------- M10.3 故障注入


@app.post("/sim/faults")
async def set_fault(payload: FaultPayload) -> dict[str, Any]:
    if not device_engine.has_device(payload.device_id):
        raise HTTPException(status_code=404, detail=f"模拟器未注册设备: {payload.device_id}")
    fault_injector.set_fault(payload.device_id, payload.fault_type)
    logger.info("故障注入：%s → %s", payload.device_id, payload.fault_type)
    return {"device_id": payload.device_id, "fault_type": payload.fault_type}


@app.delete("/sim/faults")
async def clear_faults() -> dict[str, Any]:
    for device_id in list(DEVICES):
        fault_injector.set_fault(device_id, "none")
    logger.info("全部故障已清除")
    return {"cleared": True}


@app.get("/sim/faults")
async def list_faults() -> dict[str, Any]:
    active = {
        device_id: fault_injector.get_fault(device_id)
        for device_id in device_engine.device_ids()
        if fault_injector.get_fault(device_id) != "none"
    }
    return {"faults": active}


# --------------------------------------------------------------------------- M10.2 环境


@app.get("/sim/env/snapshot")
async def get_env_snapshot() -> dict[str, Any]:
    return env_engine.snapshot()


@app.post("/sim/env/override")
async def override_env(payload: EnvOverridePayload) -> dict[str, Any]:
    """答辩现场调参：切换季节/室外温度，或强制改写某个房间的温湿度照度。"""
    room_patch: dict[str, Any] | None = None
    if payload.rooms:
        room_patch = {"rooms": payload.rooms}
    elif payload.room_id:
        flat = {
            key: value
            for key, value in {
                "temp": payload.temp,
                "humidity": payload.humidity,
                "illuminance": payload.illuminance,
                "occupancy": payload.occupancy,
            }.items()
            if value is not None
        }
        room_patch = {"room_id": payload.room_id, **flat}

    snapshot = env_engine.override_env(
        season=payload.season, outdoor_temp=payload.outdoor_temp, room_patch=room_patch
    )
    logger.info(
        "环境调参：season=%s outdoor=%.1f room_patch=%s",
        snapshot["season"],
        snapshot["outdoor_temp"],
        room_patch,
    )
    return snapshot


# --------------------------------------------------------------------------- 运维


@app.get("/sim/health")
async def health() -> dict[str, Any]:
    reporter: BackendReporter | None = getattr(app.state, "reporter", None)
    return {
        "status": "ok",
        "devices": len(device_engine.device_ids()),
        "season": env_engine.season,
        "outdoor_temp": env_engine.outdoor_temp,
        "cache_size": len(execution_cache),
        "cache_hits": execution_cache.hits,
        "reporter_running": bool(
            reporter is not None and reporter._task is not None and not reporter._task.done()
        ),
    }
