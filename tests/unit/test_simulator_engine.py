"""M10 模拟器引擎与上报链路测试（归属：组员 2）。

覆盖：
    1. 功率模型：电磁炉 7 档 = 2200W（厨房过载演示前提）、灯按亮度折算、关机归零；
    2. 能力校验：不支持的能力、越界取值、错误类型一律抛 ValueError（由控制层翻译为 failed）；
    3. 传感器只读：只允许 `update_reading` 回填，不接受控制指令；
    4. 环境物理演进：空调制冷时室温按 0.4℃/周期向目标温度逼近且不过冲；
    5. requestId 幂等缓存固定容量 500、LRU 淘汰；
    6. 上报链路：携带令牌、覆盖 5 个房间与全部设备，dirty_sensor 注入 temp=999，offline_503 上报 online=False。
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx
import pytest

from simulator.device_catalog import DEVICES, rated_power_of
from simulator.device_engine import VirtualDeviceEngine
from simulator.env_engine import EnvironmentEngine
from simulator.fault_injector import FaultInjector
from simulator.main import ExecutionCache
from simulator.reporter import BackendReporter


def build_engine() -> VirtualDeviceEngine:
    engine = VirtualDeviceEngine()
    for device_id, meta in DEVICES.items():
        type_id = str(meta["type_id"])
        engine.register_device(
            device_id, rated_power_of(type_id), dict(meta["initial_state"]), type_id=type_id
        )
    return engine


# ---------------------------------------------------------------- 功率模型


def test_cooker_heat_level_power_model() -> None:
    engine = VirtualDeviceEngine()
    engine.register_device("cooker", 2200.0, {"power": True, "heat_level": 7}, type_id="induction_cooker")
    assert engine.get_state("cooker")["power_w"] == pytest.approx(2200.0)

    assert engine.apply_command("cooker", "heat_level", 3)["power_w"] == pytest.approx(1100.0)
    assert engine.apply_command("cooker", "heat_level", 6)["power_w"] == pytest.approx(1650.0)
    assert engine.apply_command("cooker", "heat_level", 9)["power_w"] == pytest.approx(2200.0)
    assert engine.apply_command("cooker", "power", False)["power_w"] == 0.0


def test_light_brightness_and_heater_level_models() -> None:
    engine = VirtualDeviceEngine()
    engine.register_device("light", 36.0, {"power": True, "brightness": 50}, type_id="light_ceiling")
    assert engine.get_state("light")["power_w"] == pytest.approx(18.0)
    assert engine.apply_command("light", "brightness", 100)["power_w"] == pytest.approx(36.0)

    engine.register_device("radiator", 1500.0, {"power": True, "level": "low"}, type_id="space_heater")
    assert engine.get_state("radiator")["power_w"] == pytest.approx(900.0)
    assert engine.apply_command("radiator", "level", "high")["power_w"] == pytest.approx(1500.0)


def test_seed_devices_power_snapshot() -> None:
    engine = build_engine()
    # 种子数据：厨房电磁炉开机 7 档 2200W，其余大功率设备关机
    assert engine.get_state("dev-cooker-1")["power_w"] == pytest.approx(2200.0)
    assert engine.get_state("dev-oven-1")["power_w"] == 0.0
    assert engine.get_state("dev-ac-living")["power_w"] == 0.0
    # 客厅灯开机 brightness=80 → 28.8W
    assert engine.get_state("dev-light-living")["power_w"] == pytest.approx(28.8)


# ---------------------------------------------------------------- 能力校验


def test_unsupported_capability_raises() -> None:
    engine = build_engine()
    with pytest.raises(ValueError, match="不支持能力"):
        engine.apply_command("dev-cooker-1", "bake_temp", 180)


def test_out_of_range_value_raises() -> None:
    engine = build_engine()
    with pytest.raises(ValueError, match="超出允许范围"):
        engine.apply_command("dev-cooker-1", "heat_level", 12)
    with pytest.raises(ValueError, match="超出允许范围"):
        engine.apply_command("dev-ac-living", "target_temp", 35)


def test_wrong_value_type_raises() -> None:
    engine = build_engine()
    with pytest.raises(ValueError, match="需要布尔值"):
        engine.apply_command("dev-cooker-1", "power", "on")
    with pytest.raises(ValueError, match="需要数值"):
        engine.apply_command("dev-cooker-1", "heat_level", "high")
    with pytest.raises(ValueError, match="不在允许集合"):
        engine.apply_command("dev-ac-living", "mode", "turbo")


def test_sensor_is_read_only() -> None:
    engine = build_engine()
    with pytest.raises(ValueError, match="只读传感器"):
        engine.apply_command("dev-sensor-living", "temp", 20.0)
    state = engine.update_reading("dev-sensor-living", {"temp": 25.0, "humidity": 50.0})
    assert state["temp"] == pytest.approx(25.0)
    assert state["power_w"] == pytest.approx(2.0)


def test_unknown_device_raises_key_error() -> None:
    engine = build_engine()
    with pytest.raises(KeyError):
        engine.apply_command("dev-ghost", "power", True)


# ---------------------------------------------------------------- 环境演进


def test_ac_cooling_steps_toward_target_without_overshoot() -> None:
    env = EnvironmentEngine()
    env.set_room("room-living", temp=30.0)
    for _ in range(20):
        env.tick(running_acs=[{"room_id": "room-living", "mode": "cool", "target_temp": 26}])
    assert env.room_reading("room-living")["temp"] == pytest.approx(26.0)


def test_room_drifts_toward_outdoor_without_ac() -> None:
    env = EnvironmentEngine()
    env.override_env(outdoor_temp=40.0)
    env.set_room("room-study", temp=30.0)
    env.tick(running_acs=[])
    assert env.room_reading("room-study")["temp"] > 30.0


def test_env_override_supports_flat_and_multi_room() -> None:
    env = EnvironmentEngine()
    env.override_env(season="winter", outdoor_temp=2.0, room_patch={"room_id": "room-living", "temp": 18.0})
    assert env.season == "winter"
    assert env.room_reading("room-living")["temp"] == pytest.approx(18.0)

    env.override_env(room_patch={"rooms": {"room-bath": {"temp": 22.0}, "room-kitchen": {"humidity": 40.0}}})
    assert env.room_reading("room-bath")["temp"] == pytest.approx(22.0)
    assert env.room_reading("room-kitchen")["humidity"] == pytest.approx(40.0)


def test_snapshot_covers_five_rooms() -> None:
    snapshot = EnvironmentEngine().snapshot()
    assert len(snapshot["rooms"]) == 5
    assert {room["room_id"] for room in snapshot["rooms"]} == {
        "room-living",
        "room-kitchen",
        "room-bath",
        "room-master",
        "room-study",
    }
    assert snapshot["season"] == "summer"


# ---------------------------------------------------------------- requestId 幂等


def test_execution_cache_is_bounded_lru() -> None:
    cache = ExecutionCache(maxsize=5)
    for index in range(7):
        cache.put(f"k{index}", {"index": index})
    assert len(cache) == 5
    assert cache.get("k0") is None
    assert cache.get("k1") is None
    assert cache.get("k6") == {"index": 6}
    assert cache.hits == 1


# ---------------------------------------------------------------- 上报链路


class _Recorder:
    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []

    @property
    def handler(self) -> Any:
        def handle(request: httpx.Request) -> httpx.Response:
            self.requests.append(request)
            return httpx.Response(200, json={"code": 0, "message": "ok", "data": {}})

        return handle

    def bodies(self) -> dict[str, Any]:
        return {request.url.path: json.loads(request.content) for request in self.requests}


def _run_push_once(
    reporter: BackendReporter, client: httpx.AsyncClient
) -> dict[str, Any]:
    async def main() -> dict[str, Any]:
        try:
            return await reporter.push_once()
        finally:
            await client.aclose()

    return asyncio.run(main())


def test_reporter_pushes_env_and_all_devices_with_token() -> None:
    recorder = _Recorder()
    client = httpx.AsyncClient(transport=httpx.MockTransport(recorder.handler))
    engine = build_engine()
    reporter = BackendReporter(
        device_engine=engine,
        env_engine=EnvironmentEngine(),
        fault_injector=FaultInjector(),
        backend_base_url="http://backend.test",
        token="test-token",
        interval_seconds=0.01,
        client=client,
    )

    stats = _run_push_once(reporter, client)
    assert stats["devices"] == len(DEVICES) == 10

    bodies = recorder.bodies()
    env_body = bodies["/api/internal/env/report"]
    assert env_body["season"] == "summer"
    assert len(env_body["rooms"]) == 5

    cooker = bodies["/api/internal/devices/dev-cooker-1/report"]
    assert cooker["current_power_w"] == pytest.approx(2200.0)
    assert cooker["state"]["heat_level"] == 7
    assert cooker["source"] == "simulator"

    for request in recorder.requests:
        assert request.headers["X-Internal-Token"] == "test-token"


def test_reporter_injects_dirty_sensor_reading() -> None:
    recorder = _Recorder()
    client = httpx.AsyncClient(transport=httpx.MockTransport(recorder.handler))
    faults = FaultInjector()
    faults.set_fault("dev-sensor-living", "dirty_sensor")
    reporter = BackendReporter(
        device_engine=build_engine(),
        env_engine=EnvironmentEngine(),
        fault_injector=faults,
        backend_base_url="http://backend.test",
        token="test-token",
        client=client,
    )

    _run_push_once(reporter, client)
    env_body = recorder.bodies()["/api/internal/env/report"]
    assert all(room["temp"] == pytest.approx(999.0) for room in env_body["rooms"])


def test_reporter_marks_offline_device() -> None:
    recorder = _Recorder()
    client = httpx.AsyncClient(transport=httpx.MockTransport(recorder.handler))
    faults = FaultInjector()
    faults.set_fault("dev-ac-living", "offline_503")
    reporter = BackendReporter(
        device_engine=build_engine(),
        env_engine=EnvironmentEngine(),
        fault_injector=faults,
        backend_base_url="http://backend.test",
        token="test-token",
        client=client,
    )

    _run_push_once(reporter, client)
    bodies = recorder.bodies()
    assert bodies["/api/internal/devices/dev-ac-living/report"]["online"] is False
    assert bodies["/api/internal/devices/dev-oven-1/report"]["online"] is True
