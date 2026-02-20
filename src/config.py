import asyncio
from typing import Dict, Any

DEBUG_MODE = True
NAMES = ["Alice", "Bob", "Charlie", "Dave", "Eve", "Frank"]

# 存储正在进行的文件传输会话
# { session_id: { "sender": id, "target": id, "files": [...], "save_dir": str_or_None } }
transfer_sessions: Dict[str, Any] = {}

# 内存管道池，用于端到端直接中转 { file_id: asyncio.Queue }
relay_queues: Dict[str, asyncio.Queue] = {}

# PC本地文件映射池 { file_id: absolute_path } (用于电脑端点击选择的文件)
local_files: Dict[str, str] = {}