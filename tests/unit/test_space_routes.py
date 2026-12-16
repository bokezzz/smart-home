"""M4.2 / M4.3 空间资产路由与演示/空白初始化 SQL 集成测试。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from backend.config import settings
from backend.main import app
from backend.storage.database import create_sqlite_connection, init_database

SQL_DIR = Path(__file__).resolve().parents[2] / "sql"


def test_seed_demo_and_empty_sql_load_cleanly() -> None:
    # 1. 验证完整演示数据
    conn_demo = create_sqlite_connection("sqlite:///:memory:")
    init_database(conn_demo)
    conn_demo.executescript((SQL_DIR / "seed_demo.sql").read_text(encoding="utf-8"))
    assert conn_demo.execute("SELECT COUNT(*) FROM rooms").fetchone()[0] == 5
    assert conn_demo.execute("SELECT COUNT(*) FROM devices").fetchone()[0] == 10
    assert conn_demo.execute("SELECT COUNT(*) FROM scenes").fetchone()[0] == 3
    assert conn_demo.execute("SELECT max_total_power_w FROM power_safety_configs WHERE config_id='default'").fetchone()[0] == 8000
    conn_demo.close()

    # 2. 验证空白环境数据与类型库和演示版一致（均为 11 种）
    conn_empty = create_sqlite_connection("sqlite:///:memory:")
    init_database(conn_empty)
    conn_empty.executescript((SQL_DIR / "seed_empty.sql").read_text(encoding="utf-8"))
    assert conn_empty.execute("SELECT COUNT(*) FROM furniture_types").fetchone()[0] == 11
    assert conn_empty.execute("SELECT COUNT(*) FROM rooms").fetchone()[0] == 0
    assert conn_empty.execute("SELECT COUNT(*) FROM devices").fetchone()[0] == 0
    conn_empty.close()


def test_space_and_furniture_full_lifecycle(monkeypatch: Any) -> None:
    monkeypatch.setattr(settings, "database_url", "sqlite:///:memory:")
    with TestClient(app) as client:
        # 灌入演示数据并按契约登录携带 Bearer Token
        app.state.db_conn.executescript((SQL_DIR / "seed_demo.sql").read_text(encoding="utf-8"))
        token = client.post(
            "/api/auth/login",
            json={"username": settings.default_home_username, "password": settings.default_home_password},
        ).json()["data"]["token"]
        client.headers.update({"Authorization": f"Bearer {token}"})

        # 1. 读取平面图，验证结构 + 房间 + 家具拼接
        fp_resp = client.get("/api/floorplan")
        assert fp_resp.status_code == 200
        fp = fp_resp.json()["data"]
        assert len(fp["rooms"]) == 5
        assert len(fp["furniture"]) >= 12
        assert sum(1 for item in fp["furniture"] if item.get("device_id")) == 10

        # 2. 新增一台智能电器，验证自动创建绑定 device_id
        create_resp = client.post(
            "/api/furniture",
            json={
                "type_id": "space_heater",
                "room_id": "room-master",
                "name": "主卧电暖器",
                "x": 4.2,
                "y": 7.5,
                "circuit": "general",
            },
        )
        assert create_resp.status_code == 200
        created = create_resp.json()["data"]
        furn_id = created["furniture_id"]
        dev_id = created["device_id"]
        assert dev_id is not None

        # 3. 修改坐标后立即读取 /api/floorplan，验证单一数据源且 device_id 不丢失（R01 验收）
        upd_resp = client.put(f"/api/furniture/{furn_id}", json={"x": 5.0, "y": 8.1})
        assert upd_resp.status_code == 200
        fp_after = client.get("/api/floorplan").json()["data"]
        matched = [f for f in fp_after["furniture"] if f["furniture_id"] == furn_id][0]
        assert matched["x"] == 5.0
        assert matched["y"] == 8.1
        assert matched["device_id"] == dev_id

        # 4. 筛选与搜索
        kitchen_items = client.get("/api/furniture", params={"room_id": "room-kitchen", "q": "烤箱"}).json()["data"]
        assert len(kitchen_items) == 1
        assert kitchen_items[0]["name"] == "厨房电烤箱"

        # 5. CSV 导出与批量导入
        csv_resp = client.get("/api/furniture/export", params={"format": "csv"})
        assert csv_resp.status_code == 200
        assert "厨房电磁炉" in csv_resp.text

        imp_resp = client.post(
            "/api/furniture/import",
            json={
                "format": "csv",
                "content": "type_id,room_id,name,x,y,z,rotation,circuit\nlight_ceiling,room-study,书房吸顶灯,8.5,8.0,2.7,0,general\n",
            },
        )
        assert imp_resp.status_code == 200
        assert imp_resp.json()["data"]["imported"] == 1

        # 6. 验证 PUT /api/furniture/{id} 支持传入 room_id: null 清空房间
        clear_resp = client.put(f"/api/furniture/{furn_id}", json={"room_id": None})
        assert clear_resp.status_code == 200
        assert clear_resp.json()["data"]["room_id"] is None

        # 7. 验证 PUT /api/floorplan 增量新增智能电器，并同步未分配房间设备改名
        fp_put_resp = client.put(
            "/api/floorplan",
            json={
                "floorplan_id": fp_after["floorplan_id"],
                "name": fp_after["name"],
                "structure": fp_after["structure"],
                "rooms": fp_after["rooms"],
                "furniture": [
                    {
                        "furniture_id": furn_id,
                        "room_id": None,
                        "name": "移动电暖器改名",
                        "x": 5.2,
                        "y": 8.3,
                    },
                    {
                        "furniture_id": "furn-new-fp-1",
                        "type_id": "light_ceiling",
                        "room_id": "room-living",
                        "name": "平面图新增灯",
                        "x": 2.0,
                        "y": 2.0,
                    },
                ],
            },
        )
        assert fp_put_resp.status_code == 200
        fp_updated = fp_put_resp.json()["data"]
        assert any(f["furniture_id"] == "furn-new-fp-1" and f["device_id"] for f in fp_updated["furniture"])
        dev_name = app.state.db_conn.execute(
            "SELECT name FROM devices WHERE device_id = ?", (dev_id,)
        ).fetchone()[0]
        assert dev_name == "移动电暖器改名"

        # 8. 删除家具，验证级联清理关联设备
        del_resp = client.delete(f"/api/furniture/{furn_id}")
        assert del_resp.status_code == 200
        assert del_resp.json()["data"]["deleted"] is True
        cnt = app.state.db_conn.execute("SELECT COUNT(*) FROM devices WHERE device_id = ?", (dev_id,)).fetchone()[0]
        assert cnt == 0
