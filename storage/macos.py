"""macOS Keychain-backed secure storage."""

import base64
import getpass
import subprocess

from storage.base import SecureStorage, SecureStorageError


class MacOSKeychainStorage(SecureStorage):
    """Store opaque bytes in the login Keychain via Apple's ``security`` tool."""

    _SERVICE = "ADBioGuard"

    def _account(self, key: str) -> str:
        return f"{getpass.getuser()}:{key}"

    def set_secret(self, key: str, value: bytes) -> None:
        encoded = base64.b64encode(value).decode("ascii")
        result = subprocess.run(
            ["security", "add-generic-password", "-a", self._account(key),
             "-s", self._SERVICE, "-w", encoded, "-U"],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            raise SecureStorageError("macOS Keychain write failed")

    def get_secret(self, key: str) -> bytes | None:
        result = subprocess.run(
            ["security", "find-generic-password", "-a", self._account(key),
             "-s", self._SERVICE, "-w"],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            return None
        try:
            return base64.b64decode(result.stdout.strip(), validate=True)
        except (ValueError, TypeError) as error:
            raise SecureStorageError("macOS Keychain value is invalid") from error

    def delete_secret(self, key: str) -> None:
        subprocess.run(
            ["security", "delete-generic-password", "-a", self._account(key),
             "-s", self._SERVICE],
            capture_output=True,
            text=True,
            check=False,
        )
