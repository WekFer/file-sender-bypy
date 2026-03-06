"""
WebView API 模块

处理 Tkinter 弹窗和 pywebview 的交互逻辑。
从 main.py 中抽离出来，实现 UI 逻辑与业务逻辑的分离。
"""

import os
import uuid
import asyncio
import tkinter as tk
from tkinter import filedialog
from typing import Optional

from ..services.device_service import NAMES
from ..services.transfer_service import transfer_service
from ..core.state import app_state


class WebViewAPI:
    """
    WebView API 接口

    处理：
    - 目录选择对话框
    - 文件选择对话框
    - 发送文件请求
    """

    def __init__(self):
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._ws_manager = None

    def set_loop(self, loop: asyncio.AbstractEventLoop):
        """设置事件循环（用于跨线程调用）"""
        self._loop = loop

    def set_ws_manager(self, ws_manager):
        """设置 WebSocket 管理器"""
        self._ws_manager = ws_manager

    def ask_save_folder(self, sender_name: str, file_count: int) -> Optional[str]:
        """
        收到文件时弹出选择目录对话框

        Args:
            sender_name: 发送方名称
            file_count: 文件数量

        Returns:
            选择的目录路径，或 None（取消）
        """
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)

        folder = filedialog.askdirectory(
            title=f"{sender_name} 发来 {file_count} 个文件，选择保存位置"
        )
        root.destroy()

        return folder if folder else None

    def select_files_to_send(self, target_id: str, my_name: str, my_id: str) -> bool:
        """
        点击发送按钮时弹出文件选择

        Args:
            target_id: 目标设备 ID
            my_name: 本机名称
            my_id: 本机 ID

        Returns:
            是否成功选择文件并发起传输
        """
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)

        files = filedialog.askopenfilenames(title="选择要发送的文件")
        root.destroy()

        if not files:
            return False

        # 注册本地文件
        file_meta = transfer_service.register_files(list(files))

        # 创建传输会话
        session_id = transfer_service.create_session(
            sender_id=my_id, target_id=target_id, files=file_meta, save_dir=None
        )

        # 发送信令
        payload = {
            "type": "request_transfer",
            "session_id": session_id,
            "files": file_meta,
            "sender_id": my_id,
            "sender_name": my_name,
        }

        # 线程安全的异步调用
        if self._loop and self._ws_manager:
            asyncio.run_coroutine_threadsafe(
                self._ws_manager.send_to(target_id, payload), self._loop
            )
            return True

        return False


def get_available_device_name() -> str:
    """
    获取一个可用的设备名称

    Returns:
        设备名称
    """
    # 从 AppState 获取已使用的名称
    used_names = [conn.name for conn in app_state.get_all_connections().values()]

    # 从 NAMES 中获取第一个未使用的
    for name in NAMES:
        if name not in used_names:
            return name

    return "Desktop"
