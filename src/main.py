import os
import uuid
import asyncio
import threading
import tkinter as tk
from tkinter import filedialog
import uvicorn
import webview

from .server import app
from .websocket import manager
from .config import DEBUG_MODE, local_files, transfer_sessions, NAMES
from .logger import log
from .discovery import DiscoveryService, DiscoveredDevice


def start_server():
    uvicorn.run(
        app, host="0.0.0.0", port=8000, log_level="info" if DEBUG_MODE else "error"
    )


class WebViewAPI:
    def __init__(self):
        self._loop = None

    def set_loop(self, loop):
        self._loop = loop

    def ask_save_folder(self, sender_name, file_count):
        """收到文件时弹出选择目录对话框"""
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        folder = filedialog.askdirectory(
            title=f"{sender_name} 发来 {file_count} 个文件，选择保存位置"
        )
        root.destroy()
        return folder if folder else None

    def select_files_to_send(self, target_id, my_name, my_id):
        """点击发送按钮时弹出文件选择"""
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        files = filedialog.askopenfilenames(title="选择要发送的文件")
        root.destroy()

        if files:
            session_id = str(uuid.uuid4())
            file_meta = []
            for fpath in files:
                fid = str(uuid.uuid4())
                local_files[fid] = fpath  # 注册本地文件映射
                file_meta.append({"id": fid, "name": os.path.basename(fpath)})

            # 初始化 session
            transfer_sessions[session_id] = {
                "sender": my_id,  # 表示服务端直发
                "target": target_id,
                "files": file_meta,
                "save_dir": None,
            }

            # 发送信令
            payload = {
                "type": "request_transfer",
                "session_id": session_id,
                "files": file_meta,
                "sender_id": my_id,
                "sender_name": my_name,
            }

            # 线程安全的异步调用
            if self._loop and self._loop.is_running():
                asyncio.run_coroutine_threadsafe(
                    manager.send_to(target_id, payload), self._loop
                )

            return True
        return False


def main():
    # 启动 FastAPI 服务线程
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    server_thread = threading.Thread(target=start_server, daemon=True)
    server_thread.start()

    # 启动 PyWebView
    api = WebViewAPI()

    # 在后台不断尝试获取 uvicorn 建立的 event_loop，用于后续跨线程发送 websocket 消息
    def capture_loop():
        try:
            loop = asyncio.get_running_loop()
            api.set_loop(loop)
        except RuntimeError:
            threading.Timer(1.0, capture_loop).start()

    capture_loop()

    # ============ 局域网自动发现 ============
    # 获取设备名称（从 NAMES 中获取一个）
    used_names = [info.get("name", "") for info in manager.active_connections.values()]
    device_name = next((n for n in NAMES if n not in used_names), "Desktop")

    # 发现设备时的回调函数
    async def on_device_discovered(device: DiscoveredDevice):
        """发现新设备时，主动连接其 WebSocket"""
        target_url = f"ws://{device.ip}:{device.port}/ws/{device.name}?device_type={device.device_type}"
        print(f"[Discovery] Attempting to connect to: {target_url}")

        try:
            import websockets

            ws = await websockets.connect(target_url)
            # 连接成功后，通知服务器
            print(f"[Discovery] Connected to {device.name}")
        except Exception as e:
            print(f"[Discovery] Failed to connect: {e}")

    # 初始化并启动发现服务
    discovery_service = DiscoveryService(
        on_device_discovered=lambda d: asyncio.run_coroutine_threadsafe(
            on_device_discovered(d), loop
        )
    )

    # 等待服务器启动完成后再启动发现服务
    def start_discovery():
        import time

        time.sleep(2)  # 等待服务器启动
        asyncio.run(discovery_service.start(port=8000, device_name=device_name))

    discovery_thread = threading.Thread(target=start_discovery, daemon=True)
    discovery_thread.start()
    # =========================================

    window = webview.create_window(
        "Simple File Sender (ByPy)",
        "http://localhost:8000",
        js_api=api,
        width=420,
        height=800,
        text_select=False,
    )

    # 窗口关闭时停止发现服务
    def on_window_closed():
        asyncio.run(discovery_service.stop())

    window.events.closed += on_window_closed

    webview.start(debug=DEBUG_MODE)


if __name__ == "__main__":
    main()
