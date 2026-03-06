"""
核心数据模型定义

存放所有业务相关的 DataClass，确保类型安全和一致性。
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta


@dataclass
class TransferSession:
    """文件传输会话"""

    session_id: str
    sender_id: str
    target_id: str
    files: List[Dict[str, Any]]  # [{"id": str, "name": str, "size": int}, ...]
    save_dir: Optional[str] = None
    status: str = "pending"  # pending/active/completed/failed
    current_file_index: int = 0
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

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（兼容旧接口）"""
        return {
            "sender": self.sender_id,
            "target": self.target_id,
            "files": self.files,
            "save_dir": self.save_dir,
            "current_file_index": self.current_file_index,
        }


@dataclass
class DiscoveredDevice:
    """发现的设备信息"""

    ip: str
    port: int
    name: str
    device_type: str = "💻 桌面客户端"


@dataclass
class FileMetadata:
    """文件元数据"""

    file_id: str
    file_path: str
    name: str
    size: int = 0
    registered_at: datetime = field(default_factory=datetime.now)


@dataclass
class DeviceConnection:
    """设备连接信息"""

    client_id: str
    name: str
    device_type: str
    connected_at: datetime = field(default_factory=datetime.now)
