"""
API 模块 - 轻量化路由层

包含：
- rest.py: REST API 路由 (/download, /upload, /get_ip)
- websocket.py: WebSocket 路由 (连接管理)
- utils/: 网络工具函数
"""

from .rest import router as rest_router
from .websocket import router as ws_router, ws_manager

__all__ = [
    "rest_router",
    "ws_router",
    "ws_manager",
]
