"""
传输服务模块

封装所有传输会话建立、本地路径映射、Relay Queue 的生命周期管理。
Services 层代码绝对不能导入 FastAPI 的 Request、WebSocket 或 Response 对象。
"""

import asyncio
import os
import uuid
from typing import Optional, Dict, Any, List, Callable, Awaitable

from ..core.state import app_state
from ..core.models import TransferSession


class TransferService:
    """
    传输服务

    负责：
    - 传输会话的创建和管理
    - 本地文件路径映射
    - Relay Queue 的生命周期管理
    - 传输进度回调
    """

    def __init__(self):
        self._progress_callbacks: List[Callable] = []

    def register_progress_callback(
        self, callback: Callable[[Dict[str, Any]], Awaitable[None]]
    ):
        """注册进度回调"""
        self._progress_callbacks.append(callback)

    async def notify_progress(self, progress_data: Dict[str, Any]):
        """通知传输进度"""
        for callback in self._progress_callbacks:
            try:
                await callback(progress_data)
            except Exception:
                pass

    # ============ 文件注册 ============

    def register_file(self, file_path: str) -> tuple[str, str]:
        """
        注册本地文件并返回 (file_id, filename)

        Args:
            file_path: 文件完整路径

        Returns:
            (file_id, filename) 元组
        """
        file_id = str(uuid.uuid4())
        filename = os.path.basename(file_path)
        app_state.register_file(file_id, file_path)
        return file_id, filename

    def register_files(self, file_paths: List[str]) -> List[Dict[str, Any]]:
        """
        批量注册文件

        Args:
            file_paths: 文件路径列表

        Returns:
            文件元数据列表 [{"id": str, "name": str}, ...]
        """
        result = []
        for fpath in file_paths:
            file_id, filename = self.register_file(fpath)
            result.append({"id": file_id, "name": filename})
        return result

    def get_file_path(self, file_id: str) -> Optional[str]:
        """获取文件路径"""
        return app_state.get_file_path(file_id)

    # ============ 会话管理 ============

    def create_session(
        self,
        sender_id: str,
        target_id: str,
        files: List[Dict[str, Any]],
        save_dir: Optional[str] = None,
        session_id: Optional[str] = None,
    ) -> str:
        """
        创建传输会话

        Args:
            sender_id: 发送方 ID
            target_id: 接收方 ID
            files: 文件列表 [{"id": str, "name": str}, ...]
            save_dir: 保存目录（None 表示内存中转）
            session_id: 会话 ID（如果为 None，则自动生成）

        Returns:
            session_id
        """
        # 使用前端传来的 session_id，如果没有则生成新的
        if not session_id:
            session_id = str(uuid.uuid4())

        app_state.create_session(
            session_id=session_id,
            sender_id=sender_id,
            target_id=target_id,
            files=files,
            save_dir=save_dir,
        )
        return session_id

    def get_session(self, session_id: str) -> Optional[TransferSession]:
        """获取传输会话"""
        return app_state.get_session(session_id)

    def get_session_dict(self, session_id: str) -> Optional[Dict[str, Any]]:
        """获取传输会话（字典格式）"""
        return app_state.get_session_dict(session_id)

    def update_session(self, session_id: str, **kwargs):
        """更新传输会话"""
        app_state.update_session(session_id, **kwargs)

    def remove_session(self, session_id: str):
        """移除传输会话"""
        app_state.remove_session(session_id)

    def accept_transfer(self, session_id: str, save_dir: Optional[str]) -> bool:
        """
        接受传输请求

        Args:
            session_id: 会话 ID
            save_dir: 保存目录

        Returns:
            是否成功
        """
        from ..logger import log

        log(
            "DEBUG",
            f"[transfer_service.accept_transfer] looking for session_id={session_id}",
            force=True,
        )
        log(
            "DEBUG",
            f"[transfer_service.accept_transfer] all sessions: {list(app_state.transfer_sessions.keys())}",
            force=True,
        )

        session = self.get_session(session_id)
        log(
            "DEBUG",
            f"[transfer_service.accept_transfer] found session: {session}",
            force=True,
        )

        if not session:
            return False

        session.save_dir = save_dir
        session.mark_active()
        log(
            "DEBUG",
            f"[transfer_service.accept_transfer] session updated, save_dir={save_dir}",
            force=True,
        )
        return True

    def get_next_file(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        获取会话中的下一个文件

        Args:
            session_id: 会话 ID

        Returns:
            文件信息或 None
        """
        session = self.get_session(session_id)
        if not session:
            return None

        idx = session.current_file_index
        if idx < len(session.files):
            return session.files[idx]
        return None

    def advance_file_index(self, session_id: str) -> bool:
        """
        推进文件索引

        Args:
            session_id: 会话 ID

        Returns:
            是否还有更多文件
        """
        session = self.get_session(session_id)
        if not session:
            return False

        session.current_file_index += 1
        return session.current_file_index < len(session.files)

    # ============ Relay Queue 管理 ============

    def create_relay_queue(self, file_id: str) -> asyncio.Queue:
        """创建中转队列"""
        return app_state.create_relay_queue(file_id)

    def get_relay_queue(self, file_id: str) -> Optional[asyncio.Queue]:
        """获取中转队列"""
        return app_state.get_relay_queue(file_id)

    def has_relay_queue(self, file_id: str) -> bool:
        """检查中转队列是否存在"""
        return app_state.has_relay_queue(file_id)

    def remove_relay_queue(self, file_id: str):
        """移除中转队列"""
        app_state.remove_relay_queue(file_id)

    # ============ 批量操作 ============

    def get_all_sessions(self) -> Dict[str, TransferSession]:
        """获取所有传输会话"""
        return app_state.transfer_sessions.copy()

    def clear_completed_sessions(self):
        """清理已完成的会话"""
        completed = [
            sid
            for sid, s in app_state.transfer_sessions.items()
            if s.status in ("completed", "failed")
        ]
        for sid in completed:
            self.remove_session(sid)


# 全局单例
transfer_service = TransferService()
