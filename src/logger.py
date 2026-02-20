import datetime
from .config import DEBUG_MODE

def log(tag: str, msg: str, force: bool = False):
    if DEBUG_MODE or force:
        time_str = datetime.datetime.now().strftime("%H:%M:%S")
        print(f"[{time_str}] [{tag}] {msg}")