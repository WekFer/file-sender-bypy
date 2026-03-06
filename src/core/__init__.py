"""
Core 模块 - 底层状态与模型

包含：
- models.py: 数据模型定义
- state.py: 统一的应用状态管理
"""

from .models import (
    TransferSession,
    DiscoveredDevice,
    FileMetadata,
    DeviceConnection,
)
from .state import AppState, app_state

__all__ = [
    "TransferSession",
    "DiscoveredDevice",
    "FileMetadata",
    "DeviceConnection",
    "AppState",
    "app_state",
]
