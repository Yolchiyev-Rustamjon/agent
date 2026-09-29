"""
core/cert.py — PC Sertifikat boshqaruvi (doc 10-bo'lim)

Oqim:
  O'rnatish:
    1. RSA keypair yaratiladi
    2. Public key + activation_code + device_uuid + windows_license → server
    3. Server → unique PC sertifikat qaytaradi
    4. Sertifikat + private key saqlanadi:
         - TPM mavjud bo'lsa → Windows DPAPI (CryptProtectData) orqali shifrlangan
         - TPM yo'q bo'lsa  → APPDATA ga oddiy fayl (chmod 600)

  Har so'rovda:
    - Timestamp + pc_id → RSA PKCS1v15 bilan imzolanadi
    - Server imzoni public key orqali tekshiradi (replay attack himoyasi)
"""

import os
import json
import hmac
import hashlib
import time
import sys
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.backends import default_backend


def _cert_dir() -> str:
    app_data = os.environ.get("APPDATA")
    if app_data:
        return os.path.join(app_data, "ADBioGuard")
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support/ADBioGuard")
    return os.path.expanduser("~/.local/share/ADBioGuard")


CERT_DIR  = _cert_dir()
CERT_FILE = os.path.join(CERT_DIR, "cert.json")
KEY_FILE  = os.path.join(CERT_DIR, "private.pem")
KEY_FILE_ENC = os.path.join(CERT_DIR, "private.pem.dpapi")


def _ensure_dir():
    os.makedirs(CERT_DIR, exist_ok=True)


# ── TPM / DPAPI ───────────────────────────────────────────────────────────────

def _dpapi_encrypt(data: bytes) -> bytes | None:
    """Windows DPAPI (CryptProtectData) orqali shifrlaydi — TPM bog'langan."""
    try:
        import ctypes, ctypes.wintypes
        crypt = ctypes.windll.crypt32
        class DATA_BLOB(ctypes.Structure):
            _fields_ = [("cbData", ctypes.wintypes.DWORD),
                        ("pbData", ctypes.POINTER(ctypes.c_byte))]
        buf = (ctypes.c_byte * len(data))(*data)
        inp = DATA_BLOB(len(data), buf)
        out = DATA_BLOB()
        # CRYPTPROTECT_LOCAL_MACHINE=0 → faqat shu user ochib o'qiy oladi
        if crypt.CryptProtectData(ctypes.byref(inp), None, None, None, None, 0,
                                  ctypes.byref(out)):
            encrypted = bytes(out.pbData[:out.cbData])
            ctypes.windll.kernel32.LocalFree(out.pbData)
            return encrypted
    except Exception:
        pass
    return None


def _dpapi_decrypt(data: bytes) -> bytes | None:
    """Windows DPAPI orqali shifr ochadi."""
    try:
        import ctypes, ctypes.wintypes
        crypt = ctypes.windll.crypt32
        class DATA_BLOB(ctypes.Structure):
            _fields_ = [("cbData", ctypes.wintypes.DWORD),
                        ("pbData", ctypes.POINTER(ctypes.c_byte))]
        buf = (ctypes.c_byte * len(data))(*data)
        inp = DATA_BLOB(len(data), buf)
        out = DATA_BLOB()
        if crypt.CryptUnprotectData(ctypes.byref(inp), None, None, None, None, 0,
                                    ctypes.byref(out)):
            decrypted = bytes(out.pbData[:out.cbData])
            ctypes.windll.kernel32.LocalFree(out.pbData)
            return decrypted
    except Exception:
        pass
    return None


def generate_keypair() -> tuple[str, str]:
    """RSA keypair yaratadi. (public_pem, private_pem) qaytaradi."""
    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
        backend=default_backend()
    )
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption()
    ).decode()
    public_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode()
    return public_pem, private_pem


def save_cert(cert_data: dict, private_pem: str):
    """
    Serverdan kelgan sertifikat va private key ni saqlaydi.
    Doc 10: TPM mavjud bo'lsa DPAPI shifrlaydi, yo'q bo'lsa oddiy fayl.
    """
    _ensure_dir()
    with open(CERT_FILE, "w") as f:
        json.dump(cert_data, f)

    pem_bytes = private_pem.encode()
    encrypted = _dpapi_encrypt(pem_bytes)
    if encrypted:
        # TPM/DPAPI — shifrlangan holda saqlash (doc 10)
        with open(KEY_FILE_ENC, "wb") as f:
            f.write(encrypted)
        # Oddiy fayl bo'lsa — o'chiramiz
        if os.path.exists(KEY_FILE):
            os.remove(KEY_FILE)
        print("[cert] private key DPAPI (TPM) bilan shifrlandi")
    else:
        # Fallback — oddiy fayl, faqat owner o'qiy olsin
        with open(KEY_FILE, "w") as f:
            f.write(private_pem)
        try:
            os.chmod(KEY_FILE, 0o600)
        except Exception:
            pass
        print("[cert] private key APPDATA ga saqlandi (DPAPI yo'q)")


def _load_private_key_bytes() -> bytes | None:
    """Private key ni yuklaydi — DPAPI yoki fallback."""
    # DPAPI shifrlangan versiya
    if os.path.exists(KEY_FILE_ENC):
        with open(KEY_FILE_ENC, "rb") as f:
            encrypted = f.read()
        decrypted = _dpapi_decrypt(encrypted)
        if decrypted:
            return decrypted
    # Fallback — oddiy fayl
    if os.path.exists(KEY_FILE):
        with open(KEY_FILE, "rb") as f:
            return f.read()
    return None


def load_cert() -> dict | None:
    """Saqlangan sertifikatni yuklaydi. Yo'q bo'lsa None."""
    if not os.path.exists(CERT_FILE):
        return None
    try:
        with open(CERT_FILE) as f:
            return json.load(f)
    except Exception:
        return None


def is_activated() -> bool:
    """Agent aktivatsiyadan o'tganmi?"""
    return load_cert() is not None


def get_org_slug() -> str:
    """Sertifikatdan org_slug oladi."""
    cert = load_cert()
    if not cert:
        return ""
    return cert.get("org_slug", "")


def sign_request(pc_id: str) -> dict:
    """
    Har so'rovga qo'shiladigan imzo (doc 10-bo'lim):
    Timestamp + pc_id → RSA PKCS1v15 + SHA256 bilan imzolanadi.
    Server replay attack dan himoyalanadi.
    """
    try:
        cert = load_cert()
        if not cert:
            return {}
        key_bytes = _load_private_key_bytes()
        if not key_bytes:
            return {}

        timestamp = str(int(time.time()))
        message = f"{pc_id}:{timestamp}".encode()

        private_key = serialization.load_pem_private_key(
            key_bytes, password=None, backend=default_backend()
        )
        signature = private_key.sign(message, padding.PKCS1v15(), hashes.SHA256())

        import base64
        return {
            "pc_id":     pc_id,
            "timestamp": timestamp,
            "signature": base64.b64encode(signature).decode(),
            "cert_id":   cert.get("cert_id", ""),
        }
    except Exception as e:
        print(f"[cert] sign error: {e}")
        return {}


def delete_cert():
    """Sertifikatni o'chiradi (deactivation)."""
    for f in [CERT_FILE, KEY_FILE, KEY_FILE_ENC]:
        try:
            os.remove(f)
        except Exception:
            pass
