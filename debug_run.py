# debug_run.py
import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "web_app.app.main:app",   # 你的 FastAPI 实例路径
        host="127.0.0.1",
        port=8000,
        workers=1,                # 必须为 1，否则子进程无法调试
        reload=False              # 调试时务必关闭 reload
    )