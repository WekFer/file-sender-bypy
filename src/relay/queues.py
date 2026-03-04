"""
中转队列模块

管理文件传输的内存中转队列。
"""

import asyncio
from typing import Dict, Optional


class RelayQueues:
    """
    中转队列管理器

    负责创建和管理文件传输的中转队列。
    """

    def __init__(self, max_queue_size: int = 10):
        self.queues: Dict[str, asyncio.Queue] = {}
        self.max_queue_size = max_queue_size

    def create_queue(self, file_id: str) -> asyncio.Queue:
        """为指定文件创建中转队列"""
        if file_id in self.queues:
            return self.queues[file_id]

        queue = asyncio.Queue(maxsize=self.max_queue_size)
        self.queues[file_id] = queue
        return queue

    def get_queue(self, file_id: str) -> Optional[asyncio.Queue]:
        """获取指定文件的中转队列"""
        return self.queues.get(file_id)

    def has_queue(self, file_id: str) -> bool:
        """检查是否存在指定文件的中转队列"""
        return file_id in self.queues

    def remove_queue(self, file_id: str) -> bool:
        """移除指定文件的中转队列"""
        if file_id in self.queues:
            del self.queues[file_id]
            return True
        return False

    def clear_all(self):
        """清空所有队列"""
        self.queues.clear()


# 全局单例
_relay_queues_manager = RelayQueues()

# 保持向后兼容的全局字典接口
relay_queues: Dict[str, asyncio.Queue] = {}


def get_queue(file_id: str) -> Optional[asyncio.Queue]:
    """
    获取中转队列（兼容旧接口）

    优先使用新的管理器，fallback 到全局字典
    """
    queue = _relay_queues_manager.get_queue(file_id)
    if queue:
        return queue
    return relay_queues.get(file_id)


def remove_queue(file_id: str):
    """移除中转队列（兼容旧接口）"""
    if _relay_queues_manager.remove_queue(file_id):
        return
    if file_id in relay_queues:
        del relay_queues[file_id]
