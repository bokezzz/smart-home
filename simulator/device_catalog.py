"""M10.1 虚拟设备目录（类型元数据 + 演示设备实例，归属：组员 2）。

模拟器自身必须能独立回答"有哪些设备、额定功率多少、支持哪些能力"，
不能每一次执行都回查后端数据库（AGENTS.md 第 2 节：设备层只回答"能不能做"）。
因此这里内置一份与 `sql/seed_demo.sql` 对齐的目录：

    - `DEVICE_TYPES`：8 种电器类型的能力规格与功率模型（配置驱动，新增电器只改这里）；
    - `DEVICES`：种子数据中的 10 台设备及其初始状态 + 所属房间。

功率模型 `power_model` 的取值：
    rated       开机即满额定功率（电烤箱 / 热水器 / 空调制冷）
    brightness  按亮度比例折算（灯：brightness/100 × 额定）
    heat_level  按档位分档折算（电磁炉：≤3 档 50%、≤6 档 75%、≥7 档 100%）
    space_level 按低/高档折算（电暖器：low 60%、high 100%）
    standby     待机零功率（窗帘电机只在运行时耗电）
    always_on   常电小功率（环境传感器）

注意：`heat_level=7 → 2200W` 是种子数据过载演示的关键——厨房回路
`dev-cooker-1`(2200W) + `dev-oven-1`(2000W) = 4200W > kitchen 回路上限 4000W。
"""

from __future__ import annotations

from typing import Any

#: 能力规格：`type` ∈ bool | number | enum；number 带 min/max/step，enum 带 options。
DEVICE_TYPES: dict[str, dict[str, Any]] = {
    "light_ceiling": {
        "name": "吸顶灯",
        "rated_power_w": 36.0,
        "power_model": "brightness",
        "capabilities": {
            "power": {"type": "bool"},
            "brightness": {"type": "number", "min": 0, "max": 100, "step": 5},
            "color_temp": {"type": "number", "min": 2700, "max": 6500, "step": 100},
        },
    },
    "curtain_motor": {
        "name": "电动窗帘",
        "rated_power_w": 45.0,
        "power_model": "standby",
        "capabilities": {
            "position": {"type": "number", "min": 0, "max": 100, "step": 5},
        },
    },
    "ac_wall": {
        "name": "变频空调",
        "rated_power_w": 1800.0,
        "power_model": "rated",
        "capabilities": {
            "power": {"type": "bool"},
            "mode": {"type": "enum", "options": ["cool", "heat", "dry", "fan"]},
            "target_temp": {"type": "number", "min": 16, "max": 30, "step": 1},
            "fan_speed": {"type": "enum", "options": ["auto", "low", "mid", "high"]},
        },
    },
    "induction_cooker": {
        "name": "电磁炉",
        "rated_power_w": 2200.0,
        "power_model": "heat_level",
        "capabilities": {
            "power": {"type": "bool"},
            "heat_level": {"type": "number", "min": 1, "max": 9, "step": 1},
        },
    },
    "electric_oven": {
        "name": "电烤箱",
        "rated_power_w": 2000.0,
        "power_model": "rated",
        "capabilities": {
            "power": {"type": "bool"},
            "bake_temp": {"type": "number", "min": 60, "max": 230, "step": 5},
        },
    },
    "water_heater": {
        "name": "电热水器",
        "rated_power_w": 2200.0,
        "power_model": "rated",
        "capabilities": {
            "power": {"type": "bool"},
            "water_temp": {"type": "number", "min": 35, "max": 75, "step": 1},
        },
    },
    "space_heater": {
        "name": "电暖器",
        "rated_power_w": 1500.0,
        "power_model": "space_level",
        "capabilities": {
            "power": {"type": "bool"},
            "level": {"type": "enum", "options": ["low", "high"]},
        },
    },
    "env_sensor": {
        "name": "环境传感器",
        "rated_power_w": 2.0,
        "power_model": "always_on",
        "read_only": True,
        "capabilities": {
            "temp": {"type": "number", "min": -20, "max": 60, "step": 0.1},
            "humidity": {"type": "number", "min": 0, "max": 100, "step": 1},
            "illuminance": {"type": "number", "min": 0, "max": 2000, "step": 1},
            "occupancy": {"type": "bool"},
        },
    },
}

#: 演示设备实例（与 sql/seed_demo.sql 的 devices 表一致）
DEVICES: dict[str, dict[str, Any]] = {
    "dev-light-living": {
        "type_id": "light_ceiling",
        "room_id": "room-living",
        "initial_state": {"power": True, "brightness": 80, "color_temp": 4200},
    },
    "dev-curtain-living": {
        "type_id": "curtain_motor",
        "room_id": "room-living",
        "initial_state": {"position": 80},
    },
    "dev-ac-living": {
        "type_id": "ac_wall",
        "room_id": "room-living",
        "initial_state": {"power": False, "mode": "cool", "target_temp": 26, "fan_speed": "auto"},
    },
    "dev-sensor-living": {
        "type_id": "env_sensor",
        "room_id": "room-living",
        "initial_state": {"temp": 28.5, "humidity": 68.0, "illuminance": 240.0, "occupancy": True},
    },
    "dev-cooker-1": {
        "type_id": "induction_cooker",
        "room_id": "room-kitchen",
        "initial_state": {"power": True, "heat_level": 7},
    },
    "dev-oven-1": {
        "type_id": "electric_oven",
        "room_id": "room-kitchen",
        "initial_state": {"power": False, "bake_temp": 180},
    },
    "dev-heater-bath": {
        "type_id": "water_heater",
        "room_id": "room-bath",
        "initial_state": {"power": False, "water_temp": 55},
    },
    "dev-ac-master": {
        "type_id": "ac_wall",
        "room_id": "room-master",
        "initial_state": {"power": False, "mode": "cool", "target_temp": 26, "fan_speed": "auto"},
    },
    "dev-light-master": {
        "type_id": "light_ceiling",
        "room_id": "room-master",
        "initial_state": {"power": False, "brightness": 60, "color_temp": 4200},
    },
    "dev-radiator-study": {
        "type_id": "space_heater",
        "room_id": "room-study",
        "initial_state": {"power": False, "level": "high"},
    },
}


def rated_power_of(type_id: str) -> float:
    return float(DEVICE_TYPES.get(type_id, {}).get("rated_power_w", 0.0))


def room_of(device_id: str) -> str | None:
    meta = DEVICES.get(device_id)
    return None if meta is None else str(meta["room_id"])


def sensor_rooms() -> dict[str, str]:
    """返回 `{sensor_device_id: room_id}`，供环境上报时回填传感器设备状态。"""
    return {
        device_id: str(meta["room_id"])
        for device_id, meta in DEVICES.items()
        if meta["type_id"] == "env_sensor"
    }
