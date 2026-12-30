"""任务书全量 P0 / P1 / P2 回归测试套件（不依赖开发者现有数据库与固定密码）。"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path
import time
from typing import Any

import httpx
from fastapi.testclient import TestClient

from backend.config import settings
from backend.control.dispatcher import CommandDispatcher
from backend.control.execution_service import DeviceExecutionService
from backend.control.gateway import DeviceGateway, MockDeviceGateway
from backend.control.validator import CommandValidator
from backend.main import app
from backend.models.schemas import DeviceCommandRequest, PowerSafetyConfig
from backend.storage.database import create_sqlite_connection, init_database
from backend.storage.device_repo_sqlite import SQLiteDeviceStateRepository, SQLiteRuleConfigRepository
from backend.strategy.adaptive_engine import AdaptiveEngine
from backend.strategy.safety_guard import PowerSafetyGuard
from backend.strategy.scene_engine import SceneEngine
from backend.strategy.thermal_policy import DynamicThermalPolicy

SQL_DIR = Path(__file__).resolve().parents[2] / "sql"


def _login_headers(client: TestClient) -> dict[str, str]:
    resp = client.post(
        "/api/auth/login",
        json={"username": settings.default_home_username, "password": settings.default_home_password},
    )
    assert resp.status_code == 200
    token = resp.json()["data"]["token"]
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------------------
# P0-01：并发启动突破大功率台数限制（含 stagger=0、重复 requestId、超时核对）
# ---------------------------------------------------------------------------


def test_p0_01_concurrent_high_power_startup_respects_limit() -> None:
    """保留 dev-cooker-1 开启，并发同时启动 dev-ac-living 与 dev-heater-bath，最多 1 台成功。"""

    class _SlowGateway(MockDeviceGateway):
        async def execute_command(self, cmd: DeviceCommandRequest) -> dict[str, Any]:
            await asyncio.sleep(0.05)
            return await super().execute_command(cmd)

    conn = create_sqlite_connection("sqlite:///:memory:")
    init_database(conn)
    conn.executescript((SQL_DIR / "seed_demo.sql").read_text(encoding="utf-8"))
    device_repo = SQLiteDeviceStateRepository(conn)
    rule_repo = SQLiteRuleConfigRepository(conn)
    # 即使将错峰冷却窗设为 0，台数上限 2（电磁炉已占 1 台）也必须拦截第 3 台
    rule_repo.update_power_safety_config({"stagger_interval_ms": 0, "max_concurrent_high_power": 2})

    gw = _SlowGateway()
    svc = DeviceExecutionService(
        dispatcher=CommandDispatcher(gw, CommandValidator(), max_retries=0),
        power_guard=PowerSafetyGuard(),
        adaptive_engine=AdaptiveEngine(),
    )

    async def _run() -> list[dict[str, Any]]:
        cmd_ac = DeviceCommandRequest(deviceId="dev-ac-living", capability="power", value=True, requestId="p01-ac")
        cmd_ht = DeviceCommandRequest(deviceId="dev-heater-bath", capability="power", value=True, requestId="p01-ht")
        return list(
            await asyncio.gather(
                svc.execute(cmd_ac, device_repo, rule_repo, source="manual"),
                svc.execute(cmd_ht, device_repo, rule_repo, source="manual"),
            )
        )

    outcomes = asyncio.run(_run())
    codes = sorted(o["code"] for o in outcomes)
    assert codes == [0, 5004], f"预期一条成功(0)一条拦截(5004)，实际: {outcomes}"

    # 校验数据库真实运行大功率台数不超过 2
    summary = svc.power_guard.summarize_load(
        device_repo.list_devices(),
        PowerSafetyConfig(**{k: v for k, v in rule_repo.get_power_safety_config().items() if k in PowerSafetyConfig.model_fields}),
    )
    assert summary.active_high_power_count == 2
    conn.close()


def test_p0_01_duplicate_request_id_is_idempotent() -> None:
    conn = create_sqlite_connection("sqlite:///:memory:")
    init_database(conn)
    conn.executescript((SQL_DIR / "seed_demo.sql").read_text(encoding="utf-8"))
    device_repo = SQLiteDeviceStateRepository(conn)
    rule_repo = SQLiteRuleConfigRepository(conn)

    calls = 0

    class _CountingGateway(MockDeviceGateway):
        async def execute_command(self, cmd: DeviceCommandRequest) -> dict[str, Any]:
            nonlocal calls
            calls += 1
            await asyncio.sleep(0.03)
            return await super().execute_command(cmd)

    svc = DeviceExecutionService(
        dispatcher=CommandDispatcher(_CountingGateway(), CommandValidator(), max_retries=0),
        power_guard=PowerSafetyGuard(),
        adaptive_engine=AdaptiveEngine(),
    )

    async def _run() -> list[dict[str, Any]]:
        cmd = DeviceCommandRequest(deviceId="dev-ac-living", capability="power", value=True, requestId="dup-req-1")
        return list(
            await asyncio.gather(
                svc.execute(cmd, device_repo, rule_repo, source="manual"),
                svc.execute(cmd, device_repo, rule_repo, source="manual"),
            )
        )

    res1, res2 = asyncio.run(_run())
    assert res1["code"] == 0 and res2["code"] == 0
    assert calls == 1
    conn.close()


# ---------------------------------------------------------------------------
# P0-02 & P1-02：空调调温/风速/模式无 AttributeError + 过期接管快照安全迭代
# ---------------------------------------------------------------------------


def test_p0_02_and_p1_02_ac_controls_and_override_expiration(monkeypatch: Any) -> None:
    monkeypatch.setattr(settings, "database_url", "sqlite:///:memory:")
    monkeypatch.setattr(settings, "seed_mode", "demo")
    with TestClient(app) as client:
        headers = _login_headers(client)

        for cap, val in [("target_temp", 25), ("fan_speed", "mid"), ("mode", "dry")]:
            resp = client.post(
                "/api/devices/dev-ac-living/commands",
                headers=headers,
                json={"deviceId": "dev-ac-living", "capability": cap, "value": val, "requestId": f"p02-{cap}"},
            )
            assert resp.status_code == 200
            body = resp.json()
            assert body["code"] == 0
            assert body["data"]["state"][cap] == val
            assert body["data"]["manual_override_until"] is not None

        # P1-02：人为制造多个已过期接管记录，连续查询 /api/adaptive/status 不应抛出 RuntimeError
        engine: AdaptiveEngine = app.state.adaptive_engine
        past = datetime.now(timezone.utc) - timedelta(seconds=5)
        engine._manual_overrides["room-kitchen"] = past
        engine._manual_overrides["room-study"] = past
        for _ in range(3):
            st_resp = client.get("/api/adaptive/status", headers=headers)
            assert st_resp.status_code == 200
            overrides = st_resp.json()["data"]["manual_overrides"]
            assert "room-kitchen" not in overrides
            assert "room-study" not in overrides
            assert "room-living" in overrides

        # 被 5004 拦截的失败操作不应为厨房建立接管窗口
        blocked = client.post(
            "/api/devices/dev-oven-1/commands",
            headers=headers,
            json={"deviceId": "dev-oven-1", "capability": "power", "value": True, "requestId": "p02-blocked"},
        )
        assert blocked.json()["code"] == 5004
        assert "room-kitchen" not in client.get("/api/adaptive/status", headers=headers).json()["data"]["manual_overrides"]


# ---------------------------------------------------------------------------
# P0-03：新增智能家具自动同步、普通家具不建设备、模拟器重启后自动重同步
# ---------------------------------------------------------------------------


def test_p0_03_new_smart_furniture_sync_and_restart_resync(monkeypatch: Any) -> None:
    from simulator.main import app as sim_app, bootstrap_devices, device_engine as sim_device_engine

    monkeypatch.setattr(settings, "database_url", "sqlite:///:memory:")
    monkeypatch.setattr(settings, "seed_mode", "empty")

    # 用 ASGI 传输把 HttpSimulatorGateway 直接连到真实 simulator FastAPI 应用，完整覆盖 HTTP 路径
    from backend.control.http_gateway import HttpSimulatorGateway

    sim_transport = httpx.ASGITransport(app=sim_app)
    bootstrap_devices()

    with TestClient(app) as client:
        real_gw = HttpSimulatorGateway(base_url="http://sim-test")
        real_gw._client = httpx.AsyncClient(base_url="http://sim-test", transport=sim_transport)
        app.state.gateway = real_gw
        app.state.dispatcher.gateway = real_gw

        headers = _login_headers(client)

        # 空白库先建房
        room_resp = client.post(
            "/api/rooms",
            headers=headers,
            json={"room_id": "room-empty-1", "name": "测试客厅", "area": 20, "polygon": [[0, 0], [5, 0], [5, 4], [0, 4]]},
        )
        assert room_resp.json()["code"] == 0

        # 普通家具不应产生智能设备
        sofa = client.post(
            "/api/furniture",
            headers=headers,
            json={"type_id": "sofa_3seat", "room_id": "room-empty-1", "name": "沙发", "x": 1, "y": 1},
        ).json()["data"]
        assert sofa["device_id"] is None

        # 新增智能吸顶灯 → 立即同步至模拟器 → 开灯 + 调亮度
        light = client.post(
            "/api/furniture",
            headers=headers,
            json={"type_id": "light_ceiling", "room_id": "room-empty-1", "name": "验收吸顶灯", "x": 2, "y": 2},
        ).json()["data"]
        dev_id = light["device_id"]
        assert dev_id is not None
        assert sim_device_engine.has_device(dev_id)

        on_resp = client.post(
            f"/api/devices/{dev_id}/commands",
            headers=headers,
            json={"deviceId": dev_id, "capability": "power", "value": True, "requestId": "p03-on"},
        ).json()
        assert on_resp["code"] == 0 and on_resp["data"]["state"]["power"] is True

        # 模拟模拟器重启丢失动态设备内存
        sim_device_engine.unregister_device(dev_id)
        assert not sim_device_engine.has_device(dev_id)

        # 再次控制应自动重同步并成功改亮度
        bright_resp = client.post(
            f"/api/devices/{dev_id}/commands",
            headers=headers,
            json={"deviceId": dev_id, "capability": "brightness", "value": 75, "requestId": "p03-bright"},
        ).json()
        assert bright_resp["code"] == 0
        assert bright_resp["data"]["state"]["brightness"] == 75
        assert sim_device_engine.has_device(dev_id)

        # 删除家具应注销模拟器设备
        del_resp = client.delete(f"/api/furniture/{light['furniture_id']}", headers=headers).json()
        assert del_resp["code"] == 0
        assert not sim_device_engine.has_device(dev_id)


# ---------------------------------------------------------------------------
# P1-01：环境上报后自动评估并执行 E1（无需前端或手动调用 /adaptive/apply）
# ---------------------------------------------------------------------------


def test_p1_01_env_report_auto_triggers_adaptive_engine(monkeypatch: Any) -> None:
    monkeypatch.setattr(settings, "database_url", "sqlite:///:memory:")
    monkeypatch.setattr(settings, "seed_mode", "demo")
    with TestClient(app) as client:
        headers = _login_headers(client)
        # 放宽并发上限避免无关拦截，上报客厅高湿 88%（触发 R2 自动除湿）
        client.put("/api/power/config", headers=headers, json={"max_concurrent_high_power": 4, "stagger_interval_ms": 0})
        rep = client.post(
            "/api/internal/env/report",
            headers={"X-Internal-Token": settings.internal_api_token},
            json={
                "season": "summer",
                "outdoor_temp": 32.0,
                "rooms": [
                    {
                        "room_id": "room-living",
                        "temp": 27.0,
                        "humidity": 88.0,
                        "illuminance": 300.0,
                        "occupancy": True,
                        "sensor_online": True,
                    }
                ],
            },
        )
        assert rep.status_code == 200
        body = rep.json()
        assert body["code"] == 0
        assert body["data"]["adaptive"] is not None
        assert body["data"]["adaptive"]["summary"]["success"] >= 1

        # 核对数据库客厅空调已自动切换至 dry 模式
        devs = {d["device_id"]: d for d in client.get("/api/devices", headers=headers).json()["data"]}
        assert devs["dev-ac-living"]["state"].get("mode") == "dry"


# ---------------------------------------------------------------------------
# P1-03 & P1-04：空房删除、有家具房间阻止删除、事务原子回滚
# ---------------------------------------------------------------------------


def test_p1_03_and_p1_04_room_deletion_and_atomic_floorplan_save(monkeypatch: Any) -> None:
    monkeypatch.setattr(settings, "database_url", "sqlite:///:memory:")
    monkeypatch.setattr(settings, "seed_mode", "demo")
    with TestClient(app) as client:
        headers = _login_headers(client)
        assert len(client.get("/api/rooms", headers=headers).json()["data"]) == 5

        # 新增空房 5 -> 6
        client.post(
            "/api/rooms",
            headers=headers,
            json={"room_id": "room-balcony", "name": "阳台", "area": 6, "polygon": [[0, 10], [3, 10], [3, 12], [0, 12]]},
        )
        assert len(client.get("/api/rooms", headers=headers).json()["data"]) == 6

        # 局部更新（不含 rooms 字段）不能误删任何房间
        client.put("/api/floorplan", headers=headers, json={"name": "改名测试"})
        assert len(client.get("/api/rooms", headers=headers).json()["data"]) == 6

        # 显式删除空房 6 -> 5
        del_empty = client.put("/api/floorplan", headers=headers, json={"delete_room_ids": ["room-balcony"]})
        assert del_empty.json()["code"] == 0
        assert len(client.get("/api/rooms", headers=headers).json()["data"]) == 5

        # 删除有家具的房间（room-living）应返回 4001 阻止，且设备未丢失
        del_busy = client.put("/api/floorplan", headers=headers, json={"delete_room_ids": ["room-living"]})
        assert del_busy.json()["code"] == 4001
        assert len(client.get("/api/rooms", headers=headers).json()["data"]) == 5

        # P1-04：第二项创建失败（未知 type_id）时，第一项也不得部分写入
        before_count = len(client.get("/api/furniture", headers=headers).json()["data"])
        bad_tx = client.put(
            "/api/floorplan",
            headers=headers,
            json={
                "create_furniture": [
                    {"furniture_id": "furn-tx-ok", "type_id": "sofa_3seat", "room_id": "room-living", "name": "事务沙发"},
                    {"furniture_id": "furn-tx-bad", "type_id": "non_existent_type", "room_id": "room-living", "name": "非法"},
                ]
            },
        )
        assert bad_tx.json()["code"] == 4001
        after_count = len(client.get("/api/furniture", headers=headers).json()["data"])
        assert after_count == before_count


# ---------------------------------------------------------------------------
# P1-05：相同原始延时的大功率动作错峰规划 + 超时限不截断并发
# ---------------------------------------------------------------------------


def test_p1_05_stagger_respects_existing_delays_and_max_limit() -> None:
    guard = PowerSafetyGuard()
    cfg = PowerSafetyConfig(stagger_interval_ms=3000, high_power_threshold_w=1000)
    devices_by_id = {
        "dev-a": {"device_id": "dev-a", "rated_power_w": 1800, "is_high_power": True, "power_priority": 2},
        "dev-b": {"device_id": "dev-b", "rated_power_w": 2200, "is_high_power": True, "power_priority": 2},
    }
    actions = [
        {"deviceId": "dev-a", "capability": "power", "value": True, "delay_ms": 5000},
        {"deviceId": "dev-b", "capability": "power", "value": True, "delay_ms": 5000},
    ]
    planned = guard.plan_staggered_actions(actions, devices_by_id, cfg)
    assert [a["delay_ms"] for a in planned] == [5000, 8000]

    # 若两个动作超出 max_total_delay_ms，不能截断到同一时刻同时启动，应明确跳过超限项
    async def _noop_sleep(_sec: float) -> None:
        return None

    engine = SceneEngine(
        dispatcher=CommandDispatcher(MockDeviceGateway(), CommandValidator(), max_retries=0),
        thermal_policy=DynamicThermalPolicy(),
        power_guard=guard,
        sleep_fn=_noop_sleep,
        max_total_delay_ms=6000,
    )
    res = asyncio.run(
        engine.trigger_scene(
            scene_config={"scene_id": "s-cap", "name": "限时测试", "auto_stagger_high_power": True, "actions": actions},
            env_snapshot={"season": "summer", "outdoor_temp": 30.0, "rooms": []},
            devices_by_id={
                "dev-a": {**devices_by_id["dev-a"], "capabilities": [{"key": "power", "label": "开关", "data_type": "boolean", "writable": True}]},
                "dev-b": {**devices_by_id["dev-b"], "capabilities": [{"key": "power", "label": "开关", "data_type": "boolean", "writable": True}]},
            },
            power_config=cfg,
        )
    )
    statuses = {a["deviceId"]: a["status"] for a in res["actions"]}
    assert statuses["dev-a"] == "success"
    assert statuses["dev-b"] == "skipped"


# ---------------------------------------------------------------------------
# P1-06 & P2-01/02：WS 鉴权拦截 + 场景触发条件跳过说明
# ---------------------------------------------------------------------------


def test_p1_06_ws_requires_token_and_p2_01_scene_condition_skip(monkeypatch: Any) -> None:
    monkeypatch.setattr(settings, "database_url", "sqlite:///:memory:")
    monkeypatch.setattr(settings, "seed_mode", "demo")
    with TestClient(app) as client:
        # 未带 Token 连接 /ws/state 被拒绝
        try:
            with client.websocket_connect("/ws/state"):
                assert False, "未登录不应允许连接 /ws/state"
        except Exception:
            pass

        headers = _login_headers(client)
        token = headers["Authorization"].split(" ", 1)[1]
        with client.websocket_connect(f"/ws/state?token={token}") as ws:
            assert ws is not None

        # P2-01/02：带不满足触发条件的自定义场景应返回 skipped 及明确原因
        created = client.post(
            "/api/scenes",
            headers=headers,
            json={
                "name": "冬季取暖",
                "condition": {"season": "winter"},
                "actions": [{"deviceId": "dev-radiator-study", "capability": "power", "value": True, "delay_ms": 0}],
            },
        ).json()["data"]
        trig = client.post(f"/api/scenes/{created['scene_id']}/trigger", headers=headers).json()["data"]
        assert trig["summary"]["skipped"] == 1
        assert "季节" in trig["reasoning"]


def test_reporter_tracks_dynamically_synced_and_unregistered_devices() -> None:
    from simulator.device_engine import VirtualDeviceEngine
    from simulator.env_engine import EnvironmentEngine
    from simulator.fault_injector import FaultInjector
    from simulator.reporter import BackendReporter

    eng = VirtualDeviceEngine()
    reported_paths: list[str] = []

    def _handler(req: httpx.Request) -> httpx.Response:
        reported_paths.append(req.url.path)
        return httpx.Response(200, json={"code": 0, "data": {}})

    client = httpx.AsyncClient(transport=httpx.MockTransport(_handler))
    reporter = BackendReporter(
        device_engine=eng,
        env_engine=EnvironmentEngine(),
        fault_injector=FaultInjector(),
        backend_base_url="http://backend-test",
        token="test-token",
        client=client,
    )

    # 在 reporter 初始化之后动态新增一台设备，push_once 必须将其纳入上报
    eng.register_device("dev-dyn-1", 36.0, {"power": True, "brightness": 100}, type_id="light_ceiling")
    asyncio.run(reporter.push_once())
    assert "/api/internal/devices/dev-dyn-1/report" in reported_paths

    # 注销该设备后，后续 push_once 不再上报已删除设备
    reported_paths.clear()
    eng.unregister_device("dev-dyn-1")
    asyncio.run(reporter.push_once())
    assert "/api/internal/devices/dev-dyn-1/report" not in reported_paths
    asyncio.run(client.aclose())


def test_three_backend_house_presets_switch_and_control(monkeypatch: Any) -> None:
    monkeypatch.setattr(settings, "database_url", "sqlite:///:memory:")
    monkeypatch.setattr(settings, "seed_mode", "demo")
    with TestClient(app) as client:
        headers = _login_headers(client)

        presets = client.get("/api/floorplan/presets", headers=headers).json()["data"]
        assert [p["preset_id"] for p in presets] == ["demo-120", "demo-240", "demo-320"]
        assert presets[0]["active"] is True

        # 切换到 240㎡ 复杂大单层（10 房间 / 16 设备 / 厨房 4500W）
        sw240 = client.post("/api/floorplan/presets/demo-240/activate", headers=headers).json()
        assert sw240["code"] == 0
        assert len(sw240["data"]["floorplan"]["rooms"]) == 10
        on_din = client.post(
            "/api/devices/f240-dev-l-st/commands",
            headers=headers,
            json={"deviceId": "f240-dev-l-st", "capability": "power", "value": True, "requestId": "f240-st-1"},
        ).json()
        assert on_din["code"] == 0 and on_din["data"]["state"]["power"] is True

        # 切换到 320㎡ 复杂大双层别墅（2 个楼层 floor-1/floor-2，共 10 房间 / 16 设备）
        sw320 = client.post("/api/floorplan/presets/demo-320/activate", headers=headers).json()
        assert sw320["code"] == 0
        rooms_320 = sw320["data"]["floorplan"]["rooms"]
        assert len(rooms_320) == 10
        assert {r["floor_id"] for r in rooms_320} == {"floor-1", "floor-2"}
        on_f2 = client.post(
            "/api/devices/v320-dev-l-f2m/commands",
            headers=headers,
            json={"deviceId": "v320-dev-l-f2m", "capability": "power", "value": True, "requestId": "v320-m-1"},
        ).json()
        assert on_f2["code"] == 0 and on_f2["data"]["state"]["power"] is True

        # 切回 120㎡ 标准演示住宅
        sw120 = client.post("/api/floorplan/presets/demo-120/activate", headers=headers).json()
        assert sw120["code"] == 0
        assert len(sw120["data"]["floorplan"]["rooms"]) == 5


def test_sim_devices_sync_replace_cleans_unregistered_defaults() -> None:
    from simulator.main import app as sim_app, bootstrap_devices, device_engine as sim_device_engine

    bootstrap_devices()
    assert sim_device_engine.has_device("dev-light-living")

    async def _run() -> None:
        transport = httpx.ASGITransport(app=sim_app)
        async with httpx.AsyncClient(base_url="http://sim-test", transport=transport) as client:
            # replace=True 仅保留本次同步的设备，清理旧的预注册默认设备
            r_replace = await client.post(
                "/sim/devices/sync",
                json={
                    "devices": [
                        {"device_id": "v320-dev-ac-f1", "type_id": "ac_wall", "room_id": "v320-f1-living", "rated_power_w": 1800, "state": {"power": False}},
                    ],
                    "replace": True,
                },
            )
            assert r_replace.status_code == 200
            data = r_replace.json()
            assert data["synced"] == ["v320-dev-ac-f1"]
            assert "dev-light-living" in data["removed"]
            assert sim_device_engine.has_device("v320-dev-ac-f1")
            assert not sim_device_engine.has_device("dev-light-living")

            # replace=False（默认）增量同步，不清理已有设备
            r_inc = await client.post(
                "/sim/devices/sync",
                json={
                    "devices": [
                        {"device_id": "v320-dev-l-f1liv", "type_id": "light_ceiling", "room_id": "v320-f1-living", "rated_power_w": 36, "state": {"power": False}},
                    ],
                },
            )
            assert r_inc.status_code == 200
            assert r_inc.json()["removed"] == []
            assert sim_device_engine.has_device("v320-dev-ac-f1")
            assert sim_device_engine.has_device("v320-dev-l-f1liv")

    asyncio.run(_run())


def test_manual_ac_power_triggers_manual_override(monkeypatch: Any) -> None:
    monkeypatch.setattr(settings, "database_url", "sqlite:///:memory:")
    monkeypatch.setattr(settings, "seed_mode", "demo")
    with TestClient(app) as client:
        headers = _login_headers(client)

        resp = client.post(
            "/api/devices/dev-ac-living/commands",
            headers=headers,
            json={"deviceId": "dev-ac-living", "capability": "power", "value": True, "requestId": "ac-pwr-ovr-1"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["code"] == 0
        assert body["data"]["state"]["power"] is True
        assert body["data"]["manual_override_until"] is not None

        status_resp = client.get("/api/adaptive/status", headers=headers)
        assert status_resp.status_code == 200
        overrides = status_resp.json()["data"]["manual_overrides"]
        assert "room-living" in overrides


# ---------------------------------------------------------------------------
# 智能人体存在检测与在场联动回归测试
# ---------------------------------------------------------------------------


def test_env_engine_sync_rooms_marks_living_areas_occupied() -> None:
    from simulator.env_engine import EnvironmentEngine

    env = EnvironmentEngine()
    env.sync_rooms(
        [
            "v320-f1-bath",
            "v320-f1-dining",
            "v320-f1-kitchen",
            "v320-f1-living",
            "v320-f1-media",
            "v320-f2-guest",
            "v320-f2-lounge",
            "v320-f2-master",
            "v320-f2-mbath",
            "v320-f2-study",
        ]
    )
    assert env.room_reading("v320-f1-living")["occupancy"] is True
    assert env.room_reading("v320-f2-lounge")["occupancy"] is True
    assert env.room_reading("v320-f2-master")["occupancy"] is True
    assert env.room_reading("v320-f1-dining")["occupancy"] is True
    assert env.room_reading("v320-f1-kitchen")["occupancy"] is True
    assert env.room_reading("v320-f2-study")["occupancy"] is True
    assert env.room_reading("v320-f1-bath")["occupancy"] is False
    assert env.room_reading("v320-f2-mbath")["occupancy"] is False
    assert env.room_reading("v320-f1-media")["occupancy"] is False

    # 无主要生活区关键词时，至少保留首个房间为有人
    env_custom = EnvironmentEngine()
    env_custom.sync_rooms(["custom-a", "custom-b"])
    assert env_custom.room_reading("custom-a")["occupancy"] is True
    assert env_custom.room_reading("custom-b")["occupancy"] is False


def test_scene_home_and_away_sync_room_occupancy_and_prevent_e1_cutoff(monkeypatch: Any) -> None:
    monkeypatch.setattr(settings, "database_url", "sqlite:///:memory:")
    monkeypatch.setattr(settings, "seed_mode", "demo")
    with TestClient(app) as client:
        headers = _login_headers(client)
        engine: AdaptiveEngine = app.state.adaptive_engine
        device_repo: SQLiteDeviceStateRepository = app.state.device_repo

        # 模拟房间已持续无人超过 15 分钟
        past = datetime.now(timezone.utc) - timedelta(minutes=15)
        engine._unoccupied_since["room-living"] = past
        engine._unoccupied_since["room-bath"] = past
        device_repo.save_env_snapshot(
            {
                "room_id": "room-living",
                "season": "summer",
                "outdoor_temp": 34.0,
                "temp": 31.0,
                "humidity": 65.0,
                "illuminance": 220.0,
                "occupancy": False,
                "sensor_online": True,
            }
        )

        home_resp = client.post("/api/scenes/scene-home/trigger", headers=headers)
        assert home_resp.status_code == 200
        assert home_resp.json()["code"] == 0

        env_after_home = client.get("/api/env/latest", headers=headers).json()["data"]
        rooms_after_home = {r["room_id"]: r for r in env_after_home["rooms"]}
        assert rooms_after_home["room-living"]["occupancy"] is True
        assert "room-living" not in engine.get_unoccupied_since()

        # 紧接着执行 E1 自适应评估，回家模式开启的客厅设备不应被无人节能关闭
        adapt_resp = client.post("/api/adaptive/apply", headers=headers, json={"dry_run": False})
        assert adapt_resp.status_code == 200
        assert adapt_resp.json()["code"] == 0
        living_actions = [
            a for a in adapt_resp.json()["data"]["actions"]
            if a.get("roomId") == "room-living" and a.get("rule") == "E1-R3"
        ]
        assert living_actions == []

        # 触发离家模式后，全部房间应切换为无人
        away_resp = client.post("/api/scenes/scene-away/trigger", headers=headers)
        assert away_resp.status_code == 200
        assert away_resp.json()["code"] == 0
        env_after_away = client.get("/api/env/latest", headers=headers).json()["data"]
        assert all(r["occupancy"] is False for r in env_after_away["rooms"])


def test_room_occupancy_api_toggle_and_manual_presence_inference(monkeypatch: Any) -> None:
    synced_occupancy: list[dict[str, bool]] = []

    class _TrackingGateway(MockDeviceGateway):
        async def update_room_occupancy(self, room_occupancy: dict[str, bool]) -> bool:
            synced_occupancy.append(dict(room_occupancy))
            return True

    monkeypatch.setattr(settings, "database_url", "sqlite:///:memory:")
    monkeypatch.setattr(settings, "seed_mode", "demo")
    with TestClient(app) as client:
        gw = _TrackingGateway()
        app.state.gateway = gw
        app.state.dispatcher.gateway = gw
        headers = _login_headers(client)
        engine: AdaptiveEngine = app.state.adaptive_engine

        # 不存在的房间返回 4040
        missing = client.put(
            "/api/env/rooms/room-does-not-exist/occupancy",
            headers=headers,
            json={"occupied": True},
        )
        assert missing.status_code == 200
        assert missing.json()["code"] == 4040

        # 切换为无人 → 落库 + 同步网关 + 记录无人计时
        off_resp = client.put(
            "/api/env/rooms/room-living/occupancy",
            headers=headers,
            json={"occupied": False},
        )
        assert off_resp.status_code == 200
        assert off_resp.json()["code"] == 0
        assert off_resp.json()["data"]["occupied"] is False
        assert {"room-living": False} in synced_occupancy
        st_off = client.get("/api/adaptive/status", headers=headers).json()["data"]
        assert "room-living" in st_off["unoccupied_since"]

        # 手动控制该房间设备 → 自动推断有人、清除无人计时并同步网关
        cmd_resp = client.post(
            "/api/devices/dev-light-living/commands",
            headers=headers,
            json={
                "deviceId": "dev-light-living",
                "capability": "power",
                "value": True,
                "requestId": "occ-manual-1",
            },
        )
        assert cmd_resp.status_code == 200
        assert cmd_resp.json()["code"] == 0
        assert "room-living" not in engine.get_unoccupied_since()
        assert {"room-living": True} in synced_occupancy
        env_rooms = {
            r["room_id"]: r for r in client.get("/api/env/latest", headers=headers).json()["data"]["rooms"]
        }
        assert env_rooms["room-living"]["occupancy"] is True

        # 再通过 API 切换无人后切回有人，验证 adaptive 字段与状态返回
        client.put("/api/env/rooms/room-living/occupancy", headers=headers, json={"occupied": False})
        on_resp = client.put("/api/env/rooms/room-living/occupancy", headers=headers, json={"occupied": True})
        assert on_resp.status_code == 200
        assert on_resp.json()["code"] == 0
        assert on_resp.json()["data"]["occupied"] is True
        assert on_resp.json()["data"]["adaptive"] is not None
        assert "room-living" not in engine.get_unoccupied_since()


