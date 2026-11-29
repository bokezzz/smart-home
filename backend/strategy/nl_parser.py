"""M9.1 E3 双通道自然语言意图解析器（归属：组员 2）。

优先调用大模型解析为 {room, device, capability, value} 四元组；
大模型超时或不可用时无感降级为本地关键词/正则匹配。
"""

from __future__ import annotations

from typing import Any


class NLIntentParser:
    async def parse(self, text: str, devices_context: list[dict[str, Any]]) -> tuple[dict[str, Any] | None, str]:
        """返回 (parsed_quad, source)，其中 source 为 'llm' 或 'keyword_fallback'。"""
        # TODO(组员2): 优先调用 OpenAI 兼容大模型接口，超时或异常时降级至 _fallback_keyword_parse
        return self._fallback_keyword_parse(text, devices_context), "keyword_fallback"

    def _fallback_keyword_parse(self, text: str, devices_context: list[dict[str, Any]]) -> dict[str, Any] | None:
        # TODO(组员2): 实现房间/设备名匹配与温度/开关/亮度正则提取
        return None
