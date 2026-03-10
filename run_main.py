"""
程序入口脚本 - PyInstaller 打包入口
"""

import sys
import os
import datetime
import traceback

# 【核心修复】防止 console=False 时 print 和 uvicorn 日志导致程序后台崩溃
if sys.platform == "win32" and getattr(sys, "frozen", False):

    class NullWriter:
        def write(self, *args, **kwargs):
            pass

        def flush(self, *args, **kwargs):
            pass

        def isatty(self):
            return False

    # 将标准输出和错误重定向到黑洞
    sys.stdout = NullWriter()
    sys.stderr = NullWriter()

# 判断是否打包环境
if getattr(sys, "frozen", False):
    base_dir = sys._MEIPASS
else:
    base_dir = os.path.dirname(os.path.abspath(__file__))

# 添加父目录到 Python 路径，让 src 可以作为包导入
parent_dir = os.path.dirname(base_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)


def write_log(msg: str):
    """写入日志文件"""
    log_path = os.path.join(os.path.dirname(base_dir), "app.log")
    try:
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(msg + "\n")
    except Exception:
        pass


# 运行 main 函数
if __name__ == "__main__":
    try:
        os.chdir(base_dir)
        from src.main import main

        main()
    except Exception as e:
        error_msg = (
            f"[{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] FATAL: {e}"
        )
        print(error_msg)
        write_log(error_msg)

        tb = traceback.format_exc()
        print(tb)
        write_log(tb)

        # 打包后不等待输入，让程序安静退出
        if getattr(sys, "frozen", False):
            pass  # 静默退出
        else:
            input("Press Enter to exit...")
