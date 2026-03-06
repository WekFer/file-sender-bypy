"""
网络工具模块

提供局域网 IP 探测等网络相关工具函数。
"""

import socket
from typing import List, Optional

# 常见的家用局域网网段
PRIVATE_NETWORKS = [
    lambda ip: ip.startswith("192.168."),
    lambda ip: ip.startswith("10."),
    lambda ip: (
        ip.startswith("172.") and 16 <= int(ip.split(".")[1]) <= 31
        if len(ip.split(".")) > 1
        else False
    ),
]


def get_local_ip() -> str:
    """
    获取本机局域网 IP（基础版本）

    Returns:
        本机 IP 地址
    """
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def get_all_network_ips() -> List[str]:
    """
    获取本机所有网络绑定的 IPv4 地址

    Returns:
        IP 地址列表
    """
    hostname = socket.gethostname()
    try:
        return socket.gethostbyname_ex(hostname)[2]
    except socket.gaierror:
        return []


def is_private_ip(ip: str) -> bool:
    """
    检查是否为私有局域网 IP

    Args:
        ip: IP 地址

    Returns:
        是否为私有 IP
    """
    for check in PRIVATE_NETWORKS:
        if check(ip):
            return True
    return False


def get_valid_lan_ips() -> List[str]:
    """
    获取有效的局域网 IP 列表（排除回环和虚拟网段）

    Returns:
        有效的局域网 IP 列表
    """
    all_ips = get_all_network_ips()

    valid_ips = [
        ip for ip in all_ips if is_private_ip(ip) and not ip.startswith("127.")
    ]

    return valid_ips


def get_recommended_ip() -> str:
    """
    获取推荐的局域网 IP（智能选择）

    优先选择常见的家用局域网网段 (192.168.x.x, 10.x.x.x, 172.16-31.x.x)

    Returns:
        推荐的 IP 地址
    """
    valid_ips = get_valid_lan_ips()

    if valid_ips:
        return valid_ips[0]

    # 回退策略：通过 8.8.8.8 探测
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def build_server_url(port: int = 8000, protocol: str = "http") -> str:
    """
    构建服务器 URL

    Args:
        port: 端口号
        protocol: 协议 (http/https)

    Returns:
        完整的服务器 URL
    """
    ip = get_recommended_ip()
    return f"{protocol}://{ip}:{port}"
