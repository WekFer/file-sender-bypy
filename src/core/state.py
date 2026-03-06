"""
应用状态管理

统一的 AppState 单例类，接管所有全局状态。
这是项目的单一状态源（Single Source of Truth）。
"""

import asyncio
from typing import Dict, Optional, Any
from .models import TransferSession, FileMetadata, DeviceConnection


class AppState:
    """
    统一的应用状态单例

    管理以下全局状态：
    - transfer_sessions: 传输会话字典
    - local_files: 本地文件映射
    - relay_queues: 中转队列
    - active_connections: WebSocket 活跃连接
    """

    _instance: Optional["AppState"] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        # 传输会话: {session_id: TransferSession}
        self.transfer_sessions: Dict[str, TransferSession] = {}

        # 本地文件映射: {file_id: file_path}
        self.local_files: Dict[str, str] = {}

        # 中转队列: {file_id: asyncio.Queue}
        self.relay_queues: Dict[str, asyncio.Queue] = {}

        # WebSocket 活跃连接: {client_id: DeviceConnection}
        self.active_connections: Dict[str, DeviceConnection] = {}

        # WebSocket 连接对应的 websocket 对象（用于发送消息）
        self._ws_connections: Dict[str, Any] = {}

        self._initialized = True

    # ============ 传输会话管理 ============

    def create_session(
        self,
        session_id: str,
        sender_id: str,
        target_id: str,
        files: list,
        save_dir: Optional[str] = None,
    ) -> TransferSession:
        """创建传输会话"""
        session = TransferSession(
            session_id=session_id,
            sender_id=sender_id,
            target_id=target_id,
            files=files,
            save_dir=save_dir,
        )
        self.transfer_sessions[session_id] = session
        return session

    def get_session(self, session_id: str) -> Optional[TransferSession]:
        """获取传输会话"""
        return self.transfer_sessions.get(session_id)

    def get_session_dict(self, session_id: str) -> Optional[Dict[str, Any]]:
        """获取传输会话（字典格式，兼容旧接口）"""
        session = self.get_session(session_id)
        if session:
            return session.to_dict()
        return None

    def update_session(self, session_id: str, **kwargs):
        """更新传输会话"""
        session = self.get_session(session_id)
        if session:
            for key, value in kwargs.items():
                if hasattr(session, key):
                    setattr(session, key, value)

    def remove_session(self, session_id: str):
        """移除传输会话"""
        if session_id in self.transfer_sessions:
            del self.transfer_sessions[session_id]

    # ============ 文件注册管理 ============

    def register_file(self, file_id: str, file_path: str):
        """注册本地文件"""
        self.local_files[file_id] = file_path

    def get_file_path(self, file_id: str) -> Optional[str]:
        """获取文件路径"""
        return self.local_files.get(file_id)

    def unregister_file(self, file_id: str):
        """注销文件"""
        if file_id in self.local_files:
            del self.local_files[file_id]

    def is_file_registered(self, file_id: str) -> bool:
        """检查文件是否已注册"""
        return file_id in self.local_files

    # ============ Relay Queue 管理 ============

    def create_relay_queue(self, file_id: str, maxsize: int = 10) -> asyncio.Queue:
        """创建中转队列"""
        if file_id in self.relay_queues:
            return self.relay_queues[file_id]

        queue = asyncio.Queue(maxsize=maxsize)
        self.relay_queues[file_id] = queue
        return queue

    def get_relay_queue(self, file_id: str) -> Optional[asyncio.Queue]:
        """获取中转队列"""
        return self.relay_queues.get(file_id)

    def remove_relay_queue(self, file_id: str):
        """移除中转队列"""
        if file_id in self.relay_queues:
            del self.relay_queues[file_id]

    def has_relay_queue(self, file_id: str) -> bool:
        """检查中转队列是否存在"""
        return file_id in self.relay_queues

    # ============ 连接管理 ============

    def add_connection(
        self, client_id: str, name: str, device_type: str, websocket: Any
    ):
        """添加连接"""
        self.active_connections[client_id] = DeviceConnection(
            client_id=client_id, name=name, device_type=device_type
        )
        self._ws_connections[client_id] = websocket

    def remove_connection(self, client_id: str):
        """移除连接"""
        if client_id in self.active_connections:
            del self.active_connections[client_id]
        if client_id in self._ws_connections:
            del self._ws_connections[client_id]

    def get_connection(self, client_id: str) -> Optional[DeviceConnection]:
        """获取连接信息"""
        return self.active_connections.get(client_id)

    def get_websocket(self, client_id: str) -> Any:
        """获取 WebSocket 对象"""
        return self._ws_connections.get(client_id)

    def is_connected(self, client_id: str) -> bool:
        """检查是否已连接"""
        return client_id in self.active_connections

    def get_all_connections(self) -> Dict[str, DeviceConnection]:
        """获取所有连接"""
        return self.active_connections.copy()

    # ============ 批量操作 ============

    def clear_all(self):
        """清空所有状态（用于测试或重置）"""
        self.transfer_sessions.clear()
        self.local_files.clear()
        self.relay_queues.clear()
        self.active_connections.clear()
        self._ws_connections.clear()


# 全局单例
app_state = AppState()

# 保持向后兼容的全局字典接口（供旧代码迁移过渡使用）
transfer_sessions: Dict[str, Any] = {}
local_files: Dict[str, str] = {}
relay_queues: Dict[str, asyncio.Queue] = {}
