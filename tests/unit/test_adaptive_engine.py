"""M8.3 E1 环境自适应与冲突仲裁单元测试（归属：组员 2）。

覆盖：光照补光（R1）、高湿除湿（R2）、无人节能关闭（R3）、烟雾互锁（R5）、
手动接管让位、阈值可配置，以及“除湿优先于补光、无人优先于舒适”的仲裁顺序。
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from backend.strategy.adaptive_engine import AdaptiveEngine

NOW = datetime(2026, 12, 11, 19, 0, tzinfo=timezone.utc)  # 19:00，落在默认 18~24 点补光窗口内


def _light(*, power: bool = False, brightness: int = 0) -> dict[str, Any]:
    return {
        "device_id": "dev-light-living",
        "room_id": "room-living",
        "type_id": "light_ceiling",
        "online": 1,
        "state": {"power": power, "brightness": brightness},
        "capabilities": [
            {"key": "power", "data_type": "boolean"},
            {"key": "brightness", "data_type": "number", "min": 0, "max": 100},
        ],
    }


def _ac(*, power: bool = False, mode: str = "cool", online: int = 1) -> dict[str, Any]:
    return {
        "device_id": "dev-ac-living",
        "room_id": "room-living",
        "type_id": "ac_wall",
        "online": online,
        "state": {"power": power, "mode": mode, "target_temp": 26},
        "capabilities": [
            {"key": "power", "data_type": "boolean"},
            {"key": "mode", "data_type": "enum", "options": ["cool", "heat", "dry", "fan"]},
            {"key": "target_temp", "data_type": "number", "min": 16, "max": 30},
        ],
    }


def _sensor(*, humidity: float = 60, illuminance: float = 500, occupancy: bool = True) -> dict[str, Any]:
    return {
        "device_id": "dev-sensor-living",
        "room_id": "room-living",
        "type_id": "env_sensor",
        "online": 1,
        "state": {"power": True},
        "capabilities": [{"key": "power", "data_type": "boolean", "writable": False}],
    }


def _env(*, humidity: float = 60, illuminance: float = 500, occupancy: bool = True, smoke: bool = False) -> dict[str, Any]:
    return {
        "room_id": "room-living",
        "temp": 28.0,
        "humidity": humidity,
        "illuminance": illuminance,
        "occupancy": occupancy,
        "smoke": smoke,
    }


def test_low_light_and_occupied_lights_up_in_window() -> None:
    engine = AdaptiveEngine()
    actions = engine.evaluate_room(
        _env(illuminance=40),
        {},
        devices=[_light(), _ac()],
        now=NOW,
    )
    assert [a["capability"] for a in actions] == ["power", "brightness"]
    assert actions[0]["value"] is True
    assert actions[1]["value"] == 60
    assert all(a["priority"] == 60 and a["rule"] == "E1-R1" for a in actions)


def test_daytime_and_custom_window_disable_lighting_rule() -> None:
    engine = AdaptiveEngine()
    noon = NOW.replace(hour=12)
    assert engine.evaluate_room(_env(illuminance=40), {}, devices=[_light()], now=noon) == []
    # 置空窗口列表表示全天生效
    all_day = engine.evaluate_room(_env(illuminance=40), {"light_window_hours": []}, devices=[_light()], now=noon)
    assert [a["capability"] for a in all_day] == ["power", "brightness"]


def test_high_humidity_switches_ac_to_dry_but_not_in_heat_mode() -> None:
    engine = AdaptiveEngine()
    actions = engine.evaluate_room(_env(humidity=86, illuminance=600), {}, devices=[_ac()], now=NOW)
    assert actions == [
        {
            "deviceId": "dev-ac-living",
            "capability": "mode",
            "value": "dry",
            "rule": "E1-R2",
            "priority": 90,
            "reason": "湿度 86% 高于 80%，切换除湿模式",
        }
    ]
    # 冬季制热中不切除湿，避免与温控目标冲突
    assert engine.evaluate_room(_env(humidity=86), {}, devices=[_ac(mode="heat")], now=NOW) == []
    # 离线空调不下发
    assert engine.evaluate_room(_env(humidity=86), {}, devices=[_ac(online=0)], now=NOW) == []


def test_unoccupied_energy_saving_after_configured_minutes() -> None:
    engine = AdaptiveEngine()
    devices = [_light(power=True, brightness=80), _ac(power=True)]
    first = engine.evaluate_room(_env(occupancy=False, humidity=90), {}, devices=devices, now=NOW)
    assert first == []  # 刚无人，先记起始时刻，且抑制除湿
    later = engine.evaluate_room(
        _env(occupancy=False, humidity=90),
        {"unoccupied_off_minutes": 10},
        devices=devices,
        now=NOW + timedelta(minutes=11),
    )
    assert {a["deviceId"] for a in later} == {"dev-light-living", "dev-ac-living"}
    assert all(a["rule"] == "E1-R3" and a["priority"] == 30 and a["value"] is False for a in later)


def test_manual_override_blocks_all_rules_until_released() -> None:
    engine = AdaptiveEngine(override_minutes=30)
    engine.mark_manual_override("room-living")
    assert engine.evaluate_room(_env(illuminance=10, humidity=95), {}, devices=[_light(), _ac()], now=NOW) == []
    engine.release_manual_override("room-living")
    assert engine.evaluate_room(_env(illuminance=10), {}, devices=[_light()], now=NOW) != []


def test_smoke_interlock_has_highest_priority() -> None:
    engine = AdaptiveEngine()
    actions = engine.evaluate_room(
        _env(illuminance=10, humidity=95, smoke=True),
        {},
        devices=[_light(power=True), _ac(power=True)],
        now=NOW,
    )
    assert {a["rule"] for a in actions} == {"E1-R5"}
    assert all(a["priority"] == 100 and a["value"] is False for a in actions)


def test_thresholds_are_configurable_and_noop_state_is_skipped() -> None:
    engine = AdaptiveEngine()
    # 阈值调低到 50 lux 后，300 lux 属于“够亮”，不再补光
    assert engine.evaluate_room(_env(illuminance=300), {"low_light_lux": 50}, devices=[_light()], now=NOW) == []
    # 已处于目标状态（开灯 + 亮度 60）不重复下发
    assert engine.evaluate_room(_env(illuminance=40), {}, devices=[_light(power=True, brightness=60)], now=NOW) == []


def test_humidity_beats_light_priority_ordering() -> None:
    engine = AdaptiveEngine()
    actions = engine.evaluate_room(_env(humidity=85, illuminance=30), {}, devices=[_light(), _ac()], now=NOW)
    priorities = [a["priority"] for a in actions]
    assert priorities == sorted(priorities, reverse=True)
    assert actions[0]["rule"] == "E1-R2" and actions[0]["priority"] == 90
    assert {a["rule"] for a in actions[1:]} == {"E1-R1"}


def test_missing_devices_returns_empty() -> None:
    assert AdaptiveEngine().evaluate_room(_env(illuminance=10), {}, devices=None, now=NOW) == []
