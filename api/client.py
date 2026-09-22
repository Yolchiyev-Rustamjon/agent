"""Backward-compatible HTTP helpers for the external BioGuard Backend.

New code should receive ``core.network.BioGuardApiClient`` explicitly. These
functions retain the public behavior used by the existing Windows UI while
delegating all transport work to that client.
"""

import logging
from typing import Any

from core.config import API_BASE, DEVICE_UUID
from core.network.client import BioGuardApiClient


LOGGER = logging.getLogger(__name__)


def _signed_headers() -> dict:
    """Return deployed certificate headers without changing their wire format."""
    headers = {"Content-Type": "application/json"}
    try:
        from core.cert import sign_request, is_activated
        if is_activated():
            sig = sign_request(DEVICE_UUID)
            if sig:
                headers["X-PC-ID"]        = sig.get("pc_id", "")
                headers["X-Timestamp"]    = sig.get("timestamp", "")
                headers["X-Signature"]    = sig.get("signature", "")
                headers["X-Cert-ID"]      = sig.get("cert_id", "")
    except Exception as error:
        # Compatibility requires legacy requests to remain possible. Do not
        # discard this failure silently or log certificate/private-key data.
        LOGGER.warning("Could not create legacy device signature: %s", type(error).__name__)
    return headers


def get_default_client() -> BioGuardApiClient:
    """Construct the compatibility client using the configured backend URL."""
    return BioGuardApiClient(API_BASE, signed_headers_provider=_signed_headers)


def api_post(path: str, payload: dict) -> dict:
    """Compatibility wrapper retaining the old function name and arguments."""
    return get_default_client().post(path, payload)


def api_get(path: str) -> Any:
    """Compatibility wrapper retaining JSON-or-text response behavior."""
    return get_default_client().get(path)


def is_online() -> bool:
    """Return whether the configured backend health endpoint is reachable."""
    return get_default_client().is_online()
