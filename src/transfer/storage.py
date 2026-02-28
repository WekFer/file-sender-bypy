import os
import uuid
from typing import Optional

# 允许的文件扩展名（可选，用于进一步限制）
ALLOWED_EXTENSIONS: Optional[set] = None  # None 表示不限制

# 最大文件大小（字节），默认 10GB
MAX_FILE_SIZE = 10 * 1024 * 1024 * 1024


def validate_filename(filename: str) -> str:
    """
    验证并清理文件名，防止路径遍历攻击。
    
    攻击示例：filename = "../../../etc/passwd"
    清理后：filename = "passwd"
    """
    if not filename:
        return "unnamed_file"
    
    # 移除路径，只保留文件名
    filename = os.path.basename(filename)
    
    # 移除空字符（防止截断攻击）
    filename = filename.replace('\x00', '')
    
    # 如果文件名为空，给一个随机名称
    if not filename:
        filename = f"file_{str(uuid.uuid4())[:8]}"
    
    # 限制文件名长度（防止文件系统问题）
    max_length = 200
    if len(filename) > max_length:
        name, ext = os.path.splitext(filename)
        filename = name[:max_length - len(ext)] + ext
    
    return filename


def validate_file_size(size: int) -> bool:
    """
    验证文件大小是否在允许范围内。
    
    Args:
        size: 文件大小（字节）
    
    Returns:
        True 如果文件大小允许
    """
    if size < 0:
        return False
    
    if size > MAX_FILE_SIZE:
        return False
    
    return True


def get_save_path(save_dir: str, filename: str, create_dir: bool = True) -> str:
    """
    生成安全的保存路径。
    
    Args:
        save_dir: 保存目录
        filename: 文件名（会被验证）
        create_dir: 是否在不存在时创建目录
    
    Returns:
        完整的文件保存路径
    """
    # 验证并清理文件名
    safe_filename = validate_filename(filename)
    
    # 验证保存目录
    if not save_dir:
        raise ValueError("保存目录不能为空")
    
    # 确保目录存在
    if create_dir and not os.path.exists(save_dir):
        os.makedirs(save_dir, exist_ok=True)
    
    # 组合路径
    save_path = os.path.join(save_dir, safe_filename)
    
    # 再次验证路径（防止符号链接攻击）
    real_dir = os.path.realpath(save_dir)
    real_path = os.path.realpath(save_path)
    
    if not real_path.startswith(real_dir):
        raise ValueError("无效的文件路径")
    
    return save_path


def get_unique_save_path(save_dir: str, filename: str) -> str:
    """
    生成唯一的保存路径，如果文件已存在则自动重命名。
    
    例如：file.txt -> file (1).txt -> file (2).txt
    """
    safe_filename = validate_filename(filename)
    save_path = os.path.join(save_dir, safe_filename)
    
    if not os.path.exists(save_path):
        return save_path
    
    # 分离文件名和扩展名
    name, ext = os.path.splitext(safe_filename)
    counter = 1
    
    while True:
        new_filename = f"{name} ({counter}){ext}"
        new_path = os.path.join(save_dir, new_filename)
        
        if not os.path.exists(new_path):
            return new_path
        
        counter += 1
        
        # 防止无限循环
        if counter > 9999:
            # 使用 UUID 确保唯一
            unique_name = f"{name}_{str(uuid.uuid4())[:8]}{ext}"
            return os.path.join(save_dir, unique_name)
