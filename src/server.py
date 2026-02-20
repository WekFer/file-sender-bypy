import os
import asyncio
from urllib.parse import quote
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request, HTTPException
from fastapi.responses import FileResponse, StreamingResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from .config import transfer_sessions, relay_queues, local_files
from .logger import log
from .websocket import manager

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

@app.websocket("/ws/{client_id}")
async def websocket_endpoint(websocket: WebSocket, client_id: str, device_type: str = "Unknown"):
    await manager.connect(websocket, client_id, device_type)
    try:
        while True:
            data = await websocket.receive_json()
            msg_type = data.get("type")
            target_id = data.get("target_id")
            
            if target_id:
                data["sender_id"] = client_id
                
                # 修复 1：发送方发起请求时，服务器必须在内存中注册这个会话
                if msg_type == "request_transfer":
                    session_id = data.get("session_id")
                    transfer_sessions[session_id] = {
                        "sender": client_id,
                        "target": target_id,
                        "files": data.get("files", []),
                        "save_dir": None
                    }
                
                # 修复 2：接收方同意接收了
                elif msg_type == "accept_transfer":
                    session_id = data.get("session_id")
                    save_dir = data.get("save_dir")
                    if session_id in transfer_sessions:
                        transfer_sessions[session_id]["save_dir"] = save_dir
                        log("SESSION", f"✅ 目标同意接收，保存路径: {save_dir or '内存中转'}")
                        
                        # 核心修复：如果接收方是电脑且指定了保存路径
                        # 服务器可以直接把文件写进硬盘，此时立即通知发送方开始 POST 上传！
                        if save_dir:
                            sender_id = transfer_sessions[session_id]["sender"]
                            files = transfer_sessions[session_id].get("files", [])
                            for f in files:
                                await manager.send_to(sender_id, {
                                    "type": "start_upload",
                                    "file_id": f["id"],
                                    "session_id": session_id
                                })
                
                # 继续将信令转发给目标
                await manager.send_to(target_id, data)
                
    except WebSocketDisconnect:
        manager.disconnect(client_id)
        await manager.broadcast_devices()

# ----------------- 核心传输流 -----------------

@app.get("/download/{session_id}/{file_id}")
async def download_file(session_id: str, file_id: str, filename: str):
    """接收方发起 GET 请求获取文件"""
    encoded_name = quote(filename)
    headers = {"Content-Disposition": f"attachment; filename*=UTF-8''{encoded_name}"}

    # 1. 如果是 PC 发送的本地文件 (直接读取硬盘发给客户端)
    if file_id in local_files:
        path = local_files[file_id]
        log("STREAM", f"📁 直接读取本地文件提供下载: {path}")
        return FileResponse(path, headers=headers)

    # 2. 如果是 手机传手机 (开启内存中转)
    log("STREAM", f"⏳ 接收方建立通道，等待发送方上传: {filename}")
    relay_queues[file_id] = asyncio.Queue(maxsize=10) 
    
    # 修复 3：通知发送方时带上 session_id
    session = transfer_sessions.get(session_id, {})
    sender_id = session.get("sender")
    if sender_id:
        await manager.send_to(sender_id, {
            "type": "start_upload", 
            "file_id": file_id,
            "session_id": session_id
        })

    async def stream_generator():
        queue = relay_queues[file_id]
        try:
            while True:
                chunk = await queue.get()
                if chunk is None: break
                yield chunk
        except asyncio.CancelledError:
            log("STREAM", f"⚠️ 接收方意外断开: {filename}")
            raise
        finally:
            if file_id in relay_queues:
                del relay_queues[file_id]

    return StreamingResponse(stream_generator(), media_type="application/octet-stream", headers=headers)

@app.post("/upload/{session_id}/{file_id}")
async def upload_file(session_id: str, file_id: str, filename: str, request: Request):
    """发送方发起 POST 推送文件流"""
    session = transfer_sessions.get(session_id)
    if not session:
        raise HTTPException(status_code=400, detail="Invalid session")

    save_dir = session.get("save_dir")

    # 1. 目标是PC，且指定了保存目录 (直接流式写入硬盘，不占用过多内存)
    if save_dir:
        save_path = os.path.join(save_dir, filename)
        log("STREAM", f"📥 边收边写至硬盘: {save_path}")
        try:
            with open(save_path, "wb") as f:
                async for chunk in request.stream():
                    f.write(chunk)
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
        await queue.put(None) # 结束标志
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
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = '127.0.0.1'
    finally:
        s.close()
    return {"ip": f"http://{ip}:8000"}

@app.get("/")
async def get_index():
    return FileResponse("src/static/index.html")

app.mount("/static", StaticFiles(directory="src/static"), name="static")