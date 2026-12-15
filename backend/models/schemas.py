"""统一契约数据模型（v3.0 用电安全聚焦版，对应 docs/api-contract.md）。"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Generic, Literal, TypeVar
from pydantic import BaseModel, Field, model_validator

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    code: int = 0
    message: str = "ok"
    data: T | None = None


class CapabilityMeta(BaseModel):
    key: str
    label: str
    data_type: Literal["boolean", "number", "enum", "string"]
    writable: bool = True
    min: float | None = None
    max: float | None = None
    step: float | None = None
    unit: str | None = None
    options: list[str] | None = None

    @model_validator(mode="after")
    def _validate_metadata(self) -> "CapabilityMeta":
        """F2 异常流程 E1：数值型能力必须声明合法范围，枚举型必须声明选项。"""
        if self.data_type == "number":
            if self.min is None or self.max is None:
                raise ValueError(f"数值型能力 {self.key} 必须同时声明 min 与 max")
            if self.min >= self.max:
                raise ValueError(f"数值型能力 {self.key} 的范围非法：min 必须小于 max")
            if self.step is not None and self.step <= 0:
                raise ValueError(f"数值型能力 {self.key} 的 step 必须大于 0")
        if self.data_type == "enum" and not self.options:
            raise ValueError(f"枚举型能力 {self.key} 必须声明 options")
        return self


class FurnitureTypeSchema(BaseModel):
    type_id: str
    name: str
    category: str
    is_smart: bool = False
    rated_power_w: float = 0.0
    is_high_power: bool = False
    power_priority: int = 5
    default_size: dict[str, float] = Field(default_factory=dict)
    icon: str = ""
    preview_image: str = ""
    capabilities: list[CapabilityMeta] = Field(default_factory=list)


class DeviceCommandRequest(BaseModel):
    deviceId: str
    capability: str
    value: Any
    requestId: str


class DeviceCommandResult(BaseModel):
    requestId: str
    deviceId: str
    status: Literal["success", "failed", "timeout", "offline", "power_blocked"]
    retries: int = 0
    state: dict[str, Any] = Field(default_factory=dict)
    current_power_w: float = 0.0
    manual_override_until: datetime | None = None
    suggested_delay_ms: int | None = None
    error: str | None = None


class PowerSafetyConfig(BaseModel):
    max_total_power_w: float = 8000.0
    warn_ratio: float = 0.8
    high_power_threshold_w: float = 1000.0
    max_concurrent_high_power: int = 2
    stagger_interval_ms: int = 3000
    unattended_cutoff_minutes: int = 15
    circuit_limits: dict[str, float] = Field(
        default_factory=lambda: {"kitchen": 4000.0, "ac": 5000.0, "general": 3000.0}
    )


class CircuitLoad(BaseModel):
    circuit: str
    current_power_w: float
    limit_power_w: float
    load_ratio: float
    status: Literal["normal", "warning", "overload"]
    active_devices: list[str] = Field(default_factory=list)


class PowerLoadSummary(BaseModel):
    total_power_w: float
    max_total_power_w: float
    load_ratio: float
    status: Literal["normal", "warning", "overload"]
    active_high_power_count: int
    max_concurrent_high_power: int
    circuits: list[CircuitLoad] = Field(default_factory=list)


class PowerCheckResult(BaseModel):
    allowed: bool
    reason: str
    projected_total_power_w: float
    projected_circuit_power_w: float
    suggested_delay_ms: int | None = None
    conflict_devices: list[str] = Field(default_factory=list)
