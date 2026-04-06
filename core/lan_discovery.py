"""
core/lan_discovery.py — LAN orqali org PC larini topish

Ishlash mantiq:
  1. peers.json dan avvalgi PC lar yuklanadi
  2. Broadcast (UDP 7748) xabarlarini tinglaydi — yangi PC lar qo'shiladi
  3. Har 60 sek HTTP /status so'rovi bilan holatlar yangilanadi
  4. org_slug filter — faqat bir xil org PC lari ko'rinadi
  5. Callback orqali UI ga xabar beradi
"""

import json
import os
import socket
import threading
import time
import urllib.request

LAN_PORT       = 7749
BROADCAST_PORT = 7748
REFRESH_SEC    = 60
PEER_TIMEOUT   = 300  # 5 daqiqa ko'rinmasa — offline deb belgilanadi

APPDATA    = os.environ.get("APPDATA", "")
PEERS_FILE = os.path.join(APPDATA, "ADBioGuard", "peers.json")

_devices   : dict = {}   # ip → device_info
_running   = False
_lock      = threading.Lock()
_on_update = None


# ── Yordamchi ─────────────────────────────────────────────────────────────

def _get_local_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def _get_org_slug() -> str:
    try:
        from core.cert import get_org_slug
        return get_org_slug()
    except Exception:
        return ""


def _load_peers() -> dict:
    """peers.json dan avvalgi PC larni yuklaydi."""
    if not os.path.exists(PEERS_FILE):
        return {}
    try:
        with open(PEERS_FILE) as f:
            return json.load(f)
    except Exception:
        return {}


def _save_peers(peers: dict):
    try:
        os.makedirs(os.path.dirname(PEERS_FILE), exist_ok=True)
        with open(PEERS_FILE, "w") as f:
            json.dump(peers, f)
    except Exception:
        pass


# ── HTTP status tekshiruvi ────────────────────────────────────────────────

def _fetch_status(ip: str) -> dict | None:
    """Bitta IP ga HTTP /status so'rov yuboradi."""
    try:
        url = f"http://{ip}:{LAN_PORT}/status"
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=2) as r:
            data = json.loads(r.read())
            data["ip"] = ip
            return data
    except Exception:
        return None


def _refresh_all_statuses():
    """Barcha saqlangan PC larning holatini yangilaydi."""
    with _lock:
        ips = list(_devices.keys())

    my_ip  = _get_local_ip()
    my_slug = _get_org_slug()

    def _worker(ip):
        if ip == my_ip:
            return
        info = _fetch_status(ip)
        if info:
            # org_slug filtri
            if my_slug and info.get("org_slug") != my_slug:
                return
            info["last_seen"] = int(time.time())
            with _lock:
                _devices[ip] = info
        else:
            # Javob bermadi — offline deb belgilaymiz
            with _lock:
                if ip in _devices:
                    _devices[ip]["state"] = "offline"

    threads = [threading.Thread(target=_worker, args=(ip,), daemon=True) for ip in ips]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=3)


# ── Broadcast tinglash ────────────────────────────────────────────────────

def _broadcast_listener():
    """Agentlarning UDP broadcast xabarlarini tinglaydi."""
    global _devices
    my_ip   = _get_local_ip()
    my_slug = _get_org_slug()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.settimeout(2)
    try:
        sock.bind(("", BROADCAST_PORT))
    except Exception as e:
        print(f"[lan-discovery] broadcast bind error: {e}")
        return

    while _running:
        try:
            data, addr = sock.recvfrom(4096)
            sender_ip  = addr[0]
            if sender_ip == my_ip:
                continue

            try:
                info = json.loads(data.decode())
                # org_slug filtri
                if my_slug and info.get("org_slug") != my_slug:
                    continue

                info["ip"]        = sender_ip
                info["last_seen"] = int(time.time())

                with _lock:
                    _devices[sender_ip] = info

                # peers.json yangilash
                peers = _load_peers()
                peers[sender_ip] = info
                _save_peers(peers)

                if _on_update:
                    try:
                        _on_update(dict(_devices))
                    except Exception:
                        pass

            except Exception:
                pass
        except socket.timeout:
            pass
        except Exception as e:
            if _running:
                print(f"[lan-discovery] listener error: {e}")

    sock.close()


# ── Asosiy discovery loop ─────────────────────────────────────────────────

def _discovery_loop():
    global _running, _devices

    # Avval peers.json dan yuklaymiz
    saved = _load_peers()
    my_slug = _get_org_slug()
    now = int(time.time())

    with _lock:
        for ip, info in saved.items():
            if my_slug and info.get("org_slug") != my_slug:
                continue
            # Eski (5 daqiqadan ko'p) bo'lsa offline deb belgilaymiz
            if now - info.get("last_seen", 0) > PEER_TIMEOUT:
                info["state"] = "offline"
            _devices[ip] = info

    if _on_update and _devices:
        try:
            _on_update(dict(_devices))
        except Exception:
            pass

    # Broadcast listener alohida thread
    threading.Thread(target=_broadcast_listener, daemon=True).start()

    # Har 60 sek HTTP orqali holatlarni yangilash
    while _running:
        _refresh_all_statuses()
        if _on_update:
            with _lock:
                snapshot = dict(_devices)
            try:
                _on_update(snapshot)
            except Exception:
                pass

        for _ in range(REFRESH_SEC * 10):
            if not _running:
                return
            time.sleep(0.1)


# ── Public API ────────────────────────────────────────────────────────────

def start_discovery(on_update=None, admin_token: str = ""):
    global _running, _on_update, _devices
    stop_discovery()
    _on_update = on_update
    _devices   = {}
    _running   = True
    threading.Thread(target=_discovery_loop, daemon=True).start()
    print("[lan-discovery] started")


def stop_discovery():
    global _running
    _running = False


def get_devices() -> dict:
    with _lock:
        return dict(_devices)


def send_command(ip: str, cmd: str, admin_token: str) -> bool:
    """Bitta PC ga buyruq yuboradi."""
    try:
        payload = json.dumps({"cmd": cmd, "admin_token": admin_token}).encode()
        req = urllib.request.Request(
            f"http://{ip}:{LAN_PORT}/command",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as r:
            result = json.loads(r.read())
            return result.get("ok", False)
    except Exception as e:
        print(f"[lan-discovery] command error {ip}: {e}")
        return False


def send_command_all(cmd: str, admin_token: str) -> dict:
    """Barcha topilgan PC larga buyruq yuboradi."""
    results = {}
    with _lock:
        ips = list(_devices.keys())

    def _worker(ip):
        results[ip] = send_command(ip, cmd, admin_token)

    threads = [threading.Thread(target=_worker, args=(ip,), daemon=True) for ip in ips]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=6)

    return results
