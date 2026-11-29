"""M6.1 指令元数据校验器（归属：组员 1）。"""

from typing import Any
from backend.models.schemas import CapabilityMeta


class CommandValidator:
    """严格基于设备能力的元数据配置校验指令参数，避免硬编码设备类型分支。"""

    def validate(self, capabilities: list[CapabilityMeta], capability_key: str, value: Any) -> tuple[bool, str | None]:
        meta = next((c for c in capabilities if c.key == capability_key), None)
        if meta is None:
            return False, f"设备不支持能力: {capability_key}"
        if not meta.writable:
            return False, f"能力 {capability_key} 为只读属性，禁止写入"
        if meta.data_type == "boolean" and not isinstance(value, bool):
            return False, f"能力 {capability_key} 需要布尔值"
        if meta.data_type == "number":
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                return False, f"能力 {capability_key} 需要数值类型"
            if meta.min is not None and value < meta.min:
                return False, f"能力 {capability_key} 小于最小值 {meta.min}"
            if meta.max is not None and value > meta.max:
                return False, f"能力 {capability_key} 大于最大值 {meta.max}"
        if meta.data_type == "enum" and meta.options and value not in meta.options:
            return False, f"能力 {capability_key} 取值必须为 {meta.options} 之一"
        return True, None
