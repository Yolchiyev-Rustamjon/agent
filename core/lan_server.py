"""
core/lan_server.py — Har bir agentda ishlaydigan LAN server

UDP 7748 — broadcast tinglaydi + yuboradi (har 60 sek)
TCP 7749 — HTTP server
    GET  /status  → pc_name, ip, org_slug, holat
    POST /command → disable / enable

Token = org_slug + ":" + admin_parol_hash birinchi 32 belgisi
"""

import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

LAN_PORT           = 7749
BROADCAST_PORT     = 7748
_server_thread     = None
_httpd             = None
_broadcast_running = False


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


def _get_org_slug() -> str:
    try:
        from core.cert import get_org_slug
        return get_org_slug()
    except Exception:
        return ""


def _get_status_dict() -> dict:
    from core.config import USERNAME, DEVICE_UUID
    from core.disable_manager import is_disabled, get_lock_state
    return {
        "pc_name":    _get_pc_name(),
        "ip":         _get_local_ip(),
        "username":   USERNAME,
        "device_uuid": DEVICE_UUID,
        "org_slug":   _get_org_slug(),
        "state":      get_lock_state(),
        "disabled":   is_disabled(),
    }


# ── UDP Broadcast ─────────────────────────────────────────────────────────

def _broadcast_loop():
    """Har 60 sek UDP broadcast yuboradi — boshqa agentlar topsin."""
    global _broadcast_running
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.settimeout(1)

    while _broadcast_running:
        try:
            info = _get_status_dict()
            msg  = json.dumps(info).encode()
            sock.sendto(msg, ("<broadcast>", BROADCAST_PORT))
        except Exception as e:
            print(f"[lan-server] broadcast error: {e}")

        for _ in range(600):
            if not _broadcast_running:
                break
            time.sleep(0.1)

    sock.close()


def _broadcast_listener_loop():
    """Boshqa agentlarning broadcast xabarlarini tinglaydi va peers.json ga saqlaydi."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.settimeout(2)
    try:
        sock.bind(("", BROADCAST_PORT))
    except Exception as e:
        print(f"[lan-server] broadcast listener bind error: {e}")
        return

    my_ip = _get_local_ip()

    while _broadcast_running:
        try:
            data, addr = sock.recvfrom(4096)
            sender_ip  = addr[0]
            if sender_ip == my_ip:
                continue

            try:
                info     = json.loads(data.decode())
                my_slug  = _get_org_slug()
                if my_slug and info.get("org_slug") != my_slug:
                    continue
                _save_peer(sender_ip, info)
            except Exception:
                pass
        except socket.timeout:
            pass
        except Exception as e:
            if _broadcast_running:
                print(f"[lan-server] listener error: {e}")

    sock.close()


def _save_peer(ip: str, info: dict):
    """peers.json ga yangi PC ni qo'shadi/yangilaydi."""
    import os
    appdata    = os.environ.get("APPDATA", "")
    peers_file = os.path.join(appdata, "ADBioGuard", "peers.json")
    try:
        os.makedirs(os.path.dirname(peers_file), exist_ok=True)
        peers = {}
        if os.path.exists(peers_file):
            with open(peers_file) as f:
                peers = json.load(f)
        info["last_seen"] = int(time.time())
        peers[ip] = info
        with open(peers_file, "w") as f:
            json.dump(peers, f)
    except Exception as e:
        print(f"[lan-server] save peer error: {e}")


# ── HTTP Server ───────────────────────────────────────────────────────────

class _Handler(BaseHTTPRequestHandler):

    def log_message(self, format, *args):
        pass

    def _send_json(self, code: int, data: dict):
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/status":
            self._send_json(200, _get_status_dict())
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

            cmd   = payload.get("cmd", "")
            token = payload.get("admin_token", "")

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

            else:
                self._send_json(400, {"error": f"unknown cmd: {cmd}"})
        else:
            self._send_json(404, {"error": "not found"})


def _verify_admin_token(token: str) -> bool:
    """Token = org_slug + ':' + admin_hash birinchi 32 belgisi."""
    if not token:
        return False
    try:
        from core.offline import get_admin_token
        import hmac
        org_slug = _get_org_slug()
        expected = f"{org_slug}:{get_admin_token()}"
        return hmac.compare_digest(token.strip(), expected.strip())
    except Exception:
        return False


def get_admin_token_full() -> str:
    """UI uchun to'liq token qaytaradi."""
    try:
        from core.offline import get_admin_token
        org_slug = _get_org_slug()
        return f"{org_slug}:{get_admin_token()}"
    except Exception:
        return ""


# ── Start / Stop ──────────────────────────────────────────────────────────

def start_lan_server():
    global _server_thread, _httpd, _broadcast_running

    try:
        _httpd = HTTPServer(("0.0.0.0", LAN_PORT), _Handler)
        _server_thread = threading.Thread(target=_httpd.serve_forever, daemon=True)
        _server_thread.start()
        print(f"[lan-server] HTTP started on port {LAN_PORT} | ip={_get_local_ip()}")
    except Exception as e:
        print(f"[lan-server] HTTP start error: {e}")

    _broadcast_running = True
    threading.Thread(target=_broadcast_loop, daemon=True).start()
    threading.Thread(target=_broadcast_listener_loop, daemon=True).start()
    print(f"[lan-server] UDP broadcast started on port {BROADCAST_PORT}")


def stop_lan_server():
    global _httpd, _broadcast_running
    _broadcast_running = False
    if _httpd:
        try:
            _httpd.shutdown()
        except Exception:
            pass
        _httpd = None
