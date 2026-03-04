"""
文件注册模块

管理 PC 端本地文件的注册和映射。
"""

from typing import Dict, Optional


class FileRegistry:
    """
    文件注册表

    管理本地文件路径映射，用于文件传输场景。
    """

    def __init__(self):
        self.files: Dict[str, str] = {}

    def register(self, file_id: str, file_path: str):
        """注册本地文件"""
        self.files[file_id] = file_path

    def get(self, file_id: str) -> Optional[str]:
        """获取文件路径"""
        return self.files.get(file_id)

    def unregister(self, file_id: str) -> bool:
        """注销文件"""
        if file_id in self.files:
            del self.files[file_id]
            return True
        return False

    def clear(self):
        """清空注册表"""
        self.files.clear()

    def __contains__(self, file_id: str) -> bool:
        return file_id in self.files

    def __getitem__(self, file_id: str) -> str:
        return self.files[file_id]

    def __setitem__(self, file_id: str, value: str):
        self.files[file_id] = value


# 全局单例
file_registry = FileRegistry()

# 保持向后兼容的全局字典
local_files: Dict[str, str] = {}


# 兼容接口
def get(file_id: str) -> Optional[str]:
    """获取文件路径（兼容旧接口）"""
    if file_id in file_registry.files:
        return file_registry.files[file_id]
    return local_files.get(file_id)


def register(file_id: str, file_path: str):
    """注册文件（兼容旧接口）"""
    if file_id in file_registry.files:
        file_registry.files[file_id] = file_path
    else:
        file_registry.register(file_id, file_path)
        local_files[file_id] = file_path


def unregister(file_id: str):
    """注销文件（兼容旧接口）"""
    file_registry.unregister(file_id)
    if file_id in local_files:
        del local_files[file_id]


def clear():
    """清空注册表（兼容旧接口）"""
    file_registry.clear()
    local_files.clear()
