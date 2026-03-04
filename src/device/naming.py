"""
设备命名模块

提供设备名称管理和分配逻辑。
"""

from typing import List, Optional

# 默认设备名称列表
NAMES: List[str] = ["Alice", "Bob", "Charlie", "Dave", "Eve", "Frank"]


def get_available_names(used_names: List[str]) -> List[str]:
    """
    获取可用名称列表（排除已使用的名称）。

    Args:
        used_names: 已使用的名称列表

    Returns:
        可用名称列表
    """
    return [name for name in NAMES if name not in used_names]


def get_device_name(used_names: List[str], fallback_prefix: str = "Guest") -> str:
    """
    获取一个设备名称。

    优先使用 NAMES 列表中的名称，如果都已被使用，则生成 Guest-XXX 格式。

    Args:
        used_names: 已使用的名称列表
        fallback_prefix: 备用名称前缀

    Returns:
        设备名称
    """
    available = get_available_names(used_names)
    if available:
        return available[0]

    # 生成备用名称
    counter = 1
    while f"{fallback_prefix}-{counter:04d}" in used_names:
        counter += 1
    return f"{fallback_prefix}-{counter:04d}"
