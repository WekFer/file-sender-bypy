# 局域网自动发现特性

## TL;DR

> **快速总结**: 两台 Windows 电脑都运行本项目时，自动通过 UDP 广播发现对方，并通过 WebSocket 自动加入房间
> 
> **预估工作量**: Short
> **并行执行**: NO - 顺序实现，依赖清晰

---

## Context

### Original Request
用户希望添加局域网自动发现特性：
1. 两台 Windows 电脑都安装并运行本项目
2. 不管是连接同一 WiFi 还是 A 开热点 B 连接
3. 两台电脑自动检测到对方存在
4. 在各自界面显示对方为设备图标
5. 传输速度快（绕过手机中转）

### Technical Approach
- **UDP 广播**: 设备启动时广播，存在则加入房间
- **服务器监听**: 保持监听，有新设备时主动连接
- **无需心跳检测**: 服务器始终监听，新设备启动会自动加入
- **UDP 端口**: 8765
- **广播频率**: 每 5 秒

---

## Work Objectives

### Concrete Deliverables
- `src/discovery.py` - UDP 广播/监听模块
- 修改 `src/main.py` - 集成自动发现逻辑

### Definition of Done
- [ ] 两台电脑启动后自动出现在对方设备列表
- [ ] 可以在任一电脑选择文件发送给另一台

---

## TODOs

- [ ] 1. 创建 UDP 广播/监听模块 (discovery.py)

  **What to do**:
  - 创建 `src/discovery.py`
  - 实现 `DiscoveryService` 类
  - 功能：
    - 启动时向 255.255.255.255:8765 广播本机信息 {ip, port, name}
    - 监听 8765 端口接收其他设备广播
    - 发现设备时触发回调
    - 已连接设备停止广播，只监听

- [ ] 2. 集成 DiscoveryService 到 main.py

  **What to do**:
  - 修改 `src/main.py`
  - 在启动服务器后初始化 DiscoveryService
  - 实现设备发现回调：主动连接对方 WebSocket

- [ ] 3. 端到端测试

  **Acceptance Criteria**:
  - [ ] 两台电脑互相发现
  - [ ] 设备列表显示对方名称