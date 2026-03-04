"""
传输会话管理模块

管理所有文件传输会话的生命周期。
"""

import asyncio
from typing import Dict, Optional, Any
from dataclasses import dataclass, field
from datetime import datetime, timedelta


@dataclass
class TransferSession:
    """文件传输会话"""

    session_id: str
    sender_id: str
    target_id: str
    files: list  # [{"id": str, "name": str, "size": int}, ...]
    save_dir: Optional[str] = None
    status: str = "pending"  # pending/active/completed/failed
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    def is_timeout(self, timeout_seconds: int = 3600) -> bool:
        """检查会话是否超时"""
        return datetime.now() - self.created_at > timedelta(seconds=timeout_seconds)

    def mark_active(self):
        """标记为活跃状态"""
        self.status = "active"
        self.updated_at = datetime.now()

    def mark_completed(self):
        """标记为完成"""
        self.status = "completed"
        self.updated_at = datetime.now()

    def mark_failed(self):
        """标记为失败"""
        self.status = "failed"
        self.updated_at = datetime.now()


class TransferManager:
    """
    传输会话管理器

    负责：
    - 创建和管理传输会话
    - 清理超时会话
    - 提供会话查询接口
    """

    def __init__(self, session_timeout: int = 3600):
        """
        Args:
            session_timeout: 会话超时时间（秒），默认 1 小时
        """
        self.sessions: Dict[str, TransferSession] = {}
        self.session_timeout = session_timeout

    def create_session(
        self, session_id: str, sender_id: str, target_id: str, files: list
    ) -> TransferSession:
        """创建新的传输会话"""
        session = TransferSession(
            session_id=session_id, sender_id=sender_id, target_id=target_id, files=files
        )
        self.sessions[session_id] = session
        return session

    def get_session(self, session_id: str) -> Optional[TransferSession]:
        """获取会话"""
        return self.sessions.get(session_id)

    def get_session_dict(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        获取会话的字典形式（兼容旧代码）

        旧代码使用: transfer_sessions[session_id]["sender"]
        新代码使用: transfer_manager.get_session(session_id).sender_id
        """
        session = self.get_session(session_id)
        if session is None:
            return None

        return {
            "sender": session.sender_id,
            "target": session.target_id,
            "files": session.files,
            "save_dir": session.save_dir,
        }

    def update_session(self, session_id: str, **kwargs):
        """更新会话信息"""
        session = self.get_session(session_id)
        if session:
            for key, value in kwargs.items():
                if hasattr(session, key):
                    setattr(session, key, value)
            session.updated_at = datetime.now()

    def remove_session(self, session_id: str):
        """移除会话"""
        if session_id in self.sessions:
            del self.sessions[session_id]

    def cleanup_timeout(self):
        """清理超时会话"""
        timeout_sessions = [
            sid
            for sid, session in self.sessions.items()
            if session.is_timeout(self.session_timeout)
        ]

        for session_id in timeout_sessions:
            self.remove_session(session_id)

        return len(timeout_sessions)

    def get_active_sessions(self) -> list:
        """获取所有活跃会话"""
        return [
            sid for sid, session in self.sessions.items() if session.status == "active"
        ]


# 全局单例
transfer_manager = TransferManager()

# ============ 向后兼容层 ============
# 旧代码直接操作全局字典，这里提供一个兼容接口
# 格式: { session_id: { "sender": id, "target": id, "files": [...], "save_dir": str_or_None } }
from typing import Dict, Any

transfer_sessions: Dict[str, Any] = {}


def get_session(session_id: str) -> Optional[Dict[str, Any]]:
    """获取会话兼容格式（dict）"""
    return transfer_sessions.get(session_id)


def create_session(
    session_id: str, sender_id: str, target_id: str, files: list, save_dir: str = None
):
    """创建会话兼容格式"""
    transfer_sessions[session_id] = {
        "sender": sender_id,
        "target": target_id,
        "files": files,
        "save_dir": save_dir,
    }


def update_session(session_id: str, **kwargs):
    """更新会话"""
    if session_id in transfer_sessions:
        transfer_sessions[session_id].update(kwargs)


def remove_session(session_id: str):
    """删除会话"""
    if session_id in transfer_sessions:
        del transfer_sessions[session_id]
