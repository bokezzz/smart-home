"""M8.1 动态温控、M8.2 场景编排、M9 高危确认令牌 单元测试（归属：组员 2）。

覆盖评审 R05（过渡季分支漏判 + 阈值可配置）与 R06（高危意图识别 + 令牌 TTL/归属）。
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any

from backend.control.dispatcher import CommandDispatcher
from backend.control.gateway import MockDeviceGateway
from backend.control.validator import CommandValidator
from backend.models.schemas import PowerSafetyConfig
from backend.strategy.scene_engine import SceneEngine
from backend.strategy.safety_guard import HighRiskCommandGuard, PowerSafetyGuard
from backend.strategy.thermal_policy import DynamicThermalPolicy

CAPS_AC: list[dict[str, Any]] = [
    {"key": "power", "label": "开关", "data_type": "boolean"},
    {"key": "mode", "label": "模式", "data_type": "enum", "options": ["cool", "heat", "dry", "fan"]},
    {"key": "target_temp", "label": "目标温度", "data_type": "number", "min": 16, "max": 30},
]
CAPS_LIGHT: list[dict[str, Any]] = [
    {"key": "power", "label": "开关", "data_type": "boolean"},
    {"key": "brightness", "label": "亮度", "data_type": "number", "min": 0, "max": 100},
]
CAPS_CURTAIN: list[dict[str, Any]] = [
    {"key": "position", "label": "开合度", "data_type": "number", "min": 0, "max": 100},
]
CAPS_HEATER: list[dict[str, Any]] = [
    {"key": "power", "label": "开关", "data_type": "boolean"},
    {"key": "heat_level", "label": "档位", "data_type": "number", "min": 1, "max": 8},
]


def _devices() -> dict[str, dict[str, Any]]:
    return {
        "dev-ac-living": {
            "device_id": "dev-ac-living",
            "room_id": "room-living",
            "type_id": "ac_wall",
            "circuit": "ac",
            "rated_power_w": 1800.0,
            "is_high_power": True,
            "current_power_w": 0.0,
            "state": {"power": False},
            "capabilities": CAPS_AC,
        },
        "dev-light-living": {
            "device_id": "dev-light-living",
            "room_id": "room-living",
            "type_id": "light_ceiling",
            "circuit": "general",
            "rated_power_w": 36.0,
            "is_high_power": False,
            "current_power_w": 0.0,
            "state": {"power": False},
            "capabilities": CAPS_LIGHT,
        },
        "dev-curtain-living": {
            "device_id": "dev-curtain-living",
            "room_id": "room-living",
            "type_id": "curtain_motor",
            "circuit": "general",
            "rated_power_w": 45.0,
            "is_high_power": False,
            "current_power_w": 0.0,
            "state": {"position": 0},
            "capabilities": CAPS_CURTAIN,
        },
        "dev-heater-bath": {
            "device_id": "dev-heater-bath",
            "room_id": "room-bath",
            "type_id": "water_heater",
            "circuit": "general",
            "rated_power_w": 2200.0,
            "is_high_power": True,
            "current_power_w": 0.0,
            "state": {"power": False},
            "capabilities": CAPS_HEATER,
        },
    }


def _scene_return_home() -> dict[str, Any]:
    return {
        "scene_id": "scene-home",
        "name": "回家模式",
        "use_dynamic_thermal": True,
        "auto_stagger_high_power": True,
        "actions": [
            {"deviceId": "dev-light-living", "capability": "power", "value": True, "delay_ms": 0},
            {"deviceId": "dev-curtain-living", "capability": "position", "value": 100, "delay_ms": 0},
            {"deviceId": "dev-ac-living", "capability": "power", "value": True, "delay_ms": 0},
            {"deviceId": "dev-heater-bath", "capability": "power", "value": True, "delay_ms": 0},
        ],
    }


def _env(temp: float, humidity: float = 60.0) -> dict[str, Any]:
    return {
        "season": "summer",
        "outdoor_temp": 34.0,
        "rooms": [{"room_id": "room-living", "temp": temp, "humidity": humidity}],
    }


def _power_config() -> PowerSafetyConfig:
    return PowerSafetyConfig(
        max_total_power_w=8000.0,
        high_power_threshold_w=1000.0,
        max_concurrent_high_power=2,
        stagger_interval_ms=3000,
        circuit_limits={"kitchen": 4000.0, "ac": 5000.0, "general": 3000.0},
    )


def _engine(sleeps: list[float]) -> SceneEngine:
    async def _record_sleep(seconds: float) -> None:
        sleeps.append(seconds)

    return SceneEngine(
        dispatcher=CommandDispatcher(MockDeviceGateway(), CommandValidator(), max_retries=0),
        thermal_policy=DynamicThermalPolicy(),
        power_guard=PowerSafetyGuard(),
        sleep_fn=_record_sleep,
    )


# ---------------------------------------------------------------------------
# R05 动态温控
# ---------------------------------------------------------------------------

def test_autumn_hot_outdoor_uses_cooling_not_heating() -> None:
    decision = DynamicThermalPolicy().evaluate(
        season="autumn", indoor_temp=30.0, outdoor_temp=29.0, humidity=60.0
    )
    assert decision.should_run_ac is True
    assert decision.mode == "cool"
    assert decision.target_temp == 26
    assert "秋老虎" in decision.reasoning


def test_autumn_cold_outdoor_uses_heating() -> None:
    decision = DynamicThermalPolicy().evaluate(
        season="autumn", indoor_temp=16.0, outdoor_temp=12.0, humidity=50.0
    )
    assert decision.should_run_ac is True
    assert decision.mode == "heat"
    assert decision.target_temp == 20
    assert "偏冷" in decision.reasoning


def test_spring_mild_outdoor_still_advises_ventilation() -> None:
    decision = DynamicThermalPolicy().evaluate(
        season="spring", indoor_temp=23.0, outdoor_temp=21.0, humidity=55.0
    )
    assert decision.should_run_ac is False
    assert decision.mode == "ventilation_advice"


def test_thermal_thresholds_injected_from_rules() -> None:
    rules = {
        "thermal": {
            "summer_min": 22.0,
            "summer_max": 26.0,
            "summer_base": 24.0,
            "high_humidity_pct": 80.0,
            "hysteresis": 0.5,
        }
    }
    policy = DynamicThermalPolicy.from_rules(rules)
    assert policy.describe()["hysteresis"] == 0.5
    decision = policy.evaluate(season="summer", indoor_temp=27.0, outdoor_temp=33.0, humidity=60.0)
    assert decision.target_temp == 24
    assert "22~26" in decision.reasoning
    assert "24℃" in decision.reasoning


def test_thermal_rules_tolerate_bad_and_unknown_values() -> None:
    policy = DynamicThermalPolicy.from_rules({"thermal": {"summer_base": "abc", "unknown_key": 1}})
    assert policy.describe()["summer_base"] == 26.0
    assert "unknown_key" not in policy.describe()


def test_sleep_mode_and_custom_band_shift_target() -> None:
    policy = DynamicThermalPolicy.from_rules({"thermal": {"summer_min": 23.0, "summer_max": 27.0}})
    awake = policy.evaluate(season="summer", indoor_temp=28.0, outdoor_temp=32.0, humidity=50.0)
    asleep = policy.evaluate(
        season="summer", indoor_temp=28.0, outdoor_temp=32.0, humidity=50.0, is_sleep_mode=True
    )
    assert asleep.target_temp == awake.target_temp + 1
    assert "睡眠模式" in asleep.reasoning


# ---------------------------------------------------------------------------
# R06 高危意图识别与确认令牌
# ---------------------------------------------------------------------------

def test_dangerous_intent_by_keyword_and_semantics() -> None:
    guard = HighRiskCommandGuard()
    hit, reason = guard.is_dangerous("把全屋电器都关了吧")
    assert hit is True and "全屋" in reason
    assert guard.is_dangerous(parsed_quad={"action": "off", "scope": "whole_home"})[0] is True
    assert guard.is_dangerous(parsed_quad={"action": "off", "targets": ["a", "b", "c"]})[0] is True
    assert guard.is_dangerous("把客厅灯关掉")[0] is False
    assert guard.is_dangerous(parsed_quad={"action": "off", "scope": "room", "targets": ["a"]})[0] is False


def test_confirm_token_requires_owner_and_valid_ttl() -> None:
    guard = HighRiskCommandGuard(ttl_seconds=120)
    t0 = datetime(2026, 12, 14, 10, 0, 0, tzinfo=timezone.utc)
    token = guard.create_confirm_token("u-home", intent="关闭全屋", now=t0)

    assert guard.consume_confirm_token(token, "u-guest", intent="关闭全屋", now=t0)[0] is False
    assert guard.consume_confirm_token(token, "u-home", intent="关闭全屋", now=t0 + timedelta(seconds=121))[0] is False

    token2 = guard.create_confirm_token("u-home", intent="关闭全屋", now=t0)
    assert guard.consume_confirm_token(token2, "u-home", intent="关闭全屋", now=t0 + timedelta(seconds=1)) == (True, "ok")
    reused, msg = guard.consume_confirm_token(token2, "u-home", intent="关闭全屋", now=t0 + timedelta(seconds=2))
    assert reused is False and "已被使用" in msg


def test_confirm_token_intent_mismatch_and_purge() -> None:
    guard = HighRiskCommandGuard(ttl_seconds=120)
    t0 = datetime(2026, 12, 14, 10, 0, 0, tzinfo=timezone.utc)
    token = guard.create_confirm_token("u-home", intent="关闭全屋", now=t0)
    ok, msg = guard.consume_confirm_token(token, "u-home", intent="关闭厨房", now=t0)
    assert ok is False and "意图不匹配" in msg

    for _ in range(3):
        guard.create_confirm_token("u-home", intent="关闭全屋", now=t0)
    assert guard.pending_count() == 4
    guard.create_confirm_token("u-home", intent="关闭全屋", now=t0 + timedelta(seconds=200))
    assert guard.pending_count() == 1


# ---------------------------------------------------------------------------
# M8.2 场景编排
# ---------------------------------------------------------------------------

def test_scene_applies_thermal_then_staggers_high_power() -> None:
    sleeps: list[float] = []
    engine = _engine(sleeps)
    result = asyncio.run(
        engine.trigger_scene(_scene_return_home(), _env(31.0, 75.0), _devices(), _power_config())
    )

    assert result["scene_id"] == "scene-home"
    assert result["thermal"]["mode"] == "cool"
    assert result["thermal"]["target_temp"] == 25
    assert result["summary"]["failed"] == 0

    by_key = {(a["deviceId"], a["capability"], a["value"]): a for a in result["actions"]}
    assert by_key[("dev-ac-living", "target_temp", 25)]["status"] == "success"
    assert by_key[("dev-ac-living", "mode", "cool")]["status"] == "success"
    assert by_key[("dev-heater-bath", "power", True)]["delay_ms"] == 3000
    assert by_key[("dev-ac-living", "power", True)]["delay_ms"] == 0
    assert sleeps == [3.0]
    assert "错峰" in result["reasoning"]
    assert "夏季舒适区间" in result["reasoning"]


def test_scene_skips_ac_when_room_already_comfortable() -> None:
    sleeps: list[float] = []
    engine = _engine(sleeps)
    result = asyncio.run(
        engine.trigger_scene(_scene_return_home(), _env(24.0, 55.0), _devices(), _power_config())
    )

    ac_power = next(a for a in result["actions"] if a["deviceId"] == "dev-ac-living" and a["capability"] == "power")
    assert ac_power["status"] == "skipped"
    assert "舒适滞回区间" in str(ac_power["error"])
    assert not any(a["capability"] in {"target_temp", "mode"} for a in result["actions"])
    assert result["summary"]["skipped"] == 1


def test_scene_reports_unknown_device_without_crashing() -> None:
    scene = {
        "scene_id": "scene-x",
        "name": "异常场景",
        "auto_stagger_high_power": False,
        "actions": [{"deviceId": "ghost-device", "capability": "power", "value": True}],
    }
    sleeps: list[float] = []
    result = asyncio.run(_engine(sleeps).trigger_scene(scene, _env(28.0), _devices(), _power_config()))
    assert result["summary"]["failed"] == 1
    assert "不存在" in str(result["actions"][0]["error"])


def test_scene_without_stagger_keeps_declared_delays() -> None:
    scene = {
        "scene_id": "scene-sleep",
        "name": "睡眠模式",
        "use_dynamic_thermal": False,
        "auto_stagger_high_power": False,
        "actions": [
            {"deviceId": "dev-light-living", "capability": "power", "value": False, "delay_ms": 0},
            {"deviceId": "dev-ac-living", "capability": "mode", "value": "cool", "delay_ms": 1500},
        ],
    }
    sleeps: list[float] = []
    result = asyncio.run(_engine(sleeps).trigger_scene(scene, _env(27.0), _devices(), _power_config()))
    assert result["actions"][1]["delay_ms"] == 1500
    assert sleeps == [1.5]
    assert result["summary"]["success"] == 2
