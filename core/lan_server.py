"""
core/lan_server.py — Har bir agentda ishlaydigan LAN server

UDP 7748 — broadcast: org dagi PC lar bir-birini topadi
TCP 7749 — HTTP: holat va buyruqlar

Broadcast xabari:
  {"pc_name": "PC-001", "ip": "10.0.1.5", "org_slug": "company"}

HTTP endpoints:
  GET  /status    → pc_name, ip, username, org_slug, holat
  POST /command   → disable / enable (token tekshiruvi bilan)
"""

import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

UDP_PORT  = 7748
HTTP_PORT = 7749
BROADCAST_INTERVAL = 60   # sek

_httpd          = None
_broadcast_stop = threading.Event()


# ── Yordamchi ─────────────────────────────────────────────────────────────

def get_local_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def get_pc_name() -> str:
    return socket.gethostname()


# ── UDP Broadcast ──────────────────────────────────────────────────────────

def _broadcast_loop():
    """Har 60 sek UDP broadcast yuboradi — boshqa agentlar eshitadi."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.settimeout(1)

    while not _broadcast_stop.is_set():
        try:
            from core.cert import get_org_slug
            from core.config import USERNAME
            from core.disable_manager import get_lock_state

            msg = json.dumps({
                "pc_name":  get_pc_name(),
                "ip":       get_local_ip(),
                "username": USERNAME,
                "org_slug": get_org_slug(),
                "state":    get_lock_state(),
            }).encode()

            sock.sendto(msg, ("<broadcast>", UDP_PORT))
        except Exception as e:
            print(f"[lan-broadcast] xato: {e}")

        # 60 sek kutamiz, lekin stop bo'lsa chiqamiz
        for _ in range(BROADCAST_INTERVAL * 10):
            if _broadcast_stop.is_set():
                break
            time.sleep(0.1)

    sock.close()


def _listen_loop():
    """UDP broadcast ni eshitadi — boshqa agentlarni peers.json ga yozadi."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind(("", UDP_PORT))
    except Exception as e:
        print(f"[lan-listen] bind xato: {e}")
        return
    sock.settimeout(2)

    while not _broadcast_stop.is_set():
        try:
            data, addr = sock.recvfrom(1024)
            info = json.loads(data.decode())
            ip   = info.get("ip") or addr[0]
            info["ip"] = ip

            # Faqat bir xil org_slug
            from core.cert import get_org_slug
            my_slug = get_org_slug()
            if my_slug and info.get("org_slug") == my_slug:
                _update_peer(info)
        except socket.timeout:
            continue
        except Exception:
            continue

    sock.close()


# ── Peers.json ────────────────────────────────────────────────────────────

import os
APPDATA    = os.environ.get("APPDATA", "")
PEERS_FILE = os.path.join(APPDATA, "ADBioGuard", "peers.json")
_peers_lock = threading.Lock()


def _update_peer(info: dict):
    """Topilgan PC ni peers.json ga qo'shadi/yangilaydi."""
    import time as _time
    info["last_seen"] = int(_time.time())

    with _peers_lock:
        peers = _load_peers_raw()
        # IP bo'yicha yangilash
        found = False
        for i, p in enumerate(peers):
            if p.get("ip") == info.get("ip"):
                peers[i] = info
                found = True
                break
        if not found:
            peers.append(info)

        os.makedirs(os.path.dirname(PEERS_FILE), exist_ok=True)
        with open(PEERS_FILE, "w") as f:
            json.dump(peers, f)


def _load_peers_raw() -> list:
    try:
        with open(PEERS_FILE) as f:
            return json.load(f)
    except Exception:
        return []


def get_peers() -> list:
    """Saqlangan peers ro'yxatini qaytaradi (offline bor bo'lsa ham)."""
    with _peers_lock:
        peers = _load_peers_raw()

    # Eski (>5 daqiqa) peers ni offline deb belgilaymiz
    import time as _time
    now = int(_time.time())
    result = []
    for p in peers:
        last = p.get("last_seen", 0)
        if now - last > 300:
            p["state"] = "offline"
        result.append(p)
    return result


# ── HTTP Server ────────────────────────────────────────────────────────────

class _Handler(BaseHTTPRequestHandler):

    def log_message(self, format, *args):
        pass

    def _json(self, code: int, data: dict):
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/status":
            from core.config import USERNAME, DEVICE_UUID
            from core.cert import get_org_slug
            from core.disable_manager import get_lock_state, is_disabled
            self._json(200, {
                "pc_name":   get_pc_name(),
                "ip":        get_local_ip(),
                "username":  USERNAME,
                "org_slug":  get_org_slug(),
                "state":     get_lock_state(),
                "disabled":  is_disabled(),
            })
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/command":
            self._json(404, {"error": "not found"})
            return

        length = int(self.headers.get("Content-Length", 0))
        body   = self.rfile.read(length)
        try:
            payload = json.loads(body)
        except Exception:
            self._json(400, {"error": "bad json"})
            return

        # Token tekshiruvi
        token = payload.get("token", "")
        from core.offline import get_admin_token
        expected = get_admin_token()
        if not expected or not __import__("hmac").compare_digest(token, expected):
            self._json(403, {"error": "forbidden"})
            return

        cmd = payload.get("cmd", "")
        if cmd == "disable":
            from core.disable_manager import do_disable
            threading.Thread(target=do_disable, daemon=True).start()
            self._json(200, {"ok": True})
        elif cmd == "enable":
            from core.disable_manager import do_enable
            threading.Thread(target=do_enable, daemon=True).start()
            self._json(200, {"ok": True})
        else:
            self._json(400, {"error": f"unknown cmd: {cmd}"})


# ── Start / Stop ──────────────────────────────────────────────────────────

def start_lan_server():
    """UDP broadcast + listen + HTTP serverni ishga tushiradi."""
    global _httpd
    _broadcast_stop.clear()

    # UDP broadcast
    threading.Thread(target=_broadcast_loop, daemon=True).start()
    # UDP listen
    threading.Thread(target=_listen_loop, daemon=True).start()
    # HTTP server
    try:
        _httpd = HTTPServer(("0.0.0.0", HTTP_PORT), _Handler)
        threading.Thread(target=_httpd.serve_forever, daemon=True).start()
        print(f"[lan-server] started | ip={get_local_ip()} | udp={UDP_PORT} | http={HTTP_PORT}")
    except Exception as e:
        print(f"[lan-server] HTTP start xato: {e}")


def stop_lan_server():
    global _httpd
    _broadcast_stop.set()
    if _httpd:
        try:
            _httpd.shutdown()
        except Exception:
            pass
        _httpd = None
