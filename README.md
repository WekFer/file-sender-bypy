# File Sender (ByPy)

局域网文件传输工具。

## 功能

- 同一局域网内设备互传文件
- 电脑端显示为桌面客户端
- 手机端扫码加入房间
- 传输进度实时显示

## 下载使用（普通用户）

### 下载

从 [Releases](https://github.com/WekFer/file-sender-bypy/releases) 下载最新的 `file_sender_bypy.zip`

### 使用方法

1. 解压 zip 文件
2. 进入解压后的文件夹，双击 `file_sender_bypy.exe` 启动
3. 程序会显示本设备卡片和二维码
4. 手机扫描二维码（在同一局域网内），即可加入房间
5. 点击设备卡片，选择文件发送
6. 对方确认接收后开始传输

### 目录结构

```
file_sender_bypy/
├── file_sender_bypy.exe   # 主程序
├── _internal/             # 依赖文件（勿删）
└── app.log                # 运行日志（如遇问题可查看）
```

---

## 开发指南

### 环境要求

- Python 3.12+
- [uv](https://astral.sh/uv) 包管理器

### 开发环境启动

```bash
# 安装依赖
uv sync

# 启动（Windows）
双击 run_script.bat

# 启动（其他平台）
uv run python -m src.main
```

### 打包发布

使用 `build.bat` 脚本自动打包：

```bash
# 直接双击 build.bat 或在命令行运行
build.bat
```

打包产物输出到 `dist/file_sender_bypy/`，包含：
- `file_sender_bypy.exe` - 主程序
- `_internal/` - 依赖文件
- `static/` - 前端资源（自动复制）

### 脚本说明

| 脚本 | 用途 |
|------|------|
| `build.bat` | 自动清理、构建、打包、复制静态文件 |
| `run_script.bat` | 开发环境启动脚本 |
| `main.spec` | PyInstaller 配置文件 |
| `run_main.py` | 打包入口脚本 |

### 常见问题

**Q: 运行时没有显示本设备卡片？**

A: 确认 static 目录路径是否正确。需要确保 `static` 文件夹中包含 `index.html` 和 `qrcode.min.js`。

**Q: 如何开启调试模式？**

A: 修改 `src/config.py` 中的 `DEBUG_MODE = True`，然后重新打包。

---

## 技术栈

- **后端**: FastAPI + uvicorn + websockets
- **前端**: 原生 HTML/JS
- **桌面端**: pywebview (Edge WebView2)
- **打包**: PyInstaller