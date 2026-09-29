"""macOS platform integration used by the cross-platform demo launcher."""

import platform
import socket
from typing import Any, Mapping

from platform_adapters.base import PlatformAdapter
from storage.base import SecureStorage


class MacOSPlatformAdapter(PlatformAdapter):
    """Keep macOS-specific behavior out of the common authentication core."""

    def __init__(self, storage: SecureStorage | None = None):
        self._storage = storage

    @property
    def platform_name(self) -> str:
        return "macos"

    def lock_session(self) -> None:
        # The pywebview lock window is the demo lock surface. System login
        # integration is intentionally deferred to a future launch-agent/PAM
        # phase and is not claimed here.
        return None

    def unlock_session(self) -> None:
        return None

    def get_device_metadata(self) -> Mapping[str, Any]:
        from core.config import DEVICE_UUID

        return {
            "device_id": DEVICE_UUID,
            "hostname": socket.gethostname(),
            "platform": self.platform_name,
            "platform_version": platform.mac_ver()[0],
        }

    def start_service(self) -> None:
        # No daemon installation is performed by the demo launcher.
        return None

    def secure_storage(self) -> SecureStorage:
        if self._storage is None:
            from storage.macos import MacOSKeychainStorage

            self._storage = MacOSKeychainStorage()
        return self._storage
