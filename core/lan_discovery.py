"""
core/lan_discovery.py — LAN orqali barcha agentlarni topish

Ishlash mantiq:
  1. Subnet ni aniqlaydi (masalan 192.168.1.x)
  2. Har bir IP ga port 7749 /status so'rov yuboradi (parallel)
  3. Javob berganlarni ro'yxatga qo'shadi
  4. Har 15 sek yangilab turadi
  5. Callback orqali UI ga xabar beradi
"""

import socket
import threading
import time
import urllib.request
import json

LAN_PORT     = 7749
SCAN_TIMEOUT = 0.5      # har bir IP uchun kutish (sek)
REFRESH_SEC  = 15       # ro'yxatni yangilash intervali

_devices: dict = {}     # ip → device_info
_running = False
_lock    = threading.Lock()
_on_update = None       # callback(devices: dict)


def _get_local_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def _get_subnet_ips(local_ip: str) -> list[str]:
    """192.168.1.5 → ['192.168.1.1', ..., '192.168.1.254']"""
    parts = local_ip.rsplit(".", 1)
    if len(parts) != 2:
        return []
    base = parts[0]
    return [f"{base}.{i}" for i in range(1, 255)]


def _check_ip(ip: str, admin_token: str) -> dict | None:
    """Bitta IP ga so'rov yuboradi. Javob bo'lsa — device info qaytaradi."""
    try:
        url = f"http://{ip}:{LAN_PORT}/status"
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=SCAN_TIMEOUT) as r:
            data = json.loads(r.read())
            data["ip"] = ip
            return data
    except Exception:
        return None


def _scan_subnet(admin_token: str) -> dict:
    """Butun subnetni parallel skanerlaydi."""
    local_ip = _get_local_ip()
    ips      = _get_subnet_ips(local_ip)
    results  = {}
    threads  = []
    found    = {}

    def _worker(ip):
        info = _check_ip(ip, admin_token)
        if info:
            found[ip] = info

    for ip in ips:
        t = threading.Thread(target=_worker, args=(ip,), daemon=True)
        threads.append(t)
        t.start()

    # Hammasini kutamiz (timeout bilan)
    for t in threads:
        t.join(timeout=SCAN_TIMEOUT + 0.2)

    return found


def _discovery_loop(admin_token: str):
    global _running, _devices
    while _running:
        found = _scan_subnet(admin_token)
        with _lock:
            _devices = found
        if _on_update:
            try:
                _on_update(dict(found))
            except Exception:
                pass
        # 15 sek kutamiz, lekin stop bo'lsa chiqamiz
        for _ in range(REFRESH_SEC * 10):
            if not _running:
                return
            time.sleep(0.1)


def start_discovery(on_update=None, admin_token: str = ""):
    """Discovery ni boshlaydi. on_update(devices) — yangilanishda chaqiriladi."""
    global _running, _on_update
    stop_discovery()
    _on_update = on_update
    _running   = True
    threading.Thread(
        target=_discovery_loop,
        args=(admin_token,),
        daemon=True
    ).start()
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

    threads = []
    def _worker(ip):
        results[ip] = send_command(ip, cmd, admin_token)

    for ip in ips:
        t = threading.Thread(target=_worker, args=(ip,), daemon=True)
        threads.append(t)
        t.start()
    for t in threads:
        t.join(timeout=6)

    return results
