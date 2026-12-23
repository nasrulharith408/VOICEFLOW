import socket
import threading

import webview
from waitress import serve

from app import app


def _free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


if __name__ == "__main__":
    port = _free_port()
    thread = threading.Thread(
        target=lambda: serve(app, host="127.0.0.1", port=port, threads=8),
        daemon=True,
    )
    thread.start()
    webview.create_window(
        "VoiceFlow",
        f"http://127.0.0.1:{port}",
        width=1280,
        height=800,
        resizable=True,
    )
    webview.start()
