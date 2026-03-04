# File Sender (ByPy)

局域网文件传输工具。

## 功能

- 同一局域网内设备互传文件
- 电脑端显示为桌面客户端
- 手机端扫码加入房间
- 传输进度实时显示

**待测试功能**：局域网自动发现（两台电脑自动检测对方）

## 部署

```bash
# 安装 uv（如果未安装）
curl -LsSf https://astral.sh/uv/install.sh | sh

# 安装依赖
uv sync
```

## 启动

### Windows
双击 `run_script.bat`

### 其他平台
```bash
uv run python -m src.main
```

启动后打开浏览器访问 `http://localhost:8000` 或使用手机扫码。

## 使用

1. 启动程序后，界面显示本机设备
2. 手机扫码二维码加入房间
3. 点击设备卡片，选择文件发送
4. 对方确认接收后开始传输