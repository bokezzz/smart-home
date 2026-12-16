"""M10 上报链路：模拟器 → 后端内部接口（归属：组员 2，对接 M7.1）。

每 `interval_seconds`（默认 5s，见 `docs/02-需求规格说明书.md` §4.1.1）执行一轮：

    1. 物理演进：空调制冷/制热时让室温向目标温度步进 0.4℃；
    2. `POST /api/internal/env/report`      推送 5 个房间的环境读数；
    3. `POST /api/internal/devices/{id}/report` 逐台推送设备状态、实时功率与在线心跳。

设计要点：
    - 全部请求携带 `X-Internal-Token`（后端 `internal_routes.verify_internal_token` 校验）；
    - 后端未启动时只记一次 warning，不刷屏、不影响模拟器自身可用；
    - `httpx` 客户端可注入，便于单元测试用 `MockTransport` 断言上报内容。
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from typing import Any

import httpx

from simulator.device_catalog import DEVICES
from simulator.device_engine import VirtualDeviceEngine
from simulator.env_engine import EnvironmentEngine
from simulator.fault_injector import FaultInjector

logger = logging.getLogger(__name__)

INTERNAL_TOKEN_HEADER = "X-Internal-Token"
DEFAULT_INTERVAL_SECONDS = 5.0
#: 注入的越界脏数据：室内温度合理区间是 −20~60℃（02 文档 §4.1.1），999℃ 必然被拦截
DIRTY_TEMP = 999.0


class BackendReporter:
    """把模拟器的设备状态与环境读数周期推送到后端。"""

    def __init__(
        self,
        *,
        device_engine: VirtualDeviceEngine,
        env_engine: EnvironmentEngine,
        fault_injector: FaultInjector,
        backend_base_url: str,
        token: str,
        interval_seconds: float = DEFAULT_INTERVAL_SECONDS,
        client: httpx.AsyncClient | None = None,
        device_rooms: dict[str, str] | None = None,
    ) -> None:
        self._device_engine = device_engine
        self._env_engine = env_engine
        self._faults = fault_injector
        self._device_rooms = device_rooms if device_rooms is not None else {}
        self._base_url = backend_base_url.rstrip("/")
        self._token = token
        self._interval = float(interval_seconds)
        self._client = client or httpx.AsyncClient(timeout=httpx.Timeout(2.0))
        self._owns_client = client is None
        self._task: asyncio.Task[None] | None = None
        self._warned_unreachable = False

    def _active_devices(self) -> dict[str, dict[str, Any]]:
        """动态读取模拟器当前活跃设备，覆盖运行时 sync 新增设备并自动排除已注销设备。"""
        active: dict[str, dict[str, Any]] = {}
        for device_id in self._device_engine.device_ids():
            meta = dict(DEVICES.get(device_id, {}))
            if not meta.get("type_id"):
                meta["type_id"] = self._device_engine.get_type(device_id)
            if device_id in self._device_rooms:
                meta["room_id"] = self._device_rooms[device_id]
            active[device_id] = meta
        return active

    # ---------------------------------------------------------------- 生命周期

    async def start(self) -> None:
        if self._task is not None and not self._task.done():
            return
        self._task = asyncio.create_task(self._loop(), name="simulator-reporter")
        logger.info(
            "上报任务已启动：每 %.1fs 推送 %d 台设备环境与状态 → %s",
            self._interval,
            len(self._active_devices()),
            self._base_url,
        )

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None
        await self.close()

    async def close(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    # ---------------------------------------------------------------- 单轮推送

    async def push_once(self) -> dict[str, Any]:
        """执行一轮完整上报（测试直接调用此方法，不必等 5 秒）。"""
        self._advance_physics()
        env_ok = await self._push_env()
        device_total, device_ok = await self._push_devices()
        return {"env": env_ok, "devices": device_ok, "device_total": device_total}

    def _advance_physics(self) -> None:
        running_acs: list[dict[str, Any]] = []
        for device_id, meta in self._active_devices().items():
            if meta.get("type_id") != "ac_wall":
                continue
            state = self._device_engine.get_state(device_id)
            if state.get("power") is True and state.get("mode") in ("cool", "heat"):
                running_acs.append(
                    {
                        "room_id": meta.get("room_id"),
                        "mode": state["mode"],
                        "target_temp": state.get("target_temp"),
                    }
                )
        self._env_engine.tick(running_acs=running_acs)

    def _dirty_sensor_active(self) -> bool:
        return any(self._faults.get_fault(device_id) == "dirty_sensor" for device_id in self._active_devices())

    async def _push_env(self) -> bool:
        snapshot = self._env_engine.snapshot()
        if self._dirty_sensor_active():
            # 传感器总线级脏数据：整批读数被污染，用于验证后端 M7.1 清洗拦截（R09 第 ③ 项）
            for room in snapshot["rooms"]:
                room["temp"] = DIRTY_TEMP

        body = {
            "season": snapshot["season"],
            "outdoor_temp": snapshot["outdoor_temp"],
            "rooms": [
                {
                    "room_id": room["room_id"],
                    "temp": room.get("temp"),
                    "humidity": room.get("humidity"),
                    "illuminance": room.get("illuminance"),
                    "occupancy": room.get("occupancy"),
                    "sensor_online": True,
                }
                for room in snapshot["rooms"]
            ],
        }
        result = await self._post("/api/internal/env/report", body)
        return result is not None

    async def _push_devices(self) -> tuple[int, int]:
        dirty = self._dirty_sensor_active()
        total = 0
        ok = 0
        for device_id, meta in self._active_devices().items():
            state = self._device_engine.get_state(device_id)
            if not state:
                continue
            total += 1

            if meta.get("type_id") == "env_sensor" and not dirty:
                reading = self._env_engine.room_reading(str(meta.get("room_id") or ""))
                if reading is not None:
                    patch = {
                        key: reading[key]
                        for key in ("temp", "humidity", "illuminance", "occupancy")
                        if key in reading
                    }
                    state = self._device_engine.update_reading(device_id, patch)

            body = {
                "state": state,
                "online": self._faults.get_fault(device_id) != "offline_503",
                "current_power_w": float(state.get("power_w") or 0.0),
                "source": "simulator",
            }
            result = await self._post(f"/api/internal/devices/{device_id}/report", body)
            if result is not None:
                ok += 1
        return total, ok

    # ---------------------------------------------------------------- 内部

    async def _loop(self) -> None:
        while True:
            await asyncio.sleep(self._interval)
            try:
                await self.push_once()
            except asyncio.CancelledError:
                raise
            except Exception:  # 单轮失败不能杀死上报任务
                logger.exception("模拟器上报任务异常，将在下一个周期重试")

    async def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any] | None:
        url = f"{self._base_url}{path}"
        try:
            response = await self._client.post(
                url, json=body, headers={INTERNAL_TOKEN_HEADER: self._token}
            )
        except httpx.HTTPError as exc:
            if not self._warned_unreachable:
                self._warned_unreachable = True
                logger.warning("后端暂不可达（%s），上报将在下一周期重试：%s", url, exc)
            else:
                logger.debug("后端仍不可达：%s", exc)
            return None

        self._warned_unreachable = False
        if response.status_code >= 400:
            logger.warning(
                "上报被拒绝 %s → HTTP %s: %s", path, response.status_code, response.text[:200]
            )
            return None

        try:
            payload = response.json()
        except ValueError:
            return {}
        code = payload.get("code") if isinstance(payload, dict) else None
        if code not in (None, 0):
            logger.warning(
                "后端拒收上报 %s → code=%s message=%s",
                path,
                code,
                payload.get("message") if isinstance(payload, dict) else "",
            )
        return payload if isinstance(payload, dict) else {}
