"""统一契约数据模型（对应 docs/api-contract.md）。"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Generic, Literal, TypeVar
from pydantic import BaseModel, Field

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


class FurnitureTypeSchema(BaseModel):
    type_id: str
    name: str
    category: str
    is_smart: bool = False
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
    status: Literal["success", "failed", "timeout", "offline"]
    retries: int = 0
    state: dict[str, Any] = Field(default_factory=dict)
    manual_override_until: datetime | None = None
    error: str | None = None


class NLCommandRequest(BaseModel):
    text: str
    confirmed: bool = False
    confirm_token: str | None = None


class NLCommandResponse(BaseModel):
    parsed_quad: dict[str, Any] | None = None
    source: Literal["llm", "keyword_fallback"]
    require_confirmation: bool = False
    confirm_token: str | None = None
    executed: bool = False
    reply: str
    reasoning: str = ""
