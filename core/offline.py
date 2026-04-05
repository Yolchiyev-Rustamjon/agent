"""
core/offline.py — Internet uzilganda offline kirish (doc 06-bo'lim)

Org bilan (admin):
  - Admin org admin credentials bilan kiradi (serverdan kelgan hash)
  - Local da HMAC bilan tekshiriladi
  - Internet kelsa → oddiy biometrik qayta yoqiladi

Orgsiz (personal):
  - Foydalanuvchi o'zi offline parol o'rnatadi (agent setup da)
  - Istalgan PC dan — parol kiritib kirish imkoni
  - Server orqali verify qilinadi (offline parolni server tekshiradi)
  - Agent o'chiriladi / biometriksiz ishlaydi
"""

import os
import json
import hashlib
import hmac
import urllib.request

from core.config import API_BASE, DEVICE_UUID

OFFLINE_FILE = os.path.join(os.environ.get("APPDATA", ""), "ADBioGuard", "offline.json")
PERSONAL_OFFLINE_FILE = os.path.join(
    os.environ.get("APPDATA", ""), "ADBioGuard", "personal_offline.json"
)


# ── Org admin offline creds (serverdan keladi) ─────────────────────────────

def has_offline_creds() -> bool:
    """Offline credentials (org admin) saqlangan?"""
    return os.path.exists(OFFLINE_FILE)


def save_offline_creds(username: str, password_hash: str):
    """
    Serverdan kelgan admin parol hash ini saqlaydi.
    Faqat internet yo'qda ishlatiladi.
    """
    os.makedirs(os.path.dirname(OFFLINE_FILE), exist_ok=True)
    with open(OFFLINE_FILE, "w") as f:
        json.dump({"type": "org_admin", "username": username, "hash": password_hash}, f)
    try:
        os.chmod(OFFLINE_FILE, 0o600)
    except Exception:
        pass


def verify_offline(username: str, password: str) -> bool:
    """
    Org admin: kiritilgan parolni saqlangan hash bilan tekshiradi.
    Har urinish log yoziladi (doc 06).
    """
    import time
    ts = int(time.time())
    if not has_offline_creds():
        print(f"[offline] {ts} — urinish: {username} — offline creds yo'q")
        return False
    try:
        with open(OFFLINE_FILE) as f:
            data = json.load(f)
        if data.get("username", "").lower() != username.lower():
            print(f"[offline] {ts} — MUVAFFAQIYATSIZ: {username} (username mos emas)")
            return False
        ph = hashlib.sha256(password.encode()).hexdigest()
        result = hmac.compare_digest(ph, data.get("hash", ""))
        if result:
            print(f"[offline] {ts} — MUVAFFAQIYATLI: {username}")
        else:
            print(f"[offline] {ts} — MUVAFFAQIYATSIZ: {username} (parol noto'g'ri)")
        return result
    except Exception as e:
        print(f"[offline] {ts} — xato: {e}")
        return False


# ── Personal offline access — foydalanuvchi o'zi parol belgilaydi ──────────

def has_personal_offline() -> bool:
    """Foydalanuvchi personal offline parol o'rnatganmi?"""
    return os.path.exists(PERSONAL_OFFLINE_FILE)


def set_personal_offline_password(password: str) -> bool:
    """
    Foydalanuvchi o'zi offline kirish uchun parol o'rnatadi.
    Serverga ham yuboriladi — istalgan PC dan kirish uchun.
    """
    if not password or len(password) < 6:
        raise ValueError("Parol kamida 6 ta belgi bo'lishi kerak")

    password_hash = hashlib.sha256(password.encode()).hexdigest()

    # Serverga ham yuboramiz — istalgan PC dan verify qilish uchun
    try:
        payload = json.dumps({
            "device_uuid":     DEVICE_UUID,
            "offline_pw_hash": password_hash,
        }).encode()
        req = urllib.request.Request(
            f"{API_BASE}/api/agent/offline/personal/set/",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as r:
            result = json.loads(r.read())
            if not result.get("ok"):
                raise Exception(result.get("detail", "Server rad etdi"))
    except urllib.error.URLError:
        # Internet yo'q — faqat local saqlaymiz
        pass

    # Local saqlash
    os.makedirs(os.path.dirname(PERSONAL_OFFLINE_FILE), exist_ok=True)
    with open(PERSONAL_OFFLINE_FILE, "w") as f:
        json.dump({"hash": password_hash}, f)
    try:
        os.chmod(PERSONAL_OFFLINE_FILE, 0o600)
    except Exception:
        pass

    import time
    print(f"[offline-personal] {int(time.time())} — parol o'rnatildi")
    return True


def verify_personal_offline(password: str) -> bool:
    """
    Personal offline parolni tekshiradi.
    Internet bor → server orqali (istalgan PC dan kira olsin).
    Internet yo'q → to'g'ridan local hash tekshiruvi.
    """
    import time
    from api.client import is_online
    ts = int(time.time())

    password_hash = hashlib.sha256(password.encode()).hexdigest()

    # 1. Internet bor bo'lsa — server orqali tekshir
    if is_online():
        try:
            payload = json.dumps({
                "device_uuid":     DEVICE_UUID,
                "offline_pw_hash": password_hash,
            }).encode()
            req = urllib.request.Request(
                f"{API_BASE}/api/agent/offline/personal/verify/",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=8) as r:
                result = json.loads(r.read())
                verified = result.get("verified", False)
                if verified:
                    print(f"[offline-personal] {ts} — server: MUVAFFAQIYATLI")
                else:
                    print(f"[offline-personal] {ts} — server: MUVAFFAQIYATSIZ")
                return verified
        except Exception as e:
            print(f"[offline-personal] {ts} — server xato: {e}")
            # Server xatosi bo'lsa local ga tush

    # 2. Internet yo'q yoki server xatosi — local tekshiruv
    if not has_personal_offline():
        print(f"[offline-personal] {ts} — local creds yo'q")
        return False

    try:
        with open(PERSONAL_OFFLINE_FILE) as f:
            data = json.load(f)
        result = hmac.compare_digest(password_hash, data.get("hash", ""))
        if result:
            print(f"[offline-personal] {ts} — local: MUVAFFAQIYATLI")
        else:
            print(f"[offline-personal] {ts} — local: MUVAFFAQIYATSIZ")
        return result
    except Exception as e:
        print(f"[offline-personal] {ts} — local xato: {e}")
        return False
