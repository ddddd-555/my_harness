"""在同一进程中启动 Uvicorn 和桌面窗口，窗口关闭时停止服务。"""

import ctypes
import socket
import threading
import time


def main() -> None:
    """先绑定回环地址上的空闲端口，再等待应用完成初始化。"""
    # 在启动错误处理范围内导入，双击运行时也能提示缺少的桌面依赖。
    import uvicorn
    import webview

    from .backend.main import app

    host = "127.0.0.1"
    with socket.socket() as listener:
        listener.bind((host, 0))
        port = listener.getsockname()[1]
        config = uvicorn.Config(
            app, host=host, port=port, access_log=False, log_config=None,
            timeout_graceful_shutdown=2, proxy_headers=False,
        )
        server = uvicorn.Server(config)
        worker = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        worker.start()
        try:
            deadline = time.monotonic() + 20
            while not server.started:
                if not worker.is_alive() or time.monotonic() >= deadline:
                    raise RuntimeError("服务未能启动，请检查根目录 .env 中的模型配置。")
                time.sleep(0.05)

            webview.create_window(
                "My Harness", f"http://{host}:{port}/",
                width=840, height=680, min_size=(420, 420),
                text_select=True, background_color="#ffffff",
            )
            webview.start(gui="edgechromium")
        finally:
            server.should_exit = True
            worker.join(timeout=3)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        message = (
            f"启动失败（{type(exc).__name__}）。请检查 Agent 代码、项目根目录的 .env、"
            "桌面依赖和 Edge WebView2。\n\n可在项目目录运行 "
            ".venv\\Scripts\\python.exe -m app.launcher 查看详情。"
        )
        ctypes.windll.user32.MessageBoxW(None, message, "My Harness", 0x10)
        raise
