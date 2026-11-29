"""M8.1 动态温控策略与 M6.1 元数据校验基础单元测试（归属：组员 2）。"""

from backend.control.validator import CommandValidator
from backend.models.schemas import CapabilityMeta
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
