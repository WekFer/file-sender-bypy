"""
局域网自动发现模块

通过 UDP 广播实现同一局域网内设备的自动发现。
"""

import socket
import json
import asyncio
import threading
from typing import Optional, Callable, Dict, Any
from dataclasses import dataclass

# 广播端口
DISCOVERY_PORT = 8765
# 广播间隔（秒）
BROADCAST_INTERVAL = 5


@dataclass
class DiscoveredDevice:
    """发现的设备信息"""

    ip: str
    port: int
    name: str
    device_type: str = "💻 桌面客户端"


class DiscoveryService:
    """
    局域网设备发现服务

    使用 UDP 广播机制发现同局域网内的其他设备。
    """

    def __init__(self, on_device_discovered: Optional[Callable] = None):
        """
        Args:
            on_device_discovered: 发现新设备时的回调函数，签名为 (DiscoveredDevice) -> None
        """
        self.on_device_discovered = on_device_discovered
        self._running = False
        self._broadcast_task: Optional[asyncio.Task] = None
        self._listen_task: Optional[asyncio.Task] = None
        self._local_ip: str = ""
        self._local_port: int = 8000
        self._device_name: str = "Desktop"
        self._loop: Optional[asyncio.AbstractEventLoop] = None

        # 用于控制广播/监听模式
        self._is_connected: bool = False

    def _get_local_ip(self) -> str:
        """获取本机局域网 IP"""
        try:
            # 创建一个 UDP 连接到外部地址来获取本机 IP
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except Exception:
            return "127.0.0.1"

    def set_connection_status(self, is_connected: bool):
        """
        设置连接状态。

        已连接后停止广播，只监听新设备。
        """
        self._is_connected = is_connected

    async def start(self, port: int = 8000, device_name: str = "Desktop"):
        """
        启动发现服务

        Args:
            port: 本机 HTTP 服务器端口
            device_name: 设备显示名称
        """
        self._running = True
        self._local_ip = self._get_local_ip()
        self._local_port = port
        self._device_name = device_name

        try:
            self._loop = asyncio.get_running_loop()
        except RuntimeError:
            self._loop = asyncio.new_event_loop()

        # 启动监听和广播任务
        self._listen_task = asyncio.create_task(self._listen_loop())
        self._broadcast_task = asyncio.create_task(self._broadcast_loop())

    async def stop(self):
        """停止发现服务"""
        self._running = False

        if self._broadcast_task and not self._broadcast_task.done():
            self._broadcast_task.cancel()
            try:
                await self._broadcast_task
            except asyncio.CancelledError:
                pass

        if self._listen_task and not self._listen_task.done():
            self._listen_task.cancel()
            try:
                await self._listen_task
            except asyncio.CancelledError:
                pass

    async def _broadcast_loop(self):
        """广播循环 - 向局域网广播本机信息"""
        while self._running:
            if not self._is_connected:
                # 未连接时才广播
                await self._broadcast()

            await asyncio.sleep(BROADCAST_INTERVAL)

    async def _broadcast(self):
        """发送一次广播"""
        try:
            # 创建 UDP 广播 socket
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

            # 绑定到通用地址，确保能发送广播
            try:
                sock.bind(("", 0))
            except:
                pass

            # 构造广播消息
            message = {
                "type": "bypy_discovery",
                "ip": self._local_ip,
                "port": self._local_port,
                "name": self._device_name,
                "device_type": "💻 桌面客户端",
            }

            data = json.dumps(message).encode("utf-8")

            # 发送到广播地址
            broadcast_addr = ("255.255.255.255", DISCOVERY_PORT)
            sock.sendto(data, broadcast_addr)
            sock.close()

            print(f"[Discovery] Broadcast sent: {self._local_ip}:{self._local_port}")

        except Exception as e:
            print(f"[Discovery] Broadcast error: {e}")

    async def _listen_loop(self):
        """监听循环 - 接收其他设备的广播"""
        try:
            # 创建 UDP 监听 socket
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("", DISCOVERY_PORT))
            sock.settimeout(1.0)  # 1秒超时，允许检查 _running 状态

            print(f"[Discovery] Listening on port {DISCOVERY_PORT}")

            while self._running:
                try:
                    data, addr = sock.recvfrom(4096)
                    await self._handle_discovery_message(data, addr)
                except socket.timeout:
                    continue
                except Exception as e:
                    if self._running:
                        print(f"[Discovery] Listen error: {e}")

            sock.close()

        except Exception as e:
            print(f"[Discovery] Listen loop error: {e}")

    async def _handle_discovery_message(self, data: bytes, addr: tuple):
        """处理接收到的广播消息"""
        try:
            message = json.loads(data.decode("utf-8"))

            # 验证消息类型
            if message.get("type") != "bypy_discovery":
                return

            # 忽略自己的广播
            if message.get("ip") == self._local_ip:
                return

            device = DiscoveredDevice(
                ip=message.get("ip", ""),
                port=message.get("port", 8000),
                name=message.get("name", "Unknown"),
                device_type=message.get("device_type", "💻 桌面客户端"),
            )

            print(f"[Discovery] Discovered: {device.name} at {device.ip}:{device.port}")

            # 触发回调
            if self.on_device_discovered:
                self.on_device_discovered(device)

        except json.JSONDecodeError:
            pass
        except Exception as e:
            print(f"[Discovery] Message handling error: {e}")


# 全局单例
_discovery_service: Optional[DiscoveryService] = None


def get_discovery_service() -> Optional[DiscoveryService]:
    """获取全局发现服务实例"""
    return _discovery_service


def init_discovery(on_device_discovered: Callable) -> DiscoveryService:
    """初始化并返回发现服务"""
    global _discovery_service
    _discovery_service = DiscoveryService(on_device_discovered=on_device_discovered)
    return _discovery_service
