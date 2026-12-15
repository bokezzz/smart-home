"""策略层薄路由集成测试（归属：组员 2）。

用真实 SQLite（schema + `sql/seed_demo.sql` 种子）装配一个只含策略路由的最小 FastAPI 应用，
覆盖 `docs/api-contract.md` 第 6/7/8 章的策略端点：用电安全、场景 CRUD、场景触发、环境、
E1 自适应状态与手动接管释放。
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.strategy_routes import router as strategy_router
from backend.control.dispatcher import CommandDispatcher
from backend.control.gateway import MockDeviceGateway
from backend.control.validator import CommandValidator
from backend.control.ws_manager import WSManager
from backend.storage.database import create_sqlite_connection, init_database
from backend.storage.device_repo_sqlite import SQLiteDeviceStateRepository
from backend.strategy.adaptive_engine import AdaptiveEngine
from backend.strategy.safety_guard import PowerSafetyGuard

ROOT = Path(__file__).resolve().parents[2]


def _build_app(tmp_path: Path, *, with_dispatcher: bool = True) -> tuple[FastAPI, sqlite3.Connection]:
    db_path = tmp_path / "strategy_routes.db"
    conn = create_sqlite_connection(f"sqlite:///{db_path.as_posix()}")
    init_database(conn)
    conn.executescript((ROOT / "sql" / "seed_demo.sql").read_text(encoding="utf-8"))
    # 造两条环境快照：客厅高温（触发制冷评估）、主卧温和（维持滞回区间）
    device_repo = SQLiteDeviceStateRepository(conn)
    for room in (
        {"room_id": "room-living", "temp": 31.0, "humidity": 68, "illuminance": 520, "occupancy": True},
        {"room_id": "room-master", "temp": 25.0, "humidity": 55, "illuminance": 120, "occupancy": True},
    ):
        device_repo.save_env_snapshot({"season": "summer", "outdoor_temp": 34.0, **room})
    app = FastAPI()
    app.state.db_conn = conn
    app.state.dispatcher = (
        CommandDispatcher(MockDeviceGateway(), CommandValidator(), max_retries=0) if with_dispatcher else None
    )
    app.state.ws_manager = WSManager()
    app.state.adaptive_engine = AdaptiveEngine(override_minutes=30)
    app.state.power_safety_guard = PowerSafetyGuard()
    app.include_router(strategy_router)
    return app, conn


@pytest.fixture()
def client(tmp_path: Path):
    from backend.config import settings
    from backend.storage.auth_repo import issue_token

    app, conn = _build_app(tmp_path)
    token = issue_token("u-home", settings.default_home_username, settings.auth_secret)
    with TestClient(app, headers={"Authorization": f"Bearer {token}"}) as test_client:
        yield test_client
    conn.close()


# --------------------------------------------------------------------------- 用电安全 M9


def test_power_summary_reports_total_and_circuits(client: TestClient) -> None:
    body = client.get("/api/power/summary").json()
    assert body["code"] == 0
    data = body["data"]
    assert data["total_power_w"] > 0
    circuits = {c["circuit"]: c for c in data["circuits"]}
    assert set(circuits) >= {"kitchen", "ac", "general"}
    assert circuits["kitchen"]["limit_power_w"] == 4000.0
    assert data["status"] in {"normal", "warning", "overload"}
    assert isinstance(data["active_high_power_count"], int)


def test_power_config_update_triggers_overload(client: TestClient) -> None:
    updated = client.put("/api/power/config", json={"max_total_power_w": 2000}).json()
    assert updated["code"] == 0
    assert updated["data"]["max_total_power_w"] == 2000.0

    kitchen = client.put("/api/power/config", json={"circuit_limits": {"kitchen": 1000.0}}).json()
    assert kitchen["data"]["circuit_limits"]["kitchen"] == 1000.0

    summary = client.get("/api/power/summary").json()["data"]
    circuits = {c["circuit"]: c for c in summary["circuits"]}
    assert circuits["kitchen"]["status"] == "overload"
    assert summary["status"] == "overload"

    empty = client.put("/api/power/config", json={}).json()
    assert empty["code"] == 4001


# --------------------------------------------------------------------------- 场景 CRUD M8.2


def test_scenes_list_and_crud(client: TestClient) -> None:
    scenes = client.get("/api/scenes").json()["data"]
    assert {s["scene_id"] for s in scenes} == {"scene-home", "scene-away", "scene-sleep"}
    assert "actions" in scenes[0]

    created = client.post(
        "/api/scenes",
        json={
            "name": "观影模式",
            "use_dynamic_thermal": False,
            "auto_stagger_high_power": False,
            "actions": [{"deviceId": "dev-light-living", "capability": "brightness", "value": 30, "delay_ms": 0}],
        },
    ).json()
    assert created["code"] == 0
    scene_id = created["data"]["scene_id"]
    assert scene_id.startswith("scene-custom-")

    duplicated = client.post("/api/scenes", json={"scene_id": scene_id, "name": "重复", "actions": []}).json()
    assert duplicated["code"] == 4009

    patched = client.put(
        f"/api/scenes/{scene_id}",
        json={"name": "观影模式2", "actions": [{"deviceId": "dev-curtain-living", "capability": "position", "value": 0}]},
    ).json()
    assert patched["code"] == 0
    assert patched["data"]["name"] == "观影模式2"
    assert patched["data"]["use_dynamic_thermal"] is False

    missing = client.put("/api/scenes/scene-none", json={"name": "x", "actions": []}).json()
    assert missing["code"] == 4040

    protected = client.delete("/api/scenes/scene-home").json()
    assert protected["code"] == 4001
    deleted = client.delete(f"/api/scenes/{scene_id}").json()
    assert deleted["data"]["deleted"] is True


# --------------------------------------------------------------------------- 场景触发


def test_trigger_scene_home_applies_thermal_and_stagger(client: TestClient) -> None:
    # 种子数据默认厨房电磁炉已开启（占 1 台大功率），为验证回家模式同时错峰开启空调+热水器，调高并发上限至 3
    client.put("/api/power/config", json={"max_concurrent_high_power": 3})
    body = client.post("/api/scenes/scene-home/trigger").json()
    assert body["code"] == 0
    data = body["data"]
    assert data["summary"]["failed"] == 0
    # 客厅 31℃/夏 → 制冷 + 目标温度派生动作
    assert data["thermal"]["mode"] == "cool"
    assert data["thermal"]["target_temp"] == 26
    derived = [a for a in data["actions"] if a.get("derived_by") == "thermal_policy"]
    assert any(a["capability"] == "target_temp" for a in derived)
    # 大功率电器（空调 1800W + 热水器 2200W）错峰 ≥ 3000ms
    high_power_delays = [a["delay_ms"] for a in data["actions"] if a["deviceId"] in {"dev-ac-living", "dev-heater-bath"}]
    assert max(high_power_delays) >= 3000
    assert "错峰" in data["reasoning"]


def test_trigger_scene_away_turns_everything_off(client: TestClient) -> None:
    data = client.post("/api/scenes/scene-away/trigger").json()["data"]
    assert data["summary"]["failed"] == 0
    assert all(a["value"] is False for a in data["actions"])
    assert data["thermal"] is None


def test_trigger_unknown_scene_and_missing_dispatcher(tmp_path: Path) -> None:
    from backend.config import settings
    from backend.storage.auth_repo import issue_token

    app, conn = _build_app(tmp_path, with_dispatcher=False)
    token = issue_token("u-home", settings.default_home_username, settings.auth_secret)
    with TestClient(app, headers={"Authorization": f"Bearer {token}"}) as test_client:
        assert test_client.post("/api/scenes/scene-none/trigger").json()["code"] == 4040
        assert test_client.post("/api/scenes/scene-home/trigger").json()["code"] == 5003
    conn.close()


# --------------------------------------------------------------------------- 环境与 E1


def test_adaptive_apply_dry_run_and_dispatch(client: TestClient) -> None:
    repo = SQLiteDeviceStateRepository(client.app.state.db_conn)
    repo.save_env_snapshot(
        {"season": "summer", "outdoor_temp": 34.0, "room_id": "room-living", "temp": 28.0,
         "humidity": 60, "illuminance": 40, "occupancy": True}
    )

    planned = client.post("/api/adaptive/apply", json={"dry_run": True}).json()["data"]
    assert planned["dry_run"] is True
    assert planned["summary"]["planned"] == 0  # 白天不在默认 18~24 点补光窗口内

    client.put("/api/adaptive/config", json={"rules": {"light_window_hours": [0, 24]}})
    planned = client.post("/api/adaptive/apply", json={"dry_run": True}).json()["data"]
    assert planned["summary"]["planned"] >= 1
    assert any(a["rule"] == "E1-R1" for a in planned["actions"])

    applied = client.post("/api/adaptive/apply", json={"room_ids": ["room-living"]}).json()["data"]
    assert applied["summary"]["failed"] == 0
    assert applied["summary"]["success"] >= 1

    client.put("/api/adaptive/config", json={"enabled": False})
    disabled = client.post("/api/adaptive/apply", json={}).json()["data"]
    assert disabled["enabled"] is False and disabled["actions"] == []


def test_adaptive_apply_without_dispatcher_returns_5003(tmp_path: Path) -> None:
    from backend.config import settings
    from backend.storage.auth_repo import issue_token

    app, conn = _build_app(tmp_path, with_dispatcher=False)
    token = issue_token("u-home", settings.default_home_username, settings.auth_secret)
    with TestClient(app, headers={"Authorization": f"Bearer {token}"}) as test_client:
        assert test_client.post("/api/adaptive/apply", json={"dry_run": True}).json()["code"] == 0
        assert test_client.post("/api/adaptive/apply", json={}).json()["code"] == 5003
    conn.close()


def test_env_latest_and_adaptive_status_and_release(client: TestClient) -> None:
    env = client.get("/api/env/latest").json()["data"]
    assert {r["room_id"] for r in env["rooms"]} >= {"room-living", "room-master"}

    status = client.get("/api/adaptive/status").json()["data"]
    assert status["enabled"] is True
    assert status["priority"] == ["power_safety", "manual_override", "comfort", "energy_saving"]
    assert status["manual_overrides"] == {}

    configured = client.put(
        "/api/adaptive/config",
        json={"rules": {"low_light_lux": 150, "high_humidity_pct": 80}},
    ).json()["data"]
    assert configured["rules"]["low_light_lux"] == 150

    client.app.state.adaptive_engine.mark_manual_override("room-living")
    overridden = client.get("/api/adaptive/status").json()["data"]
    assert "room-living" in overridden["manual_overrides"]

    released = client.post("/api/adaptive/override/release", json={"room_id": "room-living"}).json()
    assert released["data"]["released"] is True
    assert client.get("/api/adaptive/status").json()["data"]["manual_overrides"] == {}
