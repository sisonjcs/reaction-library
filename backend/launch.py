from __future__ import annotations

import socket
import webbrowser
from pathlib import Path

import uvicorn

from .app.config import HOST, PORT
from .app.security import get_token


def lan_ip() -> str:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


def main() -> None:
    token = get_token()
    ip = lan_ip()
    phone_url = f"http://{ip}:{PORT}/?token={token}"
    local_url = f"http://127.0.0.1:{PORT}/?token={token}"
    print("Reaction Library is starting.")
    print(f"PC:     {local_url}")
    print(f"Phone:  {phone_url}")
    print("Make sure the phone is on the same Wi-Fi network.")
    print("Keep this window open while using the app.")
    try:
        webbrowser.open(local_url)
    except Exception:
        pass
    uvicorn.run("backend.app.main:app", host=HOST, port=PORT, reload=False)


if __name__ == "__main__":
    main()
