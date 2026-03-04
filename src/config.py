from typing import Dict, Any

# ============ 配置项 ============
DEBUG_MODE = True

# ============ 导入新模块（向后兼容） ============
# 设备命名
from .device.naming import NAMES, get_device_name, get_available_names

# 文件注册
from .file_registry import local_files, file_registry

# 传输会话（使用已有的 TransferManager）
from .transfer.manager import transfer_sessions, transfer_manager

# 中转队列
from .relay.queues import relay_queues
