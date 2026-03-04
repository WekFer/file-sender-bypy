import os
import asyncio
import time
from urllib.parse import quote
from fastapi import (
    FastAPI,
    WebSocket,
    WebSocketDisconnect,
    Request,
    HTTPException,
    Header,
)
from fastapi.responses import FileResponse, StreamingResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from .config import transfer_sessions, relay_queues, local_files
from .logger import log
from .websocket import manager

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.websocket("/ws/{client_id}")
async def websocket_endpoint(
    websocket: WebSocket, client_id: str, device_type: str = "Unknown"
):
    await manager.connect(websocket, client_id, device_type)
    try:
        while True:
            data = await websocket.receive_json()
            msg_type = data.get("type")
            target_id = data.get("target_id")

            if msg_type == "release_lock":
                # 手机端前端接力完成后通知释放锁
                await manager.set_transfer_lock(False, [])
                continue

            if target_id:
                data["sender_id"] = client_id
                if client_id in manager.active_connections:
                    data["sender_name"] = manager.active_connections[client_id].get(
                        "name", "Unknown"
                    )

                if msg_type == "request_transfer":
                    files_info = data.get("files", [])
                    if len(files_info) > 999:
                        await manager.send_to(
                            client_id,
                            {
                                "type": "transfer_error",
                                "message": "一次最多只能发送 999 个文件",
                            },
                        )
                        continue

                    session_id = data.get("session_id")
                    transfer_sessions[session_id] = {
                        "sender": client_id,
                        "target": target_id,
                        "files": files_info,
                        "save_dir": None,
                        "current_file_index": 0,
                    }

                elif msg_type == "accept_transfer":
                    session_id = data.get("session_id")
                    save_dir = data.get("save_dir")
                    if session_id in transfer_sessions:
                        session = transfer_sessions[session_id]
                        session["save_dir"] = save_dir
                        log(
                            "SESSION",
                            f"✅ 目标同意接收，保存路径: {save_dir or '内存中转'}",
                        )

                        sender_id = session["sender"]
                        target_id = session["target"]
                        # 全局锁定：通知其他无关设备进入忙碌状态
                        await manager.set_transfer_lock(True, [sender_id, target_id])

                        if save_dir:
                            files = session.get("files", [])
                            if files:
                                f = files[0]
                                session["current_file_index"] = 0
                                await manager.send_to(
                                    sender_id,
                                    {
                                        "type": "start_upload",
                                        "file_id": f["id"],
                                        "session_id": session_id,
                                    },
                                )

                await manager.send_to(target_id, data)

    except WebSocketDisconnect:
        manager.disconnect(client_id)
        # 如果有设备发生意外断线，直接广播强制解除局域网内的传输锁定，防止其他设备永久卡死
        await manager.set_transfer_lock(False, [])
        await manager.broadcast_devices()


# ----------------- 核心传输流 -----------------


@app.get("/download/{session_id}/{file_id}")
async def download_file(session_id: str, file_id: str, filename: str):
    """接收方发起 GET 请求获取文件"""
    encoded_name = quote(filename)
    headers = {"Content-Disposition": f"attachment; filename*=UTF-8''{encoded_name}"}

    if file_id in local_files:
        path = local_files[file_id]
        log("STREAM", f"📁 直接读取本地文件提供下载: {path}")
        return FileResponse(path, headers=headers)

    log("STREAM", f"⏳ 接收方建立通道，等待发送方上传: {filename}")
    relay_queues[file_id] = asyncio.Queue(maxsize=10)

    session = transfer_sessions.get(session_id, {})
    sender_id = session.get("sender")
    if sender_id:
        await manager.send_to(
            sender_id,
            {"type": "start_upload", "file_id": file_id, "session_id": session_id},
        )

    async def stream_generator():
        queue = relay_queues[file_id]
        try:
            while True:
                chunk = await queue.get()
                if chunk is None:
                    break
                yield chunk
        except asyncio.CancelledError:
            log("STREAM", f"⚠️ 接收方意外断开: {filename}")
            raise
        finally:
            if file_id in relay_queues:
                del relay_queues[file_id]

    return StreamingResponse(
        stream_generator(), media_type="application/octet-stream", headers=headers
    )


@app.post("/upload/{session_id}/{file_id}")
async def upload_file(
    session_id: str,
    file_id: str,
    filename: str,
    request: Request,
    content_length: int = Header(0, alias="Content-Length"),
):
    """发送方发起 POST 推送文件流"""
    session = transfer_sessions.get(session_id)
    if not session:
        raise HTTPException(status_code=400, detail="Invalid session")

    sender_id = session.get("sender")
    target_id = session.get("target")
    save_dir = session.get("save_dir")
    total_size = int(content_length) if content_length else 1  # 避免除 0 错误

    received_bytes = 0
    last_broadcast_time = 0.0

    async def broadcast_progress(current_bytes, is_finished=False):
        nonlocal last_broadcast_time
        now = time.time()
        # 控制 0.5s 广播一次，或者是最后一次直接发
        if is_finished or (now - last_broadcast_time > 0.5):
            # 计算会话总大小和已完成字节数
            files = session.get("files", [])
            total_session_size = sum(f.get("size", 0) for f in files)
            current_idx = session.get("current_file_index", 0)
            bytes_finished = sum(
                files[i].get("size", 0) for i in range(current_idx) if i < len(files)
            )

            progress_event = {
                "type": "transfer_progress",
                "session_id": session_id,
                "file_id": file_id,
                "filename": filename,
                "loaded": current_bytes,
                "total": total_size,
                "finished": is_finished,
                "sender_id": sender_id,
                "total_session_size": total_session_size,
                "bytes_finished": bytes_finished,
            }
            # 同时发给发送端和接收端
            if sender_id and sender_id != "SERVER_PC":
                await manager.send_to(sender_id, progress_event)
            if target_id:
                await manager.send_to(target_id, progress_event)

            last_broadcast_time = now

    async def trigger_next_upload(is_download=False):
        """传输完一个文件后，触发下一个文件的传输（如果是PC保存模式）"""
        if not save_dir:
            return  # 手机端内存中转由前端驱动接力下载，不需要服务端在此发信

        current_idx = session.get("current_file_index", 0) + 1
        session["current_file_index"] = current_idx
        files = session.get("files", [])

        if current_idx < len(files):
            f = files[current_idx]
            await manager.send_to(
                sender_id,
                {"type": "start_upload", "file_id": f["id"], "session_id": session_id},
            )
        else:
            # 该批次串行全部结束
            await manager.set_transfer_lock(False, [])

    # 1. 目标是PC，且指定了保存目录
    if save_dir:
        save_path = os.path.join(save_dir, filename)
        log("STREAM", f"📥 边收边写至硬盘: {save_path}")
        try:
            with open(save_path, "wb") as f:
                async for chunk in request.stream():
                    f.write(chunk)
                    received_bytes += len(chunk)
                    await broadcast_progress(received_bytes)

            await broadcast_progress(received_bytes, is_finished=True)
            await trigger_next_upload()
            return {"status": "ok"}
        except Exception as e:
            log("ERROR", f"写入失败: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    # 2. 目标是手机端，走内存 Relay 到 GET 请求
    queue = relay_queues.get(file_id)
    if not queue:
        log("ERROR", f"❌ 找不到对应的数据管道 {file_id}")
        raise HTTPException(status_code=400, detail="Relay queue not found")

    log("STREAM", f"🚀 开始内存中转上传: {filename}")
    try:
        async for chunk in request.stream():
            await queue.put(chunk)
            received_bytes += len(chunk)
            await broadcast_progress(received_bytes)

        await queue.put(None)  # 结束标志
        await broadcast_progress(received_bytes, is_finished=True)
        # 不调用 trigger_next_upload，因为接收方通过下载流知道完成并在前端接力
        log("STREAM", f"✅ 内存中转完成: {filename}")
        return {"status": "ok"}
    except Exception as e:
        log("ERROR", f"中转中断: {e}")
        await queue.put(None)
        raise HTTPException(status_code=500)


# 其他基础路由
import socket


@app.get("/get_ip")
async def get_ip():
    hostname = socket.gethostname()
    all_ips = socket.gethostbyname_ex(hostname)[2]

    log("DEBUG", f"=== 取本机IP调试信息 ===", force=True)
    log("DEBUG", f"本机主机名: {hostname}", force=True)
    log("DEBUG", f"所有绑定的 IPv4 地址: {all_ips}", force=True)

    # 智能过滤策略：优先选择常见的家用局域网网段 (192.168.x.x, 10.x.x.x)
    # 并且排除掉本地环回 (127.) 和一些常见的虚拟/代理网段 (198.18 等)
    valid_ips = [
        ip
        for ip in all_ips
        if ip.startswith("192.168.")
        or ip.startswith("10.")
        or (ip.startswith("172.") and 16 <= int(ip.split(".")[1]) <= 31)
    ]

    if valid_ips:
        # 如果找到局域网 IP，直接取第一个
        ip = valid_ips[0]
        log("DEBUG", f"智能匹配到的真实局域网 IP: {ip}", force=True)
    else:
        # 回退策略：如果以上都不中，用通用的 8.8.8.8 探测
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            log("DEBUG", f"基于 8.8.8.8 路由探测到的推荐 IP: {ip}", force=True)
        except Exception as e:
            ip = "127.0.0.1"
            log("DEBUG", f"探测 IP 失败, 回退到 127.0.0.1: {e}", force=True)
        finally:
            s.close()

    log("DEBUG", f"========================", force=True)
    return {"ip": f"http://{ip}:8000"}


@app.get("/")
async def get_index():
    return FileResponse("src/static/index.html")


app.mount("/static", StaticFiles(directory="src/static"), name="static")
