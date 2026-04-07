"""
windows/bioguard_api.py — pywebview JS API (doc bo'yicha to'liq)
"""

import json
import threading
import time

from core.config import USERNAME, DEVICE_UUID, DEV_MODE, DEMO_MODE, API_BASE
from core.cert import is_activated
from core.keyboard import stop_keyboard_block
from core.monitors import stop_fullscreen_monitor
from core.taskbar import show_taskbar
from core.autolock import start_autolock, stop_autolock
from core.offline import verify_offline, has_offline_creds
from windows.overlay import destroy_overlays
from api.client import api_post, api_get, is_online
from api.camera import check_camera


class BioGuardAPI:

    def __init__(self, window_ref):
        self._window     = window_ref
        self._session_id = None
        self._polling    = False
        self._timeout    = 300

    # ── Config ────────────────────────────────────────────────────
    def get_config(self) -> str:
        from core.offline import has_personal_offline
        return json.dumps({
            "username":              USERNAME,
            "pc_id":                 DEVICE_UUID,
            "camera_ok":             check_camera(),
            "dev_mode":              DEV_MODE,
            "demo_mode":             DEMO_MODE,
            "activated":             is_activated(),
            "online":                is_online(),
            "has_offline":           has_offline_creds(),
            "has_personal_offline":  has_personal_offline(),
        })

    # ── Sessiya (doc 03) ──────────────────────────────────────────
    def start_session(self):
        def _run():
            try:
                data = api_post("/api/agent/session/start/", {
                    "username":  USERNAME,
                    "pc_id":     DEVICE_UUID,
                })
                self._session_id = data.get("session_id", "")
                if "timeout" in data:
                    self._timeout = int(data["timeout"])
                self.start_internet_monitor()
                self._js(f"App.onSessionReady('{self._session_id}')")
            except Exception as e:
                self._js(f"App.onError('Session failed: {self._esc(str(e))}')")
        threading.Thread(target=_run, daemon=True).start()

    # ── Yuz — webcam (doc 03) ─────────────────────────────────────
    def capture_face(self, image_b64: str):
        def _run():
            try:
                self._js("App.setStatus('verifying', 'Analyzing face...')")
                data = api_post("/api/face/agent/check/", {
                    "session_id": self._session_id,
                    "username":   USERNAME,
                    "pc_id":      DEVICE_UUID,
                    "image":      image_b64,
                })
                self._handle_auth_result(data)
            except Exception as e:
                self._js(f"App.onFaceRetry('{self._esc(str(e))}')")
        threading.Thread(target=_run, daemon=True).start()

    # ── Yuz — telefon QR (doc 03) ─────────────────────────────────
    def start_face_qr_poll(self):
        if not self._session_id:
            self._js("App.onError('No session')")
            return
        qr_url = f"{API_BASE}/agent/mobile/face/{self._session_id}/"
        self._js(f"App.renderFaceQR('{qr_url}')")
        self._polling = True
        threading.Thread(target=self._face_qr_poll_loop, daemon=True).start()

    def _face_qr_poll_loop(self):
        elapsed, limit = 0, 120
        while self._polling and elapsed < limit:
            try:
                raw    = api_get(f"/api/agent/face/phone/status/{self._session_id}/")
                status = raw if isinstance(raw, str) else raw.get("status", "")
                if status in ("completed", "verified"):
                    self._polling = False
                    self._js("App.onVerified()")
                    return
                elif status == "expired":
                    self._polling = False
                    self._js("App.onQRExpired()")
                    return
                elif status in ("blocked_user", "blocked_device"):
                    self._polling = False
                    self._handle_blocked(status)
                    return
            except Exception:
                pass
            time.sleep(2)
            elapsed += 2
            self._js(f"App.updateFaceTimer({limit - elapsed})")
        if self._polling:
            self._polling = False
            self._js("App.onQRExpired()")

    # ── Barmoq izi — telefon QR (doc 03) ──────────────────────────
    def start_finger_poll(self):
        if not self._session_id:
            self._js("App.onError('No session')")
            return
        qr_url = f"{API_BASE}/agent/mobile/fingerprint/{self._session_id}/"
        self._js(f"App.renderQR('{qr_url}')")
        self._polling = True
        threading.Thread(target=self._poll_loop, daemon=True).start()

    def stop_finger_poll(self):
        self._polling = False

    def _poll_loop(self):
        elapsed, limit = 0, 120
        while self._polling and elapsed < limit:
            try:
                raw    = api_get(f"/api/agent/fingerprint/phone/status/{self._session_id}/")
                status = raw if isinstance(raw, str) else raw.get("status", "")
                if status in ("completed", "verified"):
                    self._polling = False
                    self._js("App.onVerified()")
                    return
                elif status == "expired":
                    self._polling = False
                    self._js("App.onQRExpired()")
                    return
                elif status in ("blocked_user", "blocked_device"):
                    self._polling = False
                    self._handle_blocked(status)
                    return
            except Exception:
                pass
            time.sleep(2)
            elapsed += 2
            self._js(f"App.updateTimer({limit - elapsed})")
        if self._polling:
            self._polling = False
            self._js("App.onQRExpired()")

    # ── Aktivatsiya (doc 02) ──────────────────────────────────────
    def activate_org(self, activation_code: str):
        """Org bilan aktivatsiya — faqat activation_code orqali."""
        def _run():
            try:
                from core.activation import activate_org
                self._js("App.onSetupStatus('Serverga ulanmoqda...')")
                activate_org(activation_code)
                self._js("App.onActivated()")
            except Exception as e:
                self._js(f"App.onSetupError('{self._esc(str(e))}')")
        threading.Thread(target=_run, daemon=True).start()

    def activate_personal(self, email: str, password: str):
        """Orgsiz aktivatsiya — email/parol orqali."""
        def _run():
            try:
                from core.activation import activate_personal, ActivationError
                self._js("App.onSetupStatus('Serverga ulanmoqda...')")
                activate_personal(email, password)
                self._js("App.onActivated()")
            except Exception as e:
                self._js(f"App.onSetupError('{self._esc(str(e))}')")
        threading.Thread(target=_run, daemon=True).start()

    # ── Personal offline parol o'rnatish / kirish ─────────────────
    def set_personal_offline_password(self, password: str):
        """Foydalanuvchi o'zi offline kirish paroli o'rnatadi."""
        def _run():
            try:
                from core.offline import set_personal_offline_password
                set_personal_offline_password(password)
                self._js("App.onPersonalOfflineSet()")
            except Exception as e:
                self._js(f"App.onPersonalOfflineError('{self._esc(str(e))}')")
        threading.Thread(target=_run, daemon=True).start()

    def personal_offline_login(self, password: str):
        """Internet yo'qda foydalanuvchi o'z paroli bilan kiradi — istalgan PC dan."""
        def _run():
            from core.offline import verify_personal_offline
            if verify_personal_offline(password):
                self._js("App.onVerified()")
            else:
                self._js("App.onOfflineRetry('Parol noto\\'g\\'ri')")
        threading.Thread(target=_run, daemon=True).start()

    # ── Internet monitoring (doc 06) ──────────────────────────────
    def start_internet_monitor(self):
        """Biometrik jarayonida internet uzilsa offline ekraniga o'tadi."""
        def _monitor():
            was_online = True
            while True:
                import time
                time.sleep(5)
                online = is_online()
                if was_online and not online:
                    # Internet uzildi — offline ekraniga o't
                    self._js("App.onInternetLost()")
                elif not was_online and online:
                    # Internet qaytdi — session qayta boshlash
                    self._js("App.onInternetRestored()")
                was_online = online
        threading.Thread(target=_monitor, daemon=True).start()

    # ── Offline login (doc 06) ────────────────────────────────────
    def offline_login(self, username: str, password: str):
        """Internet yo'qda admin AD parol bilan kiradi. Doc 06: faqat offline ishlaydi."""
        def _run():
            # Python darajasida ham tekshiramiz — faqat UI emas
            if is_online():
                self._js("App.onOfflineRetry('Internet mavjud — oddiy biometrik ishlating')")
                return
            if verify_offline(username, password):
                self._js("App.onVerified()")
            else:
                self._js("App.onOfflineRetry('Login yoki parol noto\\'g\\'ri')")
        threading.Thread(target=_run, daemon=True).start()

    # ── Auto-lock (doc 04) ────────────────────────────────────────
    def start_autolock_monitor(self):
        def _on_warn(seconds_left):
            self._js(f"App.onAutolockWarning({seconds_left})")

        def _on_lock():
            from windows.session_monitor import relock_system
            threading.Thread(target=relock_system, daemon=True).start()

        start_autolock(self._timeout, _on_warn, _on_lock)

    def extend_session(self):
        """'Davom etish' — auto-lock timer reset."""
        stop_autolock()
        self.start_autolock_monitor()

    # ── Device polling (server blok tekshiruvi) ───────────────────
    def start_device_poll(self):
        """
        Session ochiq paytda har 30 sek serverdan PC/user holat tekshiradi.
        Admin veb paneldan bloklasa — darhol relock.
        """
        from core.device_poll import start_device_poll

        def _on_relock(status: str):
            from windows.session_monitor import relock_system
            from core.device_poll import stop_device_poll
            stop_device_poll()

            # Foydalanuvchiga sabab ko'rsatish
            if status == "blocked_device":
                self._js("App.onBlocked('Bu qurilma administrator tomonidan o\\'chirildi')")
            elif status == "blocked_user":
                self._js("App.onBlocked('Hisobingiz administrator tomonidan bloklandi')")
            elif status == "revoked":
                self._js("App.onBlocked('PC sertifikati bekor qilindi. IT ga murojaat qiling')")
            else:
                self._js("App.onBlocked('Qurilma yoki hisob o\\'chirildi')")

            # 2 sek ko'rsatib qulf
            time.sleep(2)
            threading.Thread(target=relock_system, daemon=True).start()

        start_device_poll(_on_relock, interval=30)

    # ── Qulf ochish ───────────────────────────────────────────────
    def hide_lock(self):
        stop_keyboard_block()
        stop_fullscreen_monitor()
        show_taskbar()
        destroy_overlays()
        self._window.hide()
        from core.disable_manager import set_lock_state
        set_lock_state("unlocked")
        self.start_autolock_monitor()
        self.start_device_poll()

    # ── Admin panel ───────────────────────────────────────────────

    def admin_login(self, password: str):
        """Admin parolini tekshiradi — to'g'ri bo'lsa LAN panel ochiladi."""
        def _run():
            try:
                from core.offline import verify_admin_password, get_admin_token
                if verify_admin_password(password):
                    token = get_admin_token()
                    self._admin_token = token
                    self._js(f"App.onAdminLoginOk('{self._esc(token)}')")
                else:
                    self._js("App.onAdminLoginFail('Parol noto\\'g\\'ri')")
            except Exception as e:
                self._js(f"App.onAdminLoginFail('{self._esc(str(e))}')")
        threading.Thread(target=_run, daemon=True).start()

    def get_lan_peers(self) -> str:
        """peers.json dan saqlangan PC lar ro'yxatini qaytaradi."""
        try:
            from core.lan_server import get_peers
            return json.dumps(get_peers())
        except Exception:
            return "[]"

    def refresh_lan_peer(self, ip: str) -> str:
        """Bitta PC ga /status so'rov yuboradi — yangi holat oladi."""
        def _run():
            try:
                import urllib.request
                req = urllib.request.Request(
                    f"http://{ip}:7749/status",
                    method="GET"
                )
                with urllib.request.urlopen(req, timeout=3) as r:
                    info = json.loads(r.read())
                    info["ip"] = ip
                    from core.lan_server import _update_peer
                    _update_peer(info)
                    data = json.dumps(info)
                    self._js(f"App.onPeerUpdated('{self._esc(data)}')")
            except Exception:
                # Javob bermadi — offline
                self._js(f"App.onPeerOffline('{ip}')")
        threading.Thread(target=_run, daemon=True).start()

    def lan_command(self, ip: str, cmd: str):
        """Bitta PC ga LAN buyruq yuboradi."""
        def _run():
            try:
                import urllib.request
                token   = getattr(self, '_admin_token', '')
                payload = json.dumps({"cmd": cmd, "token": token}).encode()
                req = urllib.request.Request(
                    f"http://{ip}:7749/command",
                    data=payload,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=5) as r:
                    result = json.loads(r.read())
                    ok = result.get("ok", False)
                self._js(f"App.onLanResult('{ip}', '{cmd}', {'true' if ok else 'false'})")
            except Exception as e:
                self._js(f"App.onLanResult('{ip}', '{cmd}', false)")
        threading.Thread(target=_run, daemon=True).start()

    def lan_command_all(self, cmd: str):
        """Barcha peers ga buyruq yuboradi."""
        def _run():
            try:
                from core.lan_server import get_peers
                import urllib.request
                token = getattr(self, '_admin_token', '')
                peers = get_peers()
                for p in peers:
                    ip = p.get("ip", "")
                    if not ip or p.get("state") == "offline":
                        continue
                    try:
                        payload = json.dumps({"cmd": cmd, "token": token}).encode()
                        req = urllib.request.Request(
                            f"http://{ip}:7749/command",
                            data=payload,
                            headers={"Content-Type": "application/json"},
                            method="POST",
                        )
                        with urllib.request.urlopen(req, timeout=5) as r:
                            pass
                    except Exception:
                        pass
                self._js("App.onLanAllDone()")
            except Exception as e:
                self._js(f"App.onError('{self._esc(str(e))}')")
        threading.Thread(target=_run, daemon=True).start()

    def set_admin_password(self, password: str):
        """Aktivatsiyadan keyin admin parol o'rnatish."""
        def _run():
            try:
                from core.offline import set_admin_password
                set_admin_password(password)
                self._js("App.onAdminPasswordSet()")
            except Exception as e:
                self._js(f"App.onAdminPasswordError('{self._esc(str(e))}')")
        threading.Thread(target=_run, daemon=True).start()

    def dev_unlock(self):
        if DEV_MODE:
            self.hide_lock()

    def dev_exit(self):
        if DEV_MODE:
            stop_autolock()
            stop_keyboard_block()
            stop_fullscreen_monitor()
            show_taskbar()
            destroy_overlays()
            self._window.destroy()

    # ── Internal ──────────────────────────────────────────────────
    def _handle_auth_result(self, data: dict):
        """Server javobini qayta ishlaydi (doc 03, 05)."""
        status = data.get("status", "")
        if status == "verified":
            self._js("App.onVerified()")
        elif status == "blocked_user":
            self._js("App.onBlocked('Hisobingiz bloklangan, IT ga murojaat')")
        elif status == "blocked_device":
            self._js("App.onBlocked('Bu qurilma o\\'chirilgan')")
        else:
            msg = self._esc(data.get("detail", "Biometric not recognized"))
            self._js(f"App.onFaceRetry('{msg}')")

    def _handle_blocked(self, status: str):
        if status == "blocked_user":
            self._js("App.onBlocked('Hisobingiz bloklangan, IT ga murojaat')")
        else:
            self._js("App.onBlocked('Bu qurilma o\\'chirilgan')")

    def _js(self, code: str):
        try:
            self._window.evaluate_js(code)
        except Exception:
            pass

    @staticmethod
    def _esc(s: str) -> str:
        return s.replace("'", "\\'").replace("\n", " ")
