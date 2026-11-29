"""M8.1 动态温控策略、M6 控制层异常/接管与 P0 架构底座单元测试。"""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi.testclient import TestClient

from backend.control.dispatcher import CommandDispatcher
from backend.control.gateway import DeviceGateway, DeviceOfflineError, DeviceTimeoutError, MockDeviceGateway
from backend.control.validator import CommandValidator
from backend.main import app
from backend.models.schemas import CapabilityMeta, DeviceCommandRequest
from backend.storage.database import create_sqlite_connection, init_database
from backend.strategy.adaptive_engine import AdaptiveEngine
from backend.strategy.thermal_policy import DynamicThermalPolicy


def test_summer_high_humidity_and_hysteresis() -> None:
    policy = DynamicThermalPolicy(hysteresis=1.0)
    # 夏季高湿 75%，目标温度应动态降至 25℃；室温 31℃ >= 26℃ 应开启制冷
    d1 = policy.evaluate(season="summer", indoor_temp=31.0, outdoor_temp=34.0, humidity=75.0, currently_running=False)
    assert d1.should_run_ac is True
    assert d1.mode == "cool"
    assert d1.target_temp == 25
    assert "25℃" in d1.reasoning

    # 滞回保护：未运行时室温 25.5℃ 未达 26℃ 启动阈值，不启机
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

    # 1. 手动控制应触发房间级接管并返回截止时间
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

    # 2. 场景/自适应来源不应误触发手动接管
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

    # 3. 离线与超时异常准确映射到 offline / timeout
    off_dispatcher = CommandDispatcher(_FailingGateway(DeviceOfflineError("503")), CommandValidator(), max_retries=1, retry_backoff_seconds=0.0)
    res_off = asyncio.run(off_dispatcher.dispatch(cmd, caps))
    assert res_off.status == "offline"

    to_dispatcher = CommandDispatcher(_FailingGateway(DeviceTimeoutError("timeout")), CommandValidator(), max_retries=1, retry_backoff_seconds=0.0)
    res_to = asyncio.run(to_dispatcher.dispatch(cmd, caps))
    assert res_to.status == "timeout"


def test_sqlite_cascade_and_indexes() -> None:
    conn = create_sqlite_connection("sqlite:///:memory:")
    init_database(conn)
    conn.execute("INSERT INTO floorplans VALUES ('fp-1', '测试户型', '{}', '2026-11-29T00:00:00Z')")
    conn.execute("INSERT INTO rooms VALUES ('r-1', 'fp-1', 'floor-1', '客厅', 30.0, 1, '[]')")
    conn.execute("INSERT INTO furniture_types VALUES ('ac', '空调', 'appliance', 1, '{}', '', '', '[]')")
    conn.execute("INSERT INTO furniture VALUES ('f-1', 'ac', 'r-1', '客厅空调', 1, 2, 0, 0, '{}')")
    conn.execute("INSERT INTO devices VALUES ('d-1', 'f-1', 'r-1', 'ac', '客厅空调', 1, '{}', NULL, '2026-11-29T00:00:00Z')")
    conn.execute("INSERT INTO device_state_logs (device_id, state_json, source, created_at) VALUES ('d-1', '{}', 'manual', '2026-11-29T00:00:00Z')")
    conn.commit()

    # 删除家具应级联删除关联设备与状态日志，不报外键错误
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
        assert hasattr(app.state, "safety_guard")
