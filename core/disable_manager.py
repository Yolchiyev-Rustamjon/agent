"""
core/disable_manager.py — Agent holat boshqaruvi

Holatlar:
  locked    — agent ishlayapti, lock ekrani ko'rsatilgan
  unlocked  — agent ishlayapti, foydalanuvchi kirib ishlamoqda
  disabled  — agent to'xtatilgan (LAN buyruq bilan), PC ochiq

Disable mantiq:
  - disabled.flag qo'yiladi
  - Lock ochiladi (foydalanuvchi ishlaydi)
  - Internet monitor ishlaydi (fon da)
  - Internet keldi + flag YO'Q → agent o'zi yonadi
  - Internet keldi + flag BOR → yotib qoladi (faqat LAN enable bilan yonadi)

Enable mantiq:
  - disabled.flag o'chadi
  - Agent qayta yonadi

Uninstall mantiq:
  - Server ga sertifikat bekor xabari
  - Barcha fayllar o'chiriladi
  - Windows uninstaller ishga tushadi
"""

import os
import subprocess
import threading
import time

APPDATA       = os.environ.get("APPDATA", "")
BIOGUARD_DIR  = os.path.join(APPDATA, "ADBioGuard")
DISABLED_FLAG = os.path.join(BIOGUARD_DIR, "disabled.flag")

# Lock holati — RAM da saqlanadi
_lock_state = "locked"   # locked / unlocked
_state_lock = threading.Lock()


# ── Holat ─────────────────────────────────────────────────────────────────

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


# ── Disable ───────────────────────────────────────────────────────────────

def do_disable():
    """
    LAN buyruq: agent to'xtatiladi, PC lock ochiladi.
    disabled.flag qo'yiladi.
    """
    print("[disable-manager] DISABLE buyrug'i keldi")
    _set_disabled(True)
    set_lock_state("disabled")

    # Lock ekranini yashiramiz — PC ochiq bo'ladi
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

    # Internet monitoring: kelsa va flag yo'q bo'lsa — yondir
    _start_internet_watcher()
    print("[disable-manager] agent disabled, PC ochiq")


# ── Enable ────────────────────────────────────────────────────────────────

def do_enable():
    """LAN buyruq: disabled.flag o'chadi, agent qayta yonadi."""
    print("[disable-manager] ENABLE buyrug'i keldi")
    _set_disabled(False)
    _restart_agent()


# ── Uninstall ─────────────────────────────────────────────────────────────

def do_uninstall():
    """
    LAN buyruq: to'liq o'chirish.
    Sertifikat + barcha fayllar o'chiriladi, Windows uninstaller ishga tushadi.
    """
    print("[disable-manager] UNINSTALL buyrug'i keldi")

    # 1. Serverga xabar — sertifikat bekor
    try:
        from api.client import api_post, is_online
        from core.config import DEVICE_UUID
        if is_online():
            api_post("/api/agent/uninstall/", {"device_uuid": DEVICE_UUID})
    except Exception as e:
        print(f"[disable-manager] server notify error: {e}")

    # 2. Barcha fayllarni o'chirish
    files_to_delete = [
        os.path.join(BIOGUARD_DIR, "cert.json"),
        os.path.join(BIOGUARD_DIR, "private.pem"),
        os.path.join(BIOGUARD_DIR, "private.pem.dpapi"),
        os.path.join(BIOGUARD_DIR, "offline.json"),
        os.path.join(BIOGUARD_DIR, "personal_offline.json"),
        os.path.join(BIOGUARD_DIR, "disabled.flag"),
        os.path.join(BIOGUARD_DIR, "uuid.txt"),
        os.path.join(BIOGUARD_DIR, "peers.json"),
    ]
    for f in files_to_delete:
        try:
            os.remove(f)
            print(f"[disable-manager] deleted: {f}")
        except Exception:
            pass

    # 3. Lock yashirish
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
        print(f"[disable-manager] uninstall hide error: {e}")

    # 4. Windows uninstaller (agar mavjud bo'lsa)
    time.sleep(1)
    _run_windows_uninstaller()


def _run_windows_uninstaller():
    """Windows Add/Remove Programs orqali agent o'chiradi."""
    try:
        # Inno Setup uninstaller yo'lini topish
        import winreg
        key_path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\ADBioGuard_is1"
        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path)
            uninstaller, _ = winreg.QueryValueEx(key, "UninstallString")
            winreg.CloseKey(key)
            # /SILENT — so'rovsiz o'chirish
            subprocess.Popen([uninstaller, "/SILENT"])
            print("[disable-manager] Windows uninstaller started")
            return
        except Exception:
            pass

        # HKCU da ham qidiramiz
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path)
            uninstaller, _ = winreg.QueryValueEx(key, "UninstallString")
            winreg.CloseKey(key)
            subprocess.Popen([uninstaller, "/SILENT"])
            print("[disable-manager] Windows uninstaller started (HKCU)")
            return
        except Exception:
            pass

        print("[disable-manager] uninstaller topilmadi — fayllar o'chirildi, agent to'xtatiladi")
        # Agent jarayonini to'xtatamiz
        import sys
        sys.exit(0)

    except Exception as e:
        print(f"[disable-manager] uninstaller error: {e}")


# ── Internet watcher ──────────────────────────────────────────────────────

_watcher_running = False


def _start_internet_watcher():
    """Fon thread: internet kelsa va disabled.flag yo'q bo'lsa — agent yonadi."""
    global _watcher_running
    if _watcher_running:
        return
    _watcher_running = True
    threading.Thread(target=_internet_watcher_loop, daemon=True).start()


def _internet_watcher_loop():
    global _watcher_running
    print("[disable-manager] internet watcher started")
    while _watcher_running:
        time.sleep(30)
        try:
            from api.client import is_online
            if is_online():
                if not is_disabled():
                    # Flag yo'q — agent qayta yonishi kerak
                    print("[disable-manager] internet keldi + flag yo'q → agent yonadi")
                    _watcher_running = False
                    _restart_agent()
                    return
                else:
                    print("[disable-manager] internet keldi, lekin disabled.flag bor → yotib qoladi")
        except Exception:
            pass
    _watcher_running = False


def _restart_agent():
    """Agent jarayonini qayta ishga tushiradi."""
    try:
        import sys
        python  = sys.executable
        script  = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "main.py")
        subprocess.Popen([python, script], creationflags=subprocess.CREATE_NEW_CONSOLE)
        print("[disable-manager] agent qayta ishga tushirildi")
        # Joriy jarayonni to'xtatamiz
        time.sleep(1)
        sys.exit(0)
    except Exception as e:
        print(f"[disable-manager] restart error: {e}")
