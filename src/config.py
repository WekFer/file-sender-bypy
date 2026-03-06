"""
配置模块

只保留只读配置项。全局状态已迁移到 src/core/state.py 的 AppState 单例。
"""

# ============ 只读配置项 ============
DEBUG_MODE = True
DEFAULT_PORT = 8000

# 静态文件目录
STATIC_DIR = "src/static"

# 发现服务端口
DISCOVERY_PORT = 8765
BROADCAST_INTERVAL = 5

# 传输配置
MAX_FILES_PER_SESSION = 999
TRANSFER_TIMEOUT = 3600  # 秒
RELAY_QUEUE_MAXSIZE = 10
PROGRESS_BROADCAST_INTERVAL = 0.5  # 秒
