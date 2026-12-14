"""M7.1 内部上报链路测试（归属：组员 2）。

覆盖：
    1. `X-Internal-Token` 缺失/错误一律 403（契约 §2 安全、02 文档 §2）；
    2. 设备上报落库为单一数据源，并追加 `device_state_logs` 历史；
    3. 未知设备上报被 4040 拒收；
    4. WS 事件名与载荷符合 `docs/api-contract.md` §10；
    5. 环境读数越界（dirty_sensor 注入 temp=999）整条丢弃、不入库、返回 5003；
    6. 合法环境读数落 `env_logs` 并可被 `get_latest_env` 汇总。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.internal_routes import _sanitize_state, router
from backend.control.heartbeat import HeartbeatMonitor
from backend.control.ws_manager import WSManager
from backend.storage.database import create_sqlite_connection, init_database

SQL_DIR = Path(__file__).resolve().parents[2] / "sql"
TOKEN_HEADERS = {"X-Internal-Token": "dev-internal-token"}


class RecordingWsManager(WSManager):
    """记录广播事件的替代实现，用于断言事件名与载荷符合契约。"""

    def __init__(self) -> None:
        super().__init__()
        self.events: list[tuple[str, dict[str, Any]]] = []

    async def broadcast(self, event: str, payload: dict[str, Any]) -> None:  # type: ignore[override]
        self.events.append((event, payload))


@pytest.fixture()
def api(monkeypatch: Any) -> Any:
    conn = create_sqlite_connection("sqlite:///:memory:")
    init_database(conn)
    conn.executescript((SQL_DIR / "seed_demo.sql").read_text(encoding="utf-8"))

    app = FastAPI()
    app.state.db_conn = conn
    app.state.heartbeat_monitor = HeartbeatMonitor()
    app.state.ws_manager = RecordingWsManager()
    app.include_router(router)

    with TestClient(app) as client:
        yield client, conn, app.state.ws_manager
    conn.close()


def _count(conn: Any, table: str, where: str = "", params: tuple[Any, ...] = ()) -> int:
    sql = f"SELECT COUNT(*) FROM {table}" + (f" WHERE {where}" if where else "")
    return int(conn.execute(sql, params).fetchone()[0])


# ---------------------------------------------------------------- 安全


def test_missing_or_wrong_token_is_rejected(api: Any) -> None:
    client, conn, _ = api
    body = {"season": "summer", "rooms": [{"room_id": "room-living", "temp": 26.0}]}
    before = _count(conn, "env_logs")

    assert client.post("/api/internal/env/report", json=body).status_code == 403
    assert (
        client.post("/api/internal/env/report", json=body, headers={"X-Internal-Token": "wrong"}).status_code
        == 403
    )
    assert _count(conn, "env_logs") == before


# ---------------------------------------------------------------- 设备上报


def test_device_report_updates_single_source_and_appends_log(api: Any) -> None:
    client, conn, ws = api
    before_logs = _count(conn, "device_state_logs", "device_id = ?", ("dev-ac-living",))

    response = client.post(
        "/api/internal/devices/dev-ac-living/report",
        headers=TOKEN_HEADERS,
        json={
            "state": {"power": True, "mode": "cool", "target_temp": 26, "power_w": 1800.0},
            "online": True,
            "current_power_w": 1800.0,
            "source": "simulator",
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["code"] == 0
    assert payload["data"]["current_power_w"] == 1800.0

    row = conn.execute(
        "SELECT current_power_w, online, state_json FROM devices WHERE device_id = 'dev-ac-living'"
    ).fetchone()
    assert row["current_power_w"] == pytest.approx(1800.0)
    assert row["online"] == 1
    assert '"power":true' in row["state_json"] or '"power": true' in row["state_json"]
    assert _count(conn, "device_state_logs", "device_id = ?", ("dev-ac-living",)) == before_logs + 1

    assert ws.events, "设备状态变更必须广播"
    event, event_payload = ws.events[-1]
    assert event == "device_state_updated"
    assert event_payload["deviceId"] == "dev-ac-living"
    assert event_payload["current_power_w"] == pytest.approx(1800.0)


def test_device_report_offline_marks_device_offline(api: Any) -> None:
    client, conn, _ = api
    response = client.post(
        "/api/internal/devices/dev-oven-1/report",
        headers=TOKEN_HEADERS,
        json={"state": {"power": False, "power_w": 0.0}, "online": False},
    )
    assert response.json()["code"] == 0
    assert conn.execute("SELECT online FROM devices WHERE device_id = 'dev-oven-1'").fetchone()[0] == 0


def test_unknown_device_report_is_rejected(api: Any) -> None:
    client, conn, _ = api
    response = client.post(
        "/api/internal/devices/dev-ghost-9/report",
        headers=TOKEN_HEADERS,
        json={"state": {"power": True}, "current_power_w": 100.0},
    )
    payload = response.json()
    assert payload["code"] == 4040
    assert _count(conn, "devices", "device_id = ?", ("dev-ghost-9",)) == 0


def test_sanitize_state_blocks_nan() -> None:
    state, error = _sanitize_state({"power_w": float("nan")})
    assert state == {}
    assert error is not None and "NaN" in error
    cleaned, ok = _sanitize_state({"power": True, "power_w": 12.5})
    assert ok is None and cleaned == {"power": True, "power_w": 12.5}


# ---------------------------------------------------------------- 环境上报


def test_env_report_persists_and_broadcasts(api: Any) -> None:
    client, conn, ws = api
    before = _count(conn, "env_logs", "room_id = ?", ("room-kitchen",))

    response = client.post(
        "/api/internal/env/report",
        headers=TOKEN_HEADERS,
        json={
            "season": "summer",
            "outdoor_temp": 34.5,
            "rooms": [
                {
                    "room_id": "room-kitchen",
                    "temp": 30.2,
                    "humidity": 61.0,
                    "illuminance": 320.0,
                    "occupancy": True,
                }
            ],
        },
    )
    payload = response.json()
    assert payload["code"] == 0
    assert payload["data"]["accepted"] == ["room-kitchen"]
    assert payload["data"]["rejected"] == []
    assert _count(conn, "env_logs", "room_id = ?", ("room-kitchen",)) == before + 1

    event, event_payload = ws.events[-1]
    assert event == "env_updated"
    rooms = event_payload["rooms"]
    kitchen = [room for room in rooms if room["room_id"] == "room-kitchen"][0]
    assert kitchen["temp"] == pytest.approx(30.2)
    assert kitchen["room_name"] == "厨房"


def test_dirty_sensor_reading_is_dropped(api: Any) -> None:
    client, conn, ws = api
    before = _count(conn, "env_logs")
    before_events = len(ws.events)

    response = client.post(
        "/api/internal/env/report",
        headers=TOKEN_HEADERS,
        json={
            "season": "summer",
            "outdoor_temp": 34.5,
            "rooms": [
                {"room_id": "room-living", "temp": 999.0, "humidity": 74.0, "illuminance": 160.0},
                {"room_id": "room-kitchen", "temp": 999.0, "humidity": 62.0, "illuminance": 420.0},
            ],
        },
    )
    payload = response.json()
    assert payload["code"] == 5003
    assert payload["data"]["accepted"] == []
    assert len(payload["data"]["rejected"]) == 2
    assert "越界" in payload["data"]["rejected"][0]["reason"]
    assert _count(conn, "env_logs") == before, "越界读数绝不入库"
    assert len(ws.events) == before_events, "全部被拦截时不应广播 env_updated"


def test_partial_env_report_keeps_valid_rooms(api: Any) -> None:
    client, conn, _ = api
    before = _count(conn, "env_logs", "room_id = ?", ("room-study",))

    response = client.post(
        "/api/internal/env/report",
        headers=TOKEN_HEADERS,
        json={
            "season": "summer",
            "rooms": [
                {"room_id": "room-living", "temp": 999.0},
                {"room_id": "room-study", "temp": 31.0, "humidity": 55.0, "illuminance": 500.0},
            ],
        },
    )
    payload = response.json()
    assert payload["code"] == 0
    assert payload["data"]["accepted"] == ["room-study"]
    assert [item["room_id"] for item in payload["data"]["rejected"]] == ["room-living"]
    assert _count(conn, "env_logs", "room_id = ?", ("room-study",)) == before + 1


def test_unknown_room_is_rejected_by_foreign_key(api: Any) -> None:
    client, _, _ = api
    response = client.post(
        "/api/internal/env/report",
        headers=TOKEN_HEADERS,
        json={"season": "summer", "rooms": [{"room_id": "room-nowhere", "temp": 25.0}]},
    )
    payload = response.json()
    assert payload["code"] == 5003
    assert payload["data"]["rejected"][0]["room_id"] == "room-nowhere"
