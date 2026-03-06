"""
Services 模块 - 纯业务逻辑层

包含：
- device_service.py: 设备命名和信息服务
- discovery_service.py: 局域网发现服务
- transfer_service.py: 传输会话管理服务

约束：Services 层代码绝对不能导入 FastAPI 的 Request、WebSocket 或 Response 对象。
"""

from .device_service import (
    NAMES,
    get_available_names,
    get_device_name,
    get_next_device_name,
)
from .discovery_service import (
    DiscoveryService,
    DiscoveredDevice,
    DISCOVERY_PORT,
    BROADCAST_INTERVAL,
)
from .transfer_service import (
    TransferService,
    transfer_service,
)

__all__ = [
    # device_service
    "NAMES",
    "get_available_names",
    "get_device_name",
    "get_next_device_name",
    # discovery_service
    "DiscoveryService",
    "DiscoveredDevice",
    "DISCOVERY_PORT",
    "BROADCAST_INTERVAL",
    # transfer_service
    "TransferService",
    "transfer_service",
]
