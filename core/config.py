"""Runtime configuration with safe production defaults.

The legacy module constants remain available so the current UI/orchestration
can migrate incrementally. New code should receive :class:`Settings` instead
of importing mutable global configuration.
"""

from dataclasses import dataclass
import getpass
import os
import subprocess
import sys
import uuid as _uuid
from collections.abc import Mapping
from urllib.parse import urlparse


DEFAULT_API_BASE = "https://denny-halolike-tenisha.ngrok-free.dev"
VALID_ENVIRONMENTS = frozenset({"development", "testing", "production"})


def _parse_bool(value: str | None, *, default: bool) -> bool:
    if value is None:
        return default
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError("Boolean settings must be true/false, yes/no, on/off, or 1/0")


@dataclass(frozen=True)
class Settings:
    """Deployment settings loaded from explicit ``ADBIOGUARD_*`` variables."""

    environment: str
    api_base: str
    dev_mode: bool
    demo_mode: bool


def get_settings(environ: Mapping[str, str] | None = None) -> Settings:
    """Load settings without allowing development behavior in production by default."""
    source = os.environ if environ is None else environ
    environment = source.get("ADBIOGUARD_ENV", "production").strip().lower()
    if environment not in VALID_ENVIRONMENTS:
        raise ValueError(
            "ADBIOGUARD_ENV must be development, testing, or production"
        )

    api_base = source.get("ADBIOGUARD_API_BASE", DEFAULT_API_BASE).rstrip("/")
    parsed = urlparse(api_base)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("ADBIOGUARD_API_BASE must be an absolute HTTP(S) URL")
    if environment == "production" and parsed.scheme != "https":
        raise ValueError("Production ADBIOGUARD_API_BASE must use HTTPS")

    return Settings(
        environment=environment,
        api_base=api_base,
        dev_mode=_parse_bool(
            source.get("ADBIOGUARD_DEV_MODE"),
            # The development profile is intended for the existing desktop
            # demo. Production still keeps developer controls disabled.
            default=environment in {"development", "testing"},
        ),
        demo_mode=_parse_bool(
            source.get("ADBIOGUARD_DEMO_MODE"),
            # Preserve the demo experience in non-production profiles while
            # allowing deployments to explicitly turn it off.
            default=environment in {"development", "testing"},
        ),
    )


SETTINGS = get_settings()
API_BASE = SETTINGS.api_base
DEV_MODE = SETTINGS.dev_mode
DEMO_MODE = SETTINGS.demo_mode
USERNAME = getpass.getuser()


def get_device_uuid() -> str:
    """Windows MachineGUID — PC ning noyob identifikatori."""
    try:
        out = subprocess.check_output(
            ["reg", "query",
             r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Cryptography",
             "/v", "MachineGuid"],
            stderr=subprocess.DEVNULL
        ).decode(errors="ignore")
        for line in out.splitlines():
            if "MachineGuid" in line:
                return line.strip().split()[-1]
    except Exception:
        pass
    # Fallback — application data directory, not the project working directory.
    path = os.path.join(_application_data_dir(), "uuid.txt")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as stored_uuid:
            return stored_uuid.read().strip()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    uid = str(_uuid.uuid4())
    with open(path, "w", encoding="utf-8") as stored_uuid:
        stored_uuid.write(uid)
    return uid


def _application_data_dir() -> str:
    """Return a per-user application-data directory without Windows-only paths."""
    app_data = os.environ.get("APPDATA")
    if app_data:
        return os.path.join(app_data, "ADBioGuard")
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support/ADBioGuard")
    return os.path.expanduser("~/.local/share/ADBioGuard")


def get_windows_license() -> str:
    """Windows Product ID — litsenziya identifikatori."""
    try:
        out = subprocess.check_output(
            ["reg", "query",
             r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows NT\CurrentVersion",
             "/v", "ProductId"],
            stderr=subprocess.DEVNULL
        ).decode(errors="ignore")
        for line in out.splitlines():
            if "ProductId" in line:
                return line.strip().split()[-1]
    except Exception:
        pass
    return "UNKNOWN"


DEVICE_UUID     = get_device_uuid()
WINDOWS_LICENSE = get_windows_license()
