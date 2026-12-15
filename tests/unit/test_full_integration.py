"""全链路后端集成测试：单家庭登录、类型注册、设备直控与过载拦截、场景错峰与状态即时回写。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from backend.config import settings
from backend.main import app

SQL_DIR = Path(__file__).resolve().parents[2] / "sql"


def test_full_backend_integration_auth_devices_power_and_scenes(monkeypatch: Any) -> None:
    monkeypatch.setattr(settings, "database_url", "sqlite:///:memory:")
    with TestClient(app) as client:
        app.state.db_conn.executescript((SQL_DIR / "seed_demo.sql").read_text(encoding="utf-8"))

        # 1. 单家庭口令登录与 /api/auth/me 校验
        bad_login = client.post("/api/auth/login", json={"username": "home", "password": "wrong"})
        assert bad_login.status_code == 200
        assert bad_login.json()["code"] == 4010

        login_resp = client.post(
            "/api/auth/login",
            json={"username": settings.default_home_username, "password": settings.default_home_password},
        )
        assert login_resp.status_code == 200
        login_body = login_resp.json()
        assert login_body["code"] == 0
        token = login_body["data"]["token"]
        headers = {"Authorization": f"Bearer {token}"}

        me_resp = client.get("/api/auth/me", headers=headers)
        assert me_resp.status_code == 200
        assert me_resp.json()["data"]["username"] == settings.default_home_username

        # 非法 Token 访问业务接口被拒
        bad_token_resp = client.get("/api/devices", headers={"Authorization": "Bearer invalid.token"})
        assert bad_token_resp.status_code == 401

        # 2. 家具类型库查询 + 动态注册新类型（配置驱动）
        types_resp = client.get("/api/furniture-types", headers=headers)
        assert types_resp.status_code == 200
        assert len(types_resp.json()["data"]) == 11

        reg_resp = client.post(
            "/api/furniture-types",
            headers=headers,
            json={
                "type_id": "humidifier_smart",
                "name": "智能加湿器",
                "category": "appliance",
                "is_smart": True,
                "rated_power_w": 45,
                "is_high_power": False,
                "power_priority": 6,
                "capabilities": [
                    {"key": "power", "label": "开关", "data_type": "boolean", "writable": True},
                    {"key": "mist_level", "label": "雾量", "data_type": "number", "min": 1, "max": 3, "step": 1, "writable": True},
                ],
            },
        )
        assert reg_resp.status_code == 200
        assert reg_resp.json()["code"] == 0

        # 3. 设备列表包含 power_priority，且厨房电磁炉默认开启（2200W）
        devs_resp = client.get("/api/devices", headers=headers)
        assert devs_resp.status_code == 200
        devices = {d["device_id"]: d for d in devs_resp.json()["data"]}
        assert devices["dev-ac-living"]["power_priority"] == 2
        assert devices["dev-heater-bath"]["power_priority"] == 2

        # 4. 厨房电磁炉（2200W）运行时再开厨房电烤箱（2000W）应超 kitchen 回路 4000W 上限被 5004 拦截
        oven_resp = client.post(
            "/api/devices/dev-oven-1/commands",
            headers=headers,
            json={"deviceId": "dev-oven-1", "capability": "power", "value": True, "requestId": "req-oven-1"},
        )
        assert oven_resp.status_code == 200
        oven_body = oven_resp.json()
        assert oven_body["code"] == 5004
        assert oven_body["data"]["status"] == "power_blocked"

        # 5. 开启客厅空调（ac 回路 1800W，总功率 2238 + 1800 = 4038W <= 8000W）成功并立即回写数据库与负荷汇总
        ac_resp = client.post(
            "/api/devices/dev-ac-living/commands",
            headers=headers,
            json={"deviceId": "dev-ac-living", "capability": "power", "value": True, "requestId": "req-ac-1"},
        )
        assert ac_resp.status_code == 200
        ac_body = ac_resp.json()
        assert ac_body["code"] == 0
        assert ac_body["data"]["current_power_w"] == 1800.0

        summary_resp = client.get("/api/power/summary", headers=headers)
        assert summary_resp.status_code == 200
        summary = summary_resp.json()["data"]
        assert summary["total_power_w"] >= 4000.0
        assert summary["active_high_power_count"] == 2

        logs_resp = client.get("/api/devices/dev-ac-living/state-logs?limit=10", headers=headers)
        assert logs_resp.status_code == 200
        assert logs_resp.json()["data"][-1]["power_w"] == 1800.0

        # 6. 此时已有 2 台大功率（电磁炉 + 客厅空调），调低并发上限为 2 后触发包含电热水器的回家模式，热水器应被 power_blocked 拦截
        client.put("/api/power/config", headers=headers, json={"stagger_interval_ms": 0, "max_concurrent_high_power": 2})
        scene_resp = client.post("/api/scenes/scene-home/trigger", headers=headers, json={})
        assert scene_resp.status_code == 200
        scene_data = scene_resp.json()["data"]
        heater_acts = [a for a in scene_data["actions"] if a["deviceId"] == "dev-heater-bath"]
        assert len(heater_acts) == 1
        assert heater_acts[0]["status"] == "power_blocked"


def test_dispatcher_treats_accepted_false_as_failed_without_retry() -> None:
    import asyncio
    from backend.control.dispatcher import CommandDispatcher
    from backend.control.gateway import DeviceGateway
    from backend.control.validator import CommandValidator
    from backend.models.schemas import CapabilityMeta, DeviceCommandRequest

    class _RejectGateway(DeviceGateway):
        def __init__(self) -> None:
            self.calls = 0

        async def execute_command(self, cmd: DeviceCommandRequest) -> dict[str, Any]:
            self.calls += 1
            return {"requestId": cmd.requestId, "accepted": False, "state": {}, "error": "只读能力不可写"}

    gw = _RejectGateway()
    dispatcher = CommandDispatcher(gateway=gw, validator=CommandValidator(), max_retries=2, retry_backoff_seconds=0)
    cmd = DeviceCommandRequest(deviceId="dev-1", capability="power", value=True, requestId="req-rej-1")
    caps = [CapabilityMeta(key="power", label="开关", data_type="boolean", writable=True)]
    res = asyncio.run(dispatcher.dispatch(cmd, caps))
    assert res.status == "failed"
    assert res.retries == 0
    assert gw.calls == 1
    assert "只读能力" in (res.error or "")


def test_seed_mode_demo_auto_initializes_empty_db(monkeypatch: Any) -> None:
    monkeypatch.setattr(settings, "database_url", "sqlite:///:memory:")
    monkeypatch.setattr(settings, "seed_mode", "demo")
    with TestClient(app) as client:
        # P1-06：默认未登录请求业务接口返回 401
        assert client.get("/api/devices").status_code == 401
        token = client.post(
            "/api/auth/login",
            json={"username": settings.default_home_username, "password": settings.default_home_password},
        ).json()["data"]["token"]
        headers = {"Authorization": f"Bearer {token}"}
        devs = client.get("/api/devices", headers=headers).json()["data"]
        assert len(devs) == 10
        scenes = client.get("/api/scenes", headers=headers).json()["data"]
        assert len(scenes) == 3

