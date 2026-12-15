"""M6.1 指令元数据校验器（归属：组员 1）。

评审 R10 整改：补齐 ``string`` 类型、非有限数值（NaN/Inf）与 ``step`` 步长校验；
所有规则均来自 ``furniture_types.capabilities_json`` 的元数据，不包含任何设备类型硬编码分支。
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from typing import Any

from backend.models.schemas import CapabilityMeta


def _as_meta(item: CapabilityMeta | dict[str, Any] | None) -> CapabilityMeta | None:
    """把仓储层读出的能力字典归一化为 ``CapabilityMeta``（非法条目直接忽略）。"""
    if isinstance(item, CapabilityMeta):
        return item
    if isinstance(item, dict):
        try:
            return CapabilityMeta(**item)
        except (TypeError, ValueError):
            return None
    return None


class CommandValidator:
    """严格基于设备能力的元数据配置校验指令参数，避免硬编码设备类型分支。"""

    def validate(
        self,
        capabilities: Iterable[CapabilityMeta | dict[str, Any]],
        capability_key: str,
        value: Any,
    ) -> tuple[bool, str | None]:
        metas = [m for m in (_as_meta(item) for item in capabilities or []) if m is not None]
        meta = next((c for c in metas if c.key == capability_key), None)
        if meta is None:
            return False, f"设备不支持能力: {capability_key}"
        if not meta.writable:
            return False, f"能力 {capability_key} 为只读属性，禁止写入"

        label = meta.label or capability_key
        unit = meta.unit or ""

        if meta.data_type == "boolean":
            if not isinstance(value, bool):
                return False, f"能力 {label} 需要布尔值"
            return True, None

        if meta.data_type == "string":
            if not isinstance(value, str):
                return False, f"能力 {label} 需要字符串"
            return True, None

        if meta.data_type == "number":
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                return False, f"能力 {label} 需要数值类型"
            if not math.isfinite(float(value)):
                return False, f"能力 {label} 需要有限数值（不允许 NaN/Inf）"
            numeric = float(value)
            if meta.min is not None and numeric < meta.min:
                return False, f"{label} {numeric:g}{unit} 小于最小值 {meta.min:g}{unit}"
            if meta.max is not None and numeric > meta.max:
                return False, f"{label} {numeric:g}{unit} 大于最大值 {meta.max:g}{unit}"
            if meta.step is not None:
                if meta.step <= 0:
                    return False, f"能力 {label} 的元数据非法：step 必须大于 0"
                base = float(meta.min) if meta.min is not None else 0.0
                steps = (numeric - base) / float(meta.step)
                if not math.isclose(steps, round(steps), rel_tol=0.0, abs_tol=1e-9):
                    return False, f"{label} 步长为 {meta.step:g}{unit}，当前值 {numeric:g}{unit} 不符合步长"
            return True, None

        if meta.data_type == "enum":
            if not meta.options:
                return False, f"能力 {label} 的元数据非法：未配置可选枚举值"
            if value not in meta.options:
                return False, f"{label} 取值必须为 {meta.options} 之一"
            return True, None

        return False, f"能力 {label} 的元数据类型未知"
