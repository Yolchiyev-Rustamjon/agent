"""Legacy Windows certificate persistence; original paths/bytes preserved."""
import os
import json

CERT_DIR  = os.path.join(os.environ.get("APPDATA", ""), "ADBioGuard")
CERT_FILE = os.path.join(CERT_DIR, "cert.json")
KEY_FILE  = os.path.join(CERT_DIR, "private.pem")
KEY_FILE_ENC = os.path.join(CERT_DIR, "private.pem.dpapi")


def _ensure_dir():
    os.makedirs(CERT_DIR, exist_ok=True)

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

def delete_cert():
    """Sertifikatni o'chiradi (deactivation)."""
    for f in [CERT_FILE, KEY_FILE, KEY_FILE_ENC]:
        try:
            os.remove(f)
        except Exception:
            pass
