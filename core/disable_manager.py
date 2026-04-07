"""
core/disable_manager.py — Agent holat boshqaruvi

DISABLE (LAN buyruq):
    → disabled.flag qo'yiladi
    → Lock ochiladi (PC ishlatiladi)
    → Internet watcher ishlaydi fonda
    → Internet keldi + flag YO'Q → agent o'zi yonadi
    → Internet keldi + flag BOR  → yotib qoladi (faqat LAN enable bilan)

ENABLE (LAN buyruq):
    → disabled.flag o'chadi
    → Agent qayta yonadi

Internet keldi + disabled.flag YO'Q → agent o'zi yonadi ✅
Internet keldi + disabled.flag BOR  → yotib qoladi ✅
"""

import os
import subprocess
import sys
import threading
import time

APPDATA       = os.environ.get("APPDATA", "")
BIOGUARD_DIR  = os.path.join(APPDATA, "ADBioGuard")
DISABLED_FLAG = os.path.join(BIOGUARD_DIR, "disabled.flag")

_lock_state      = "locked"
_state_lock      = threading.Lock()
_watcher_running = False


# ── Holat ──────────────────────────────────────────────────────────────────

def set_lock_state(state: str):
    global _lock_state
    with _state_lock:
        _lock_state = state


def get_lock_state() -> str:
    if is_disabled():
        return "disabled"
    with _state_lock:
        return _lock_state


def is_disabled() -> bool:
    return os.path.exists(DISABLED_FLAG)


def _set_disabled(value: bool):
    os.makedirs(BIOGUARD_DIR, exist_ok=True)
    if value:
        open(DISABLED_FLAG, "w").write("1")
    else:
        try:
            os.remove(DISABLED_FLAG)
        except Exception:
            pass


# ── Disable ────────────────────────────────────────────────────────────────

def do_disable():
    """LAN buyruq: lock ochiladi, disabled.flag qo'yiladi."""
    print("[disable-manager] DISABLE")
    _set_disabled(True)
    set_lock_state("disabled")

    try:
        from core.keyboard import stop_keyboard_block
        from core.taskbar import show_taskbar
        from core.monitors import stop_fullscreen_monitor
        from windows.overlay import destroy_overlays
        import windows.session_monitor as sm

        stop_keyboard_block()
        stop_fullscreen_monitor()
        show_taskbar()
        destroy_overlays()
        if sm.MAIN_WINDOW:
            sm.MAIN_WINDOW.hide()
    except Exception as e:
        print(f"[disable-manager] hide error: {e}")

    # Broadcast yangilansin
    _trigger_broadcast()

    # Internet watcher
    _start_internet_watcher()
    print("[disable-manager] agent disabled — PC ochiq")


# ── Enable ─────────────────────────────────────────────────────────────────

def do_enable():
    """LAN buyruq: flag o'chadi, agent qayta yonadi."""
    print("[disable-manager] ENABLE")
    _set_disabled(False)
    _restart_agent()


# ── Internet watcher ───────────────────────────────────────────────────────

def _start_internet_watcher():
    global _watcher_running
    if _watcher_running:
        return
    _watcher_running = True
    threading.Thread(target=_watcher_loop, daemon=True).start()
    print("[disable-manager] internet watcher started")


def _watcher_loop():
    global _watcher_running
    while _watcher_running:
        time.sleep(30)
        try:
            from api.client import is_online
            if is_online():
                if not is_disabled():
                    # Flag yo'q — internet keldi → agent yonadi
                    print("[disable-manager] internet keldi + flag yo'q → agent yonadi")
                    _watcher_running = False
                    _restart_agent()
                    return
                else:
                    print("[disable-manager] internet keldi, flag BOR → yotib qoladi")
        except Exception:
            pass
    _watcher_running = False


# ── Restart ────────────────────────────────────────────────────────────────

def _restart_agent():
    """Agent jarayonini qayta ishga tushiradi."""
    try:
        script = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "main.py"
        )
        subprocess.Popen(
            [sys.executable, script],
            creationflags=subprocess.CREATE_NEW_CONSOLE
        )
        print("[disable-manager] agent qayta ishga tushirildi")
        time.sleep(1)
        sys.exit(0)
    except Exception as e:
        print(f"[disable-manager] restart xato: {e}")


def _trigger_broadcast():
    """Broadcast ni darhol yangilaydi."""
    try:
        import socket, json
        from core.cert import get_org_slug
        from core.config import USERNAME

        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        msg  = json.dumps({
            "pc_name":  socket.gethostname(),
            "ip":       _get_local_ip(),
            "username": USERNAME,
            "org_slug": get_org_slug(),
            "state":    "disabled",
        }).encode()
        sock.sendto(msg, ("<broadcast>", 7748))
        sock.close()
    except Exception:
        pass


def _get_local_ip() -> str:
    try:
        import socket
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"
