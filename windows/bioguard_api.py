"""
windows/bioguard_api.py â€” pywebview JS API

TUZATISHLAR:
  1. _admin_token â€” __init__ da bo'sh string sifatida initiallanadi
  2. _face_polling va _finger_polling â€” alohida flaglar (konflikt yo'q)
  3. start_session xatosida retry taklif qilinadi
  4. relock_system + start_session oflayn holatda UI qotib qolmaydi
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
from core.display_mode import switch_extend
from core.offline import verify_offline, has_offline_creds
from windows.overlay import destroy_overlays
from api.client import api_post, api_get, is_online
from api.camera import check_camera


class BioGuardAPI:

    def __init__(self, window_ref):
        self._window        = window_ref
        self._session_id    = None
        self._face_polling  = False   # FIX: alohida flag (yuz uchun)
        self._finger_polling = False  # FIX: alohida flag (barmoq izi uchun)
        self._polling       = False   # umumiy (eski kodni buzmaslik uchun)
        self._timeout       = 300
        self._admin_token   = ""      # FIX: __init__ da initiallanadi
        self._internet_monitor_started = False
        self._unlock_scheduled = False

    # â”€â”€ Config â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    def get_config(self) -> str:
        from core.offline import has_personal_offline
        return json.dumps({
            "username":             USERNAME,
            "pc_id":                DEVICE_UUID,
            "camera_ok":            check_camera(),
            "dev_mode":             DEV_MODE,
            "demo_mode":            DEMO_MODE,
            "activated":            is_activated(),
            "online":               is_online(),
            "has_offline":          has_offline_creds(),
            "has_personal_offline": has_personal_offline(),
        })

    # â”€â”€ Sessiya (doc 03) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    def start_session(self):
        """
        FIX: Xato bo'lsa onError o'rniga onSessionError chaqiriladi
        â€” UI retry tugmasi ko'rsatadi, qotib qolmaydi.
        Oflayn holatda: onOfflineMode chaqiriladi.
        """
        def _run():
            # Oldin internet bor-yo'qligini tekshir
            if not is_online():
                # Oflayn rejim â€” UI oflayn forma ko'rsatadi
                self._js("App.onOfflineMode()")
                return
            try:
                data = api_post("/api/agent/session/start/", {
                    "username": USERNAME,
                    "pc_id":    DEVICE_UUID,
                })
                self._session_id = data.get("session_id", "")
                self._unlock_scheduled = False
                if "timeout" in data:
                    self._timeout = int(data["timeout"])
                if not self._internet_monitor_started:
                    self.start_internet_monitor()
                self._js(f"App.onSessionReady('{self._session_id}')")
            except Exception as e:
                # FIX: retry taklif qilinadi
                self._js(f"App.onSessionError('{self._esc(str(e))}')")
        threading.Thread(target=_run, daemon=True).start()

    # â”€â”€ Yuz â€” webcam (doc 03) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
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

    # â”€â”€ Yuz â€” telefon QR (doc 03) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    def start_face_qr_poll(self):
        if not self._session_id:
            self._js("App.onError('No session')")
            return
        qr_url = f"{API_BASE}/agent/mobile/face/{self._session_id}/"
        self._js(f"App.renderFaceQR('{qr_url}')")
        # FIX: _face_polling â€” barmoq izi polling ni to'xtatmaydi
        self._face_polling = True
        threading.Thread(target=self._face_qr_poll_loop, daemon=True).start()

    def _face_qr_poll_loop(self):
        elapsed, limit = 0, 120
        while self._face_polling and elapsed < limit:
            try:
                raw    = api_get(f"/api/agent/face/phone/status/{self._session_id}/")
                status = raw if isinstance(raw, str) else raw.get("status", "")
                if status in ("completed", "verified"):
                    self._face_polling = False
                    self._complete_verification()
                    return
                elif status == "expired":
                    self._face_polling = False
                    self._js("App.onQRExpired()")
                    return
                elif status in ("blocked_user", "blocked_device"):
                    self._face_polling = False
                    self._handle_blocked(status)
                    return
            except Exception:
                pass
            time.sleep(2)
            elapsed += 2
            self._js(f"App.updateFaceTimer({limit - elapsed})")
        if self._face_polling:
            self._face_polling = False
            self._js("App.onQRExpired()")

    # â”€â”€ Barmoq izi â€” telefon QR (doc 03) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    def start_finger_poll(self):
        if not self._session_id:
            self._js("App.onError('No session')")
            return
        qr_url = f"{API_BASE}/agent/mobile/fingerprint/{self._session_id}/"
        self._js(f"App.renderQR('{qr_url}')")
        # FIX: _finger_polling â€” yuz polling ni to'xtatmaydi
        self._finger_polling = True
        threading.Thread(target=self._poll_loop, daemon=True).start()

    def stop_face_poll(self):
        self._face_polling = False

    def stop_finger_poll(self):
        # FIX: faqat barmoq izi polling ni to'xtatadi
        self._finger_polling = False

    def _poll_loop(self):
        elapsed, limit = 0, 120
        while self._finger_polling and elapsed < limit:
            try:
                raw    = api_get(f"/api/agent/fingerprint/phone/status/{self._session_id}/")
                status = raw if isinstance(raw, str) else raw.get("status", "")
                if status in ("completed", "verified"):
                    self._finger_polling = False
                    self._complete_verification()
                    return
                elif status == "expired":
                    self._finger_polling = False
                    self._js("App.onQRExpired()")
                    return
                elif status in ("blocked_user", "blocked_device"):
                    self._finger_polling = False
                    self._handle_blocked(status)
                    return
            except Exception:
                pass
            time.sleep(2)
            elapsed += 2
            self._js(f"App.updateTimer({limit - elapsed})")
        if self._finger_polling:
            self._finger_polling = False
            self._js("App.onQRExpired()")

    # â”€â”€ Aktivatsiya (doc 02) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    def activate_org(self, activation_code: str):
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
        def _run():
            try:
                from core.activation import activate_personal
                self._js("App.onSetupStatus('Serverga ulanmoqda...')")
                activate_personal(email, password)
                self._js("App.onActivated()")
            except Exception as e:
                self._js(f"App.onSetupError('{self._esc(str(e))}')")
        threading.Thread(target=_run, daemon=True).start()

    # â”€â”€ Personal offline â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    def set_personal_offline_password(self, password: str):
        def _run():
            try:
                from core.offline import set_personal_offline_password
                set_personal_offline_password(password)
                self._js("App.onPersonalOfflineSet()")
            except Exception as e:
                self._js(f"App.onPersonalOfflineError('{self._esc(str(e))}')")
        threading.Thread(target=_run, daemon=True).start()

    def personal_offline_login(self, password: str):
        def _run():
            from core.offline import verify_personal_offline
            if verify_personal_offline(password):
                self._complete_verification()
            else:
                self._js("App.onOfflineRetry('Parol noto\\'g\\'ri')")
        threading.Thread(target=_run, daemon=True).start()

    # â”€â”€ Internet monitoring (doc 06) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    def start_internet_monitor(self):
        """Biometrik jarayonida internet uzilsa offline ekraniga o'tadi."""
        if self._internet_monitor_started:
            return
        self._internet_monitor_started = True

        def _monitor():
            was_online = True
            while True:
                time.sleep(5)
                online = is_online()
                if was_online and not online:
                    self._js("App.onInternetLost()")
                elif not was_online and online:
                    self._js("App.onInternetRestored()")
                was_online = online
        threading.Thread(target=_monitor, daemon=True).start()

    # â”€â”€ Offline login (doc 06) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    def offline_login(self, username: str, password: str):
        def _run():
            if is_online():
                self._js("App.onOfflineRetry('Internet mavjud â€” oddiy biometrik ishlating')")
                return
            if verify_offline(username, password):
                self._complete_verification()
            else:
                self._js("App.onOfflineRetry('Login yoki parol noto\\'g\\'ri')")
        threading.Thread(target=_run, daemon=True).start()

    # â”€â”€ Auto-lock (doc 04) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    def start_autolock_monitor(self):
        def _on_warn(seconds_left):
            self._js(f"App.onAutolockWarning({seconds_left})")

        def _on_lock():
            from windows.session_monitor import relock_system
            threading.Thread(target=relock_system, daemon=True).start()

        start_autolock(self._timeout, _on_warn, _on_lock)

    def extend_session(self):
        """'Davom etish' â€” auto-lock timer reset."""
        stop_autolock()
        self.start_autolock_monitor()

    # â”€â”€ Device polling â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    def start_device_poll(self):
        from core.device_poll import start_device_poll

        def _on_relock(status: str):
            from windows.session_monitor import relock_system
            from core.device_poll import stop_device_poll
            stop_device_poll()

            if status == "blocked_device":
                self._js("App.onBlocked('Bu qurilma administrator tomonidan o\\'chirildi')")
            elif status == "blocked_user":
                self._js("App.onBlocked('Hisobingiz administrator tomonidan bloklandi')")
            elif status == "revoked":
                self._js("App.onBlocked('PC sertifikati bekor qilindi. IT ga murojaat qiling')")
            else:
                self._js("App.onBlocked('Qurilma yoki hisob o\\'chirildi')")

            time.sleep(2)
            threading.Thread(target=relock_system, daemon=True).start()

        start_device_poll(_on_relock, interval=30)

    # â”€â”€ Qulfni ochish â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    def hide_lock(self):
        self._unlock_scheduled = False
        stop_keyboard_block()
        stop_fullscreen_monitor()
        show_taskbar()
        destroy_overlays()
        self._window.hide()
        switch_extend()
        from core.disable_manager import set_lock_state
        set_lock_state("unlocked")
        self.start_autolock_monitor()
        self.start_device_poll()

    # â”€â”€ Admin panel â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    def admin_login(self, password: str):
        def _run():
            try:
                from core.offline import verify_admin_password, get_admin_token
                if verify_admin_password(password):
                    token = get_admin_token()
                    # FIX: __init__ da allaqachon "" ga set â€” bu yerda yangilaydi
                    self._admin_token = token
                    self._js(f"App.onAdminLoginOk('{self._esc(token)}')")
                else:
                    self._js("App.onAdminLoginFail('Parol noto\\'g\\'ri')")
            except Exception as e:
                self._js(f"App.onAdminLoginFail('{self._esc(str(e))}')")
        threading.Thread(target=_run, daemon=True).start()

    def get_lan_peers(self) -> str:
        try:
            from core.lan_server import get_peers
            return json.dumps(get_peers())
        except Exception:
            return "[]"

    def refresh_lan_peer(self, ip: str) -> str:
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
                self._js(f"App.onPeerOffline('{ip}')")
        threading.Thread(target=_run, daemon=True).start()

    def lan_command(self, ip: str, cmd: str):
        def _run():
            try:
                import urllib.request
                # FIX: _admin_token __init__ da "" ga set â€” getattr kerak emas
                token   = self._admin_token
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
            except Exception:
                self._js(f"App.onLanResult('{ip}', '{cmd}', false)")
        threading.Thread(target=_run, daemon=True).start()

    def lan_command_all(self, cmd: str):
        def _run():
            try:
                from core.lan_server import get_peers
                import urllib.request
                # FIX: _admin_token __init__ da "" ga set
                token = self._admin_token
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
            switch_extend()
            self._window.destroy()

    # â”€â”€ Internal â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
    def _handle_auth_result(self, data: dict):
        status = data.get("status", "")
        if status == "verified":
            self._complete_verification()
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

    def _complete_verification(self):
        if self._unlock_scheduled:
            return
        self._unlock_scheduled = True
        self._js("App.onVerified()")

        def _unlock():
            time.sleep(3)
            try:
                self.hide_lock()
            except Exception:
                pass
            finally:
                self._unlock_scheduled = False

        threading.Thread(target=_unlock, daemon=True).start()

    def _js(self, code: str):
        try:
            self._window.evaluate_js(code)
        except Exception:
            pass

    @staticmethod
    def _esc(s: str) -> str:
        return s.replace("'", "\\'").replace("\n", " ")









