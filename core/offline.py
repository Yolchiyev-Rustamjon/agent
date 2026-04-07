"""
core/offline.py — Internet uzilganda offline kirish (doc 06-bo'lim)

Hash algoritmi: PBKDF2-HMAC-SHA256, 100_000 iteration, 32-byte salt
  → Rainbow table va brute-force ga qarshi himoya

Org bilan (admin):
  - Serverdan kelgan PBKDF2 hash saqlaydi
  - Local da tekshiradi (internet shart emas)

Orgsiz (personal):
  - Foydalanuvchi o'zi parol o'rnatadi
  - Internet bor → server tekshiradi
  - Internet yo'q → local PBKDF2 tekshiruvi
"""

import os
import json
import hashlib
import hmac
import base64
import secrets
import urllib.request

from core.config import API_BASE, DEVICE_UUID

OFFLINE_FILE          = os.path.join(os.environ.get("APPDATA", ""), "ADBioGuard", "offline.json")
PERSONAL_OFFLINE_FILE = os.path.join(os.environ.get("APPDATA", ""), "ADBioGuard", "personal_offline.json")
ADMIN_FILE            = os.path.join(os.environ.get("APPDATA", ""), "ADBioGuard", "admin.json")

PBKDF2_ITERATIONS = 100_000
PBKDF2_DKLEN      = 32


# ── Admin parol (aktivatsiyada o'rnatiladi, MAJBURIY) ─────────────────────

def has_admin_password() -> bool:
    return os.path.exists(ADMIN_FILE)


def set_admin_password(password: str):
    """Aktivatsiyada o'rnatiladi — MAJBURIY, o'tkazib bo'lmaydi."""
    if not password or len(password) < 6:
        raise ValueError("Admin parol kamida 6 ta belgi bo'lishi kerak")
    import secrets
    salt = secrets.token_bytes(32)
    import base64
    import hashlib
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PBKDF2_ITERATIONS, dklen=PBKDF2_DKLEN)
    pw_hash = base64.b64encode(dk).decode()
    pw_salt = base64.b64encode(salt).decode()
    os.makedirs(os.path.dirname(ADMIN_FILE), exist_ok=True)
    with open(ADMIN_FILE, "w") as f:
        json.dump({
            "hash":       pw_hash,
            "salt":       pw_salt,
            "algo":       "pbkdf2_sha256",
            "iterations": PBKDF2_ITERATIONS,
        }, f)
    try:
        os.chmod(ADMIN_FILE, 0o600)
    except Exception:
        pass
    print("[admin] parol o'rnatildi")


def verify_admin_password(password: str) -> bool:
    """Admin panel kirish uchun parol tekshiruvi."""
    if not has_admin_password():
        return False
    try:
        with open(ADMIN_FILE) as f:
            data = json.load(f)
        import base64, hashlib, hmac as _hmac
        stored_hash = data.get("hash", "")
        stored_salt = data.get("salt", "")
        if not stored_salt:
            # legacy sha256
            ph = hashlib.sha256(password.encode()).hexdigest()
            return _hmac.compare_digest(ph, stored_hash)
        salt = base64.b64decode(stored_salt)
        dk   = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PBKDF2_ITERATIONS, dklen=PBKDF2_DKLEN)
        expected = base64.b64encode(dk).decode()
        return _hmac.compare_digest(expected, stored_hash)
    except Exception:
        return False


def get_admin_token() -> str:
    """
    LAN token — org_slug + admin hash dan olinadi.
    Bir xil orgdagi barcha PC larda bir xil token.
    """
    try:
        from core.cert import get_org_slug
        org_slug = get_org_slug()
        if not org_slug or not has_admin_password():
            return ""
        with open(ADMIN_FILE) as f:
            data = json.load(f)
        import hashlib
        raw = f"{org_slug}:{data.get('hash', '')}"
        return hashlib.sha256(raw.encode()).hexdigest()[:32]
    except Exception:
        return ""


# ── Hash yordamchi funksiyalar ─────────────────────────────────────────────

def _hash_password(password: str, salt: bytes | None = None) -> tuple[str, str]:
    """
    PBKDF2-HMAC-SHA256 bilan parolni hashlaydi.
    Qaytaradi: (hash_b64, salt_b64)
    """
    if salt is None:
        salt = secrets.token_bytes(32)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
        dklen=PBKDF2_DKLEN,
    )
    return base64.b64encode(dk).decode(), base64.b64encode(salt).decode()


def _verify_password(password: str, stored_hash: str, stored_salt: str) -> bool:
    """Kiritilgan parolni saqlangan PBKDF2 hash bilan tekshiradi."""
    try:
        salt = base64.b64decode(stored_salt)
        expected, _ = _hash_password(password, salt)
        return hmac.compare_digest(expected, stored_hash)
    except Exception:
        return False


def _is_legacy_sha256(stored: dict) -> bool:
    """Eski SHA-256 formatmi? (salt yo'q)"""
    return "salt" not in stored


def _verify_legacy(password: str, stored_hash: str) -> bool:
    """Eski SHA-256 hash tekshiruvi — migration uchun."""
    ph = hashlib.sha256(password.encode()).hexdigest()
    return hmac.compare_digest(ph, stored_hash)


# ── Org admin offline creds (serverdan keladi) ────────────────────────────

def has_offline_creds() -> bool:
    return os.path.exists(OFFLINE_FILE)


def save_offline_creds(username: str, password_hash: str, password_salt: str = ""):
    """
    Serverdan kelgan admin hash ni saqlaydi.
    Server PBKDF2 yuborsa — salt ham keladi.
    Eski server SHA-256 yuborsa — migration qilinadi (salt bo'sh).
    """
    os.makedirs(os.path.dirname(OFFLINE_FILE), exist_ok=True)
    data = {
        "type":     "org_admin",
        "username": username,
        "hash":     password_hash,
        "salt":     password_salt,   # bo'sh bo'lsa → eski SHA-256 format
    }
    with open(OFFLINE_FILE, "w") as f:
        json.dump(data, f)
    try:
        os.chmod(OFFLINE_FILE, 0o600)
    except Exception:
        pass


def verify_offline(username: str, password: str) -> bool:
    """Org admin offline kirish tekshiruvi. Har urinish loglanadi."""
    import time
    ts = int(time.time())

    if not has_offline_creds():
        print(f"[offline] {ts} — {username} — creds yo'q")
        return False

    try:
        with open(OFFLINE_FILE) as f:
            data = json.load(f)

        if data.get("username", "").lower() != username.lower():
            print(f"[offline] {ts} — XATO: username mos emas")
            return False

        stored_hash = data.get("hash", "")
        stored_salt = data.get("salt", "")

        # Eski SHA-256 format (server hali yangilanmagan)
        if _is_legacy_sha256(data) or not stored_salt:
            result = _verify_legacy(password, stored_hash)
            algo = "SHA-256 (legacy)"
        else:
            result = _verify_password(password, stored_hash, stored_salt)
            algo = "PBKDF2"

        if result:
            print(f"[offline] {ts} — MUVAFFAQIYATLI: {username} ({algo})")
        else:
            print(f"[offline] {ts} — XATO: parol noto'g'ri ({algo})")
        return result

    except Exception as e:
        print(f"[offline] {ts} — xato: {e}")
        return False


# ── Personal offline (foydalanuvchi o'zi o'rnatadi) ───────────────────────

def has_personal_offline() -> bool:
    return os.path.exists(PERSONAL_OFFLINE_FILE)


def set_personal_offline_password(password: str) -> bool:
    """
    PBKDF2 bilan hashlaydi va saqlaydi.
    Serverga ham yuboradi (istalgan PC dan kirish uchun).
    """
    if not password or len(password) < 6:
        raise ValueError("Parol kamida 6 ta belgi bo'lishi kerak")

    pw_hash, pw_salt = _hash_password(password)

    # Serverga yuborish — istalgan PC dan verify qilsin
    # Server ham PBKDF2 formatini qabul qilishi kerak
    try:
        payload = json.dumps({
            "device_uuid":      DEVICE_UUID,
            "offline_pw_hash":  pw_hash,
            "offline_pw_salt":  pw_salt,
            "algo":             "pbkdf2_sha256",
            "iterations":       PBKDF2_ITERATIONS,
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
        pass  # Internet yo'q — faqat local
    except Exception as e:
        print(f"[offline-personal] server xato: {e}")

    # Local saqlash
    os.makedirs(os.path.dirname(PERSONAL_OFFLINE_FILE), exist_ok=True)
    with open(PERSONAL_OFFLINE_FILE, "w") as f:
        json.dump({
            "hash":       pw_hash,
            "salt":       pw_salt,
            "algo":       "pbkdf2_sha256",
            "iterations": PBKDF2_ITERATIONS,
        }, f)
    try:
        os.chmod(PERSONAL_OFFLINE_FILE, 0o600)
    except Exception:
        pass

    import time
    print(f"[offline-personal] {int(time.time())} — PBKDF2 parol o'rnatildi")
    return True


def verify_personal_offline(password: str) -> bool:
    """
    Internet bor → server tekshiradi.
    Internet yo'q → local PBKDF2 tekshiruvi.
    """
    import time
    from api.client import is_online
    ts = int(time.time())

    pw_hash_sha256 = hashlib.sha256(password.encode()).hexdigest()  # eski server uchun

    # 1. Internet bor — server tekshirsin
    if is_online():
        try:
            # Yangi format yuboramiz — server qaysi formatni tushunishiga qarab ishlaydi
            pw_hash_pbkdf2, pw_salt = _hash_password(password)
            payload = json.dumps({
                "device_uuid":      DEVICE_UUID,
                "offline_pw_hash":  pw_hash_sha256,   # eski server uchun
                "offline_pw_hash2": pw_hash_pbkdf2,   # yangi server uchun
                "offline_pw_salt":  pw_salt,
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
                print(f"[offline-personal] {ts} — server: {'OK' if verified else 'XATO'}")
                return verified
        except Exception as e:
            print(f"[offline-personal] {ts} — server xato: {e}")

    # 2. Internet yo'q — local PBKDF2
    if not has_personal_offline():
        print(f"[offline-personal] {ts} — local creds yo'q")
        return False

    try:
        with open(PERSONAL_OFFLINE_FILE) as f:
            data = json.load(f)

        stored_hash = data.get("hash", "")
        stored_salt = data.get("salt", "")

        # Eski SHA-256 format
        if not stored_salt:
            result = _verify_legacy(password, stored_hash)
            algo = "SHA-256 (legacy)"
        else:
            result = _verify_password(password, stored_hash, stored_salt)
            algo = "PBKDF2"

        print(f"[offline-personal] {ts} — local {'OK' if result else 'XATO'} ({algo})")
        return result

    except Exception as e:
        print(f"[offline-personal] {ts} — local xato: {e}")
        return False
