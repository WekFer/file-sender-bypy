"""
REST API 路由层

处理 HTTP 请求：/download、/upload、/get_ip
路由函数只做一件事：解析请求 -> 调用 Services -> 返回结果
"""

import os
import asyncio
import time
from urllib.parse import quote
from fastapi import (
    APIRouter,
    Request,
    HTTPException,
    Header,
)
from fastapi.responses import FileResponse, StreamingResponse, Response

from ..services.transfer_service import transfer_service
from ..core.state import app_state
from ..logger import log
from ..api.utils.network import get_recommended_ip


router = APIRouter()


# ==================== 文件下载 ====================


@router.get("/download/{session_id}/{file_id}")
async def download_file(session_id: str, file_id: str, filename: str):
    """
    接收方发起 GET 请求获取文件

    如果是本地直接文件，直接返回 FileResponse
    如果是中转模式，创建流式响应等待发送方上传
    """
    encoded_name = quote(filename)
    headers = {"Content-Disposition": f"attachment; filename*=UTF-8''{encoded_name}"}

    # 1. 检查本地文件
    local_path = app_state.get_file_path(file_id)
    if local_path:
        log("STREAM", f"📁 直接读取本地文件提供下载: {local_path}")
        return FileResponse(local_path, headers=headers)

    # 2. 中转模式：等待发送方上传
    log("STREAM", f"⏳ 接收方建立通道，等待发送方上传: {filename}")

    # 创建中转队列
    queue = transfer_service.create_relay_queue(file_id)

    # 通知发送方开始上传
    session = transfer_service.get_session_dict(session_id)
    if session:
        sender_id = session.get("sender")
        if sender_id:
            from .websocket import ws_manager

            await ws_manager.send_to(
                sender_id,
                {"type": "start_upload", "file_id": file_id, "session_id": session_id},
            )

    # 流式生成器
    async def stream_generator():
        try:
            while True:
                chunk = await queue.get()
                if chunk is None:  # 结束标志
                    break
                yield chunk
        except asyncio.CancelledError:
            log("STREAM", f"⚠️ 接收方意外断开: {filename}")
            raise
        finally:
            # 清理队列
            transfer_service.remove_relay_queue(file_id)

    return StreamingResponse(
        stream_generator(), media_type="application/octet-stream", headers=headers
    )


# ==================== 文件上传 ====================


@router.post("/upload/{session_id}/{file_id}")
async def upload_file(
    session_id: str,
    file_id: str,
    filename: str,
    request: Request,
    content_length: int = Header(0, alias="Content-Length"),
):
    """
    发送方发起 POST 推送文件流

    根据目标设备类型选择：
    - PC 端保存到磁盘
    - 手机端走内存 Relay 到 GET 请求
    """
    session = transfer_service.get_session_dict(session_id)
    if not session:
        raise HTTPException(status_code=400, detail="Invalid session")

    sender_id = session.get("sender")
    target_id = session.get("target")
    save_dir = session.get("save_dir")
    total_size = int(content_length) if content_length else 1

    received_bytes = 0
    last_broadcast_time = 0.0

    async def broadcast_progress(current_bytes: int, is_finished: bool = False):
        """广播传输进度"""
        nonlocal last_broadcast_time
        now = time.time()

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

            # 发送给发送端和接收端
            from .websocket import ws_manager

            if sender_id and sender_id != "SERVER_PC":
                await ws_manager.send_to(sender_id, progress_event)
            if target_id:
                await ws_manager.send_to(target_id, progress_event)

            last_broadcast_time = now

    async def trigger_next_upload():
        """传输完一个文件后，触发下一个文件的传输"""
        if not save_dir:
            return  # 手机端内存中转由前端驱动

        has_more = transfer_service.advance_file_index(session_id)

        if has_more:
            next_file = transfer_service.get_next_file(session_id)
            if next_file and sender_id:
                from .websocket import ws_manager

                await ws_manager.send_to(
                    sender_id,
                    {
                        "type": "start_upload",
                        "file_id": next_file["id"],
                        "session_id": session_id,
                    },
                )
        else:
            # 全部结束，释放锁定
            from .websocket import ws_manager

            await ws_manager.set_transfer_lock(False, [])

    # 模式 1：目标 PC，保存到磁盘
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

    # 模式 2：目标手机，内存 Relay
    queue = transfer_service.get_relay_queue(file_id)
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
        log("STREAM", f"✅ 内存中转完成: {filename}")
        return {"status": "ok"}
    except Exception as e:
        log("ERROR", f"中转中断: {e}")
        await queue.put(None)
        raise HTTPException(status_code=500)


# ==================== 辅助接口 ====================


@router.get("/get_ip")
async def get_ip():
    """获取本机服务器 IP"""
    ip = get_recommended_ip()
    return {"ip": f"http://{ip}:8000"}


@router.get("/")
async def get_index():
    """获取首页"""
    return FileResponse("src/static/index.html")
