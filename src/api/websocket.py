"""
WebSocket API 路由层

只负责长连接维护与 JSON 收发，具体信令处理下沉到业务层。
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ..services.device_service import get_device_name
from ..services.transfer_service import transfer_service
from ..core.state import app_state
from ..logger import log


router = APIRouter()


class ConnectionManager:
    """WebSocket 连接管理器"""

    def __init__(self):
        # 活跃连接: {client_id: {"ws": WebSocket, "name": str, "type": str}}
        self.active_connections: dict = {}

    async def connect(self, websocket: WebSocket, client_id: str, device_type: str):
        """处理新连接"""
        await websocket.accept()

        # 分配设备名称
        used_names = [info["name"] for info in self.active_connections.values()]
        name = get_device_name(used_names)

        # 存储连接信息
        self.active_connections[client_id] = {
            "ws": websocket,
            "name": name,
            "type": device_type,
        }

        # 注册到 AppState
        app_state.add_connection(client_id, name, device_type, websocket)

        log("WS", f"✅ {name} ({device_type}) 已上线 [内部ID: {client_id}]", force=True)
        await self.broadcast_devices()

    def disconnect(self, client_id: str):
        """处理断开连接"""
        if client_id in self.active_connections:
            name = self.active_connections[client_id]["name"]
            del self.active_connections[client_id]

            # 从 AppState 移除
            app_state.remove_connection(client_id)

            log("WS", f"❌ {name} 已下线")

    async def broadcast_devices(self):
        """广播设备列表给所有客户端"""
        device_list = [
            {"id": cid, "name": info["name"], "type": info["type"]}
            for cid, info in self.active_connections.items()
        ]
        for cid, info in self.active_connections.items():
            try:
                await info["ws"].send_json(
                    {"type": "device_list", "devices": device_list, "your_id": cid}
                )
            except Exception:
                pass

    async def send_to(self, target_id: str, message: dict):
        """发送消息给指定客户端"""
        if target_id in self.active_connections:
            ws = self.active_connections[target_id]["ws"]
            try:
                await ws.send_json(message)
                if message.get("type") != "transfer_progress":
                    log(
                        "SIGNAL",
                        f"发送信令 '{message.get('type')}' 到 {self.active_connections[target_id]['name']}",
                    )
            except Exception as e:
                log("ERROR", f"发送失败给 {target_id}: {e}")

    async def set_transfer_lock(self, locked: bool, active_ids: list):
        """通知除参与传输外的所有设备锁定/进入忙碌状态"""
        msg = {"type": "transfer_lock", "locked": locked}
        for cid, info in self.active_connections.items():
            if cid not in active_ids:
                try:
                    await info["ws"].send_json(msg)
                except:
                    pass


# 全局连接管理器
ws_manager = ConnectionManager()


# ==================== WebSocket 路由 ====================


@router.websocket("/ws/{client_id}")
async def websocket_endpoint(
    websocket: WebSocket, client_id: str, device_type: str = "Unknown"
):
    """
    WebSocket 端点

    只负责：
    1. 连接管理
    2. 消息收发
    3. 基础信令分发

    具体业务逻辑下沉到 Services 层
    """
    await ws_manager.connect(websocket, client_id, device_type)

    try:
        while True:
            data = await websocket.receive_json()
            msg_type = data.get("type")
            target_id = data.get("target_id")

            log(
                "DEBUG",
                f"[ws recv] msg_type={msg_type}, target_id={target_id}, client_id={client_id}",
                force=True,
            )

            # ==================== 基础信令处理 ====================

            if msg_type == "release_lock":
                # 手机端前端接力完成后通知释放锁
                await ws_manager.set_transfer_lock(False, [])
                continue

            if not target_id:
                continue

            # 附加发送者信息
            data["sender_id"] = client_id
            if client_id in ws_manager.active_connections:
                data["sender_name"] = ws_manager.active_connections[client_id].get(
                    "name", "Unknown"
                )

            # ==================== 传输相关信令 ====================

            if msg_type == "request_transfer":
                # 处理传输请求
                files_info = data.get("files", [])

                # 限制单次文件数量
                if len(files_info) > 999:
                    await ws_manager.send_to(
                        client_id,
                        {
                            "type": "transfer_error",
                            "message": "一次最多只能发送 999 个文件",
                        },
                    )
                    continue

                # 创建传输会话
                session_id = data.get("session_id")
                transfer_service.create_session(
                    sender_id=client_id,
                    target_id=target_id,
                    files=files_info,
                    save_dir=None,
                    session_id=session_id,  # 使用前端传来的 session_id
                )

            elif msg_type == "accept_transfer":
                # 处理接受传输
                session_id = data.get("session_id")
                save_dir = data.get("save_dir")

                log(
                    "DEBUG",
                    f"[accept_transfer] session_id={session_id}, save_dir={save_dir}, target_id={target_id}",
                    force=True,
                )

                try:
                    # 更新会话
                    transfer_service.accept_transfer(session_id, save_dir)

                    log(
                        "SESSION",
                        f"✅ 目标同意接收，保存路径: {save_dir or '内存中转'}",
                    )

                    # 获取会话信息
                    session = transfer_service.get_session_dict(session_id)
                    log("DEBUG", f"[accept_transfer] session={session}", force=True)

                    if session:
                        sender_id = session.get("sender")
                        log(
                            "DEBUG",
                            f"[accept_transfer] sender_id={sender_id}, target_id from msg={target_id}, client_id={client_id}",
                            force=True,
                        )

                        # 锁定其他设备（排除参与传输的双方：sender_id=发送方, target_id=接收方, client_id=当前确认方）
                        active_ids = list(set([sender_id, target_id, client_id]))
                        await ws_manager.set_transfer_lock(True, active_ids)

                        # 如果是 PC 保存模式，触发第一个文件上传
                        if save_dir:
                            files = session.get("files", [])
                            log(
                                "DEBUG",
                                f"[accept_transfer] save_dir={save_dir}, files={files}",
                                force=True,
                            )
                            if files:
                                await ws_manager.send_to(
                                    sender_id,
                                    {
                                        "type": "start_upload",
                                        "file_id": files[0]["id"],
                                        "session_id": session_id,
                                    },
                                )
                                log(
                                    "DEBUG",
                                    f"[accept_transfer] sent start_upload to {sender_id}",
                                    force=True,
                                )
                except Exception as e:
                    log("ERROR", f"[accept_transfer] error: {e}", force=True)

            # 转发消息给目标设备
            if target_id:
                await ws_manager.send_to(target_id, data)

    except WebSocketDisconnect:
        ws_manager.disconnect(client_id)
        # 断线时强制解除传输锁定
        await ws_manager.set_transfer_lock(False, [])
        await ws_manager.broadcast_devices()
