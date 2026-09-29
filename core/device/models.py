"""Typed device identity and platform-neutral enrollment values."""

from dataclasses import dataclass, field
from typing import Any, Mapping


SUPPORTED_PLATFORMS = frozenset({"windows", "macos", "linux"})


@dataclass(frozen=True)
class DeviceIdentity:
    """Platform metadata used for lookup; it is not cryptographic proof."""

    platform: str
    device_id: str
    identifiers: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.platform not in SUPPORTED_PLATFORMS:
            raise ValueError(f"Unsupported platform: {self.platform}")
        if not self.device_id.strip():
            raise ValueError("device_id must not be empty")


@dataclass(frozen=True)
class DeviceEnrollmentRequest:
    """Request for the separate Backend Agent enrollment contract."""

    platform: str
    device_id: str
    identifiers: Mapping[str, Any]
    location: str
    enrollment_token: str
    public_key: str
    attestation: Mapping[str, Any] | None = None

    def __post_init__(self) -> None:
        if self.platform not in SUPPORTED_PLATFORMS:
            raise ValueError(f"Unsupported platform: {self.platform}")
        for name, value in {
            "device_id": self.device_id,
            "location": self.location,
            "enrollment_token": self.enrollment_token,
            "public_key": self.public_key,
        }.items():
            if not value.strip():
                raise ValueError(f"{name} must not be empty")

    def to_payload(self) -> dict[str, Any]:
        return {
            "platform": self.platform,
            "device_id": self.device_id,
            "identifiers": dict(self.identifiers),
            "location": self.location,
            "enrollment_token": self.enrollment_token,
            "public_key": self.public_key,
            "attestation": self.attestation,
        }


@dataclass(frozen=True)
class DeviceEnrollmentResponse:
    """Normalized Backend enrollment response."""

    device_id: str
    platform: str
    enrollment_status: str
    certificate_id: str | None = None
    organization_id: str | None = None

    @classmethod
    def from_payload(cls, payload: Mapping[str, Any]) -> "DeviceEnrollmentResponse":
        try:
            device_id = str(payload["device_id"])
            platform = str(payload["platform"])
            status = str(payload["enrollment_status"])
        except KeyError as error:
            raise ValueError(f"Enrollment response missing {error.args[0]}") from error
        return cls(
            device_id=device_id,
            platform=platform,
            enrollment_status=status,
            certificate_id=(
                str(payload["certificate_id"])
                if payload.get("certificate_id") is not None
                else None
            ),
            organization_id=(
                str(payload["organization_id"])
                if payload.get("organization_id") is not None
                else None
            ),
        )
