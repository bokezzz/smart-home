"""M8 动态温控、M9 居家用电安全（防大功率并发过载与错峰）、M6 控制层与底座单元测试。"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi.testclient import TestClient

from backend.control.dispatcher import CommandDispatcher
from backend.control.gateway import DeviceGateway, DeviceOfflineError, DeviceTimeoutError, MockDeviceGateway
from backend.control.validator import CommandValidator
from backend.main import app
from backend.models.schemas import CapabilityMeta, DeviceCommandRequest, PowerSafetyConfig
from backend.storage.database import create_sqlite_connection, init_database
from backend.strategy.adaptive_engine import AdaptiveEngine
from backend.strategy.safety_guard import PowerSafetyGuard
from backend.strategy.thermal_policy import DynamicThermalPolicy


def test_summer_high_humidity_and_hysteresis() -> None:
    policy = DynamicThermalPolicy(hysteresis=1.0)
    d1 = policy.evaluate(season="summer", indoor_temp=31.0, outdoor_temp=34.0, humidity=75.0, currently_running=False)
    assert d1.should_run_ac is True
    assert d1.mode == "cool"
    assert d1.target_temp == 25
    assert "25℃" in d1.reasoning

    d2 = policy.evaluate(season="summer", indoor_temp=25.5, outdoor_temp=30.0, humidity=75.0, currently_running=False)
    assert d2.should_run_ac is False


def test_spring_prefers_ventilation() -> None:
    policy = DynamicThermalPolicy(hysteresis=1.0)
    d = policy.evaluate(season="spring", indoor_temp=23.0, outdoor_temp=22.0, humidity=55.0)
    assert d.should_run_ac is False
    assert d.mode == "ventilation_advice"
    assert "自然通风" in d.reasoning


def test_command_validator_rejects_out_of_range() -> None:
    validator = CommandValidator()
    caps = [CapabilityMeta(key="target_temp", label="目标温度", data_type="number", min=16, max=30, writable=True)]
    ok_valid, _ = validator.validate(caps, "target_temp", 26)
    ok_invalid, err = validator.validate(caps, "target_temp", 45)
    assert ok_valid is True
    assert ok_invalid is False
    assert err is not None


class _FailingGateway(DeviceGateway):
    def __init__(self, exc: Exception) -> None:
        self.exc = exc

    async def execute_command(self, cmd: DeviceCommandRequest) -> dict[str, Any]:
        raise self.exc


def test_dispatcher_error_status_and_room_manual_override() -> None:
    caps = [CapabilityMeta(key="target_temp", label="目标温度", data_type="number", min=16, max=30, writable=True)]
    cmd = DeviceCommandRequest(deviceId="dev-ac-01", capability="target_temp", value=26, requestId="req-1")
    adaptive = AdaptiveEngine(override_minutes=30)

    ok_dispatcher = CommandDispatcher(MockDeviceGateway(), CommandValidator(), retry_backoff_seconds=0.0)
    res_manual = asyncio.run(
        ok_dispatcher.dispatch(
            cmd,
            caps,
            source="manual",
            room_id="room-living",
            on_manual_control=adaptive.mark_manual_override,
        )
    )
    assert res_manual.status == "success"
    assert res_manual.manual_override_until is not None
    assert adaptive.is_overridden("room-living") is True

    adaptive.release_manual_override("room-living")
    res_scene = asyncio.run(
        ok_dispatcher.dispatch(
            cmd,
            caps,
            source="scene",
            room_id="room-living",
            on_manual_control=adaptive.mark_manual_override,
        )
    )
    assert res_scene.status == "success"
    assert res_scene.manual_override_until is None
    assert adaptive.is_overridden("room-living") is False

    off_dispatcher = CommandDispatcher(_FailingGateway(DeviceOfflineError("503")), CommandValidator(), max_retries=1, retry_backoff_seconds=0.0)
    assert asyncio.run(off_dispatcher.dispatch(cmd, caps)).status == "offline"

    to_dispatcher = CommandDispatcher(_FailingGateway(DeviceTimeoutError("timeout")), CommandValidator(), max_retries=1, retry_backoff_seconds=0.0)
    assert asyncio.run(to_dispatcher.dispatch(cmd, caps)).status == "timeout"


def test_power_safety_blocks_circuit_overload_and_concurrent_startup() -> None:
    guard = PowerSafetyGuard()
    cfg = PowerSafetyConfig(
        max_total_power_w=8000,
        high_power_threshold_w=1000,
        max_concurrent_high_power=2,
        stagger_interval_ms=3000,
        circuit_limits={"kitchen": 4000, "ac": 5000, "general": 3000},
    )
    running = [
        {"device_id": "d-cooker", "name": "厨房电磁炉", "circuit": "kitchen", "rated_power_w": 2200, "current_power_w": 2200, "is_high_power": True},
    ]
    oven = {"device_id": "d-oven", "name": "厨房电烤箱", "circuit": "kitchen", "rated_power_w": 2000, "current_power_w": 0, "is_high_power": True}

    # 1. 厨房回路超限（2200 + 2000 > 4000）应拦截
    res_circuit = guard.check_startup(oven, running, cfg)
    assert res_circuit.allowed is False
    assert "kitchen" in res_circuit.reason

    # 2. 跨回路但处于 3000ms 错峰冷却窗内应触发错峰保护
    t0 = datetime(2026, 12, 6, 12, 0, 0, tzinfo=timezone.utc)
    guard.record_high_power_start(now=t0)
    ac = {"device_id": "d-ac", "name": "客厅空调", "circuit": "ac", "rated_power_w": 1800, "current_power_w": 0, "is_high_power": True}
    res_stagger = guard.check_startup(ac, running, cfg, now=t0 + timedelta(milliseconds=800))
    assert res_stagger.allowed is False
    assert res_stagger.suggested_delay_ms == 2200

    # 3. 冷却窗过后应放行
    res_ok = guard.check_startup(ac, running, cfg, now=t0 + timedelta(milliseconds=3500))
    assert res_ok.allowed is True

    # 4. 并发大功率台数达到上限（2 台）时再开第 3 台大功率电器应拦截
    running_two = running + [{**ac, "current_power_w": 1800}]
    heater = {"device_id": "d-heater", "name": "浴室热水器", "circuit": "general", "rated_power_w": 2000, "current_power_w": 0, "is_high_power": True}
    res_limit = guard.check_startup(heater, running_two, cfg, now=t0 + timedelta(seconds=10))
    assert res_limit.allowed is False
    assert "并发上限" in res_limit.reason


def test_power_safety_scene_staggered_planning() -> None:
    guard = PowerSafetyGuard()
    cfg = PowerSafetyConfig(stagger_interval_ms=3000, high_power_threshold_w=1000)
    devices_by_id = {
        "d-light": {"device_id": "d-light", "rated_power_w": 30, "is_high_power": False},
        "d-ac": {"device_id": "d-ac", "rated_power_w": 1800, "is_high_power": True},
        "d-heater": {"device_id": "d-heater", "rated_power_w": 2200, "is_high_power": True},
    }
    actions = [
        {"deviceId": "d-light", "capability": "power", "value": True, "delay_ms": 0},
        {"deviceId": "d-ac", "capability": "power", "value": True, "delay_ms": 0},
        {"deviceId": "d-heater", "capability": "power", "value": True, "delay_ms": 0},
    ]
    planned = guard.plan_staggered_actions(actions, devices_by_id, cfg)
    assert planned[0]["delay_ms"] == 0
    assert planned[1]["delay_ms"] == 0
    assert planned[2]["delay_ms"] == 3000


def test_sqlite_cascade_and_power_schema() -> None:
    conn = create_sqlite_connection("sqlite:///:memory:")
    init_database(conn)
    conn.execute("INSERT INTO floorplans VALUES ('fp-1', '测试户型', '{}', '2026-12-06T00:00:00Z')")
    conn.execute("INSERT INTO rooms VALUES ('r-1', 'fp-1', 'floor-1', '厨房', 12.0, '[]')")
    conn.execute("INSERT INTO furniture_types VALUES ('oven', '电烤箱', 'appliance', 1, 2000, 1, 3, '{}', '', '', '[]')")
    conn.execute("INSERT INTO furniture VALUES ('f-1', 'oven', 'r-1', '厨房电烤箱', 1, 2, 0, 0, '{}')")
    conn.execute("INSERT INTO devices VALUES ('d-1', 'f-1', 'r-1', 'oven', '厨房电烤箱', 'kitchen', 1, 2000, '{}', NULL, '2026-12-06T00:00:00Z')")
    conn.execute("INSERT INTO device_state_logs (device_id, power_w, state_json, source, created_at) VALUES ('d-1', 2000, '{}', 'manual', '2026-12-06T00:00:00Z')")
    conn.commit()

    conn.execute("DELETE FROM furniture WHERE furniture_id = 'f-1'")
    conn.commit()
    assert conn.execute("SELECT COUNT(*) FROM devices WHERE device_id = 'd-1'").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM device_state_logs WHERE device_id = 'd-1'").fetchone()[0] == 0
    conn.close()


def test_fastapi_lifespan_assembly(monkeypatch: Any) -> None:
    from backend.config import settings

    monkeypatch.setattr(settings, "database_url", "sqlite:///:memory:")
    with TestClient(app) as client:
        resp = client.get("/api/health")
        assert resp.status_code == 200
        assert resp.json()["code"] == 0
        assert hasattr(app.state, "dispatcher")
        assert hasattr(app.state, "adaptive_engine")
        assert hasattr(app.state, "heartbeat_monitor")
        assert hasattr(app.state, "power_safety_guard")
