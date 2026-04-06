"""
core/lan_server.py — Har bir agentda ishlaydigan mini HTTP server (port 7749)

Endpoints:
  GET  /status    → PC nomi, IP, username, holat
  POST /command   → admin buyrug'i: disable / enable / uninstall
"""

import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

LAN_PORT = 7749
_server_thread = None
_httpd = None


def _get_local_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def _get_pc_name() -> str:
    return socket.gethostname()


class _Handler(BaseHTTPRequestHandler):

    def log_message(self, format, *args):
        pass  # logni o'chiramiz

    def _send_json(self, code: int, data: dict):
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/status":
            from core.config import USERNAME, DEVICE_UUID
            from core.disable_manager import is_disabled, get_lock_state
            self._send_json(200, {
                "pc_name":    _get_pc_name(),
                "ip":         _get_local_ip(),
                "username":   USERNAME,
                "device_uuid": DEVICE_UUID,
                "state":      get_lock_state(),   # locked / unlocked / disabled
                "disabled":   is_disabled(),
            })
        else:
            self._send_json(404, {"error": "not found"})

    def do_POST(self):
        if self.path == "/command":
            length = int(self.headers.get("Content-Length", 0))
            body   = self.rfile.read(length)
            try:
                payload = json.loads(body)
            except Exception:
                self._send_json(400, {"error": "bad json"})
                return

            cmd = payload.get("cmd", "")
            token = payload.get("admin_token", "")

            # Token tekshiruvi
            if not _verify_admin_token(token):
                self._send_json(403, {"error": "forbidden"})
                return

            if cmd == "disable":
                from core.disable_manager import do_disable
                threading.Thread(target=do_disable, daemon=True).start()
                self._send_json(200, {"ok": True, "cmd": "disable"})

            elif cmd == "enable":
                from core.disable_manager import do_enable
                threading.Thread(target=do_enable, daemon=True).start()
                self._send_json(200, {"ok": True, "cmd": "enable"})

            elif cmd == "uninstall":
                from core.disable_manager import do_uninstall
                threading.Thread(target=do_uninstall, daemon=True).start()
                self._send_json(200, {"ok": True, "cmd": "uninstall"})

            else:
                self._send_json(400, {"error": f"unknown cmd: {cmd}"})
        else:
            self._send_json(404, {"error": "not found"})


def _verify_admin_token(token: str) -> bool:
    """
    Admin token tekshiruvi.
    Token = PBKDF2 hash (offline admin parol) ning birinchi 16 byte hex.
    """
    if not token:
        return False
    try:
        from core.offline import get_admin_token
        expected = get_admin_token()
        if not expected:
            return False
        import hmac
        return hmac.compare_digest(token.strip(), expected.strip())
    except Exception:
        return False


def start_lan_server():
    """LAN serverni fon threadda ishga tushiradi."""
    global _server_thread, _httpd
    try:
        _httpd = HTTPServer(("0.0.0.0", LAN_PORT), _Handler)
        _server_thread = threading.Thread(target=_httpd.serve_forever, daemon=True)
        _server_thread.start()
        print(f"[lan-server] started on port {LAN_PORT} | ip={_get_local_ip()}")
    except Exception as e:
        print(f"[lan-server] start error: {e}")


def stop_lan_server():
    global _httpd
    if _httpd:
        try:
            _httpd.shutdown()
        except Exception:
            pass
        _httpd = None
