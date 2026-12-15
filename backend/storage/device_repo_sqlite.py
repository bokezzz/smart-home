"""兼容重导出：M5.2 正式 SQLite 实现已并入 ``backend/storage/device_repo.py``。

早期为避免组员 1 / 组员 2 并行修改 ``device_repo.py`` 产生冲突，曾由组员 2 在本文件
提供临时实现；现按分工约定完成合并。保留本模块仅为兼容既有导入（``strategy_routes`` /
``internal_routes`` / 单元测试），新代码请直接从 ``backend.storage.device_repo`` 导入。
"""

from backend.storage.device_repo import (
    DEFAULT_ADAPTIVE_CONFIG,
    DEFAULT_POWER_SAFETY_CONFIG,
    DeviceStateRepository,
    RuleConfigRepository,
    SQLiteDeviceStateRepository,
    SQLiteRuleConfigRepository,
    utc_now_iso,
)

__all__ = [
    "DEFAULT_ADAPTIVE_CONFIG",
    "DEFAULT_POWER_SAFETY_CONFIG",
    "DeviceStateRepository",
    "RuleConfigRepository",
    "SQLiteDeviceStateRepository",
    "SQLiteRuleConfigRepository",
    "utc_now_iso",
]
