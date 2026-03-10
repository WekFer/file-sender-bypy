"""
应用入口模块

纯粹的组装层，负责依赖注入与启动。
职责：
1. 初始化 AppState
2. 挂载 API 路由
3. 启动 uvicorn 服务器
4. 启动 Discovery 服务
5. 启动 WebView
"""

import os
import sys
import asyncio
import threading
from contextlib import asynccontextmanager

import uvicorn
import webview
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from .config import DEBUG_MODE
from .logger import log
from .services.discovery_service import DiscoveryService
from .services.device_service import NAMES
from .api.rest import router as rest_router
from .api.websocket import router as ws_router, ws_manager
from .ui.webview_api import WebViewAPI, get_available_device_name


def get_static_path():
    """获取静态资源目录的绝对路径"""
    if getattr(sys, "frozen", False):
        # 打包后：exe 同级目录的 static 文件夹
        base_path = os.path.dirname(sys.executable)
    else:
        # 开发环境
        base_path = os.path.dirname(os.path.abspath(__file__))

    return os.path.join(base_path, "static")


def create_app() -> FastAPI:
    """
    创建并配置 FastAPI 应用

    Returns:
        配置好的 FastAPI 应用
    """
    app = FastAPI()

    # CORS 中间件
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 挂载路由
    app.include_router(rest_router)
    app.include_router(ws_router)

    # 静态文件
    static_dir = get_static_path()
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

    @app.get("/")
    async def get_index():
        return FileResponse(os.path.join(static_dir, "index.html"))

    return app


def start_server():
    """在独立线程中启动 uvicorn 服务器"""
    app = create_app()
    uvicorn.run(
        app, host="0.0.0.0", port=8000, log_level="info" if DEBUG_MODE else "error"
    )


async def main_async():
    """异步主函数"""
    # 1. 启动 FastAPI 服务线程
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    server_thread = threading.Thread(target=start_server, daemon=True)
    server_thread.start()

    # 2. 初始化 WebView API
    api = WebViewAPI()
    api.set_ws_manager(ws_manager)

    # 3. 捕获 uvicorn 的 event_loop（用于跨线程发送 WebSocket 消息）
    def capture_loop():
        try:
            running_loop = asyncio.get_running_loop()
            api.set_loop(running_loop)
        except RuntimeError:
            threading.Timer(1.0, capture_loop).start()

    capture_loop()

    # 4. 获取本机设备名称
    device_name = get_available_device_name()

    # 5. 设置设备发现回调
    async def on_device_discovered(device):
        """发现新设备时，主动连接其 WebSocket"""
        target_url = f"ws://{device.ip}:{device.port}/ws/{device.name}?device_type={device.device_type}"
        print(f"[Discovery] Attempting to connect to: {target_url}")

        try:
            import websockets

            ws = await websockets.connect(target_url)
            print(f"[Discovery] Connected to {device.name}")
        except Exception as e:
            print(f"[Discovery] Failed to connect: {e}")

    # 6. 初始化并启动发现服务
    discovery_service = DiscoveryService(
        on_device_discovered=lambda d: asyncio.run_coroutine_threadsafe(
            on_device_discovered(d), loop
        )
    )

    def start_discovery():
        import time

        time.sleep(2)  # 等待服务器启动
        asyncio.run(discovery_service.start(port=8000, device_name=device_name))

    discovery_thread = threading.Thread(target=start_discovery, daemon=True)
    discovery_thread.start()

    # 7. 启动 WebView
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

    webview.start(debug=False)


def main():
    """主入口"""
    asyncio.run(main_async())


if __name__ == "__main__":
    main()
