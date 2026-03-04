from fastapi import WebSocket
from typing import Dict
from .logger import log
from .device.naming import get_device_name


class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, dict] = {}

    async def connect(self, websocket: WebSocket, client_id: str, device_type: str):
        await websocket.accept()
        used_names = [info["name"] for info in self.active_connections.values()]
        name = get_device_name(used_names)

        self.active_connections[client_id] = {
            "ws": websocket,
            "name": name,
            "type": device_type,
        }
        log("WS", f"✅ {name} ({device_type}) 已上线 [内部ID: {client_id}]", force=True)
        await self.broadcast_devices()

    def disconnect(self, client_id: str):
        if client_id in self.active_connections:
            name = self.active_connections[client_id]["name"]
            del self.active_connections[client_id]
            log("WS", f"❌ {name} 已下线")

    async def broadcast_devices(self):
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


manager = ConnectionManager()
