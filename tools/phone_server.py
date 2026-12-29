"""Show the live demo on phones through the laptop, when the ESP32 Wi-Fi is off.

1. Turn on the laptop's hotspot and run: python tools/phone_server.py
2. Open the dashboard address it prints in Chrome or Edge and connect the ESP32.
3. Phones join the hotspot and open the phone address.

The dashboard posts every answer here and phones read the latest one once a second.
Meant for a local demo only: there is no login.
"""
import json
import socket
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORT = 8000
DASHBOARD = Path(__file__).resolve().parent.parent / "dashboard"

latest = {"n": 0}
received_at = None


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DASHBOARD), **kwargs)

    def log_message(self, *args):
        pass

    def reply(self, code, body=b"", content_type="text/plain"):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.rstrip("/") == "/phone":
            page = (DASHBOARD / "phone" / "phone.html").read_bytes()
            self.reply(200, page, "text/html; charset=utf-8")
        elif self.path.startswith("/data"):
            age = int((time.time() - received_at) * 1000) if received_at else 0
            body = {"src": "relais PC", **latest, "age_ms": age}
            self.reply(200, json.dumps(body).encode(), "application/json")
        else:
            super().do_GET()

    def do_POST(self):
        global latest, received_at
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if self.path != "/push":
            self.reply(404)
            return
        try:
            data = json.loads(body)
        except ValueError:
            self.reply(400)
            return
        latest, received_at = data, time.time()
        self.reply(200)


def local_address():
    """Address of this machine on the network. Connecting a UDP socket sends nothing."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


if __name__ == "__main__":
    print(f"Dashboard: http://localhost:{PORT}/")
    print(f"Phones:    http://{local_address()}:{PORT}/phone")
    print("On a Windows hotspot the laptop is usually 192.168.137.1. Ctrl+C to stop.")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
