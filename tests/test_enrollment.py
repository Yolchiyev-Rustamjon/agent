import json
import unittest

from core.device.models import DeviceEnrollmentRequest
from core.network.client import BioGuardApiClient


class RecordingTransport:
    def __init__(self, response: bytes):
        self.response = response
        self.requests = []

    def __call__(self, request, timeout: float) -> bytes:
        self.requests.append((request, timeout))
        return self.response


class DeviceEnrollmentTests(unittest.TestCase):
    def test_enrollment_sends_platform_neutral_payload_without_legacy_signature(self):
        transport = RecordingTransport(
            b'{"device_id":"mac-1","platform":"macos","enrollment_status":"active","certificate_id":"cert-1"}'
        )
        client = BioGuardApiClient(
            "https://backend.example",
            signed_headers_provider=lambda: {"X-PC-ID": "legacy-device"},
            transport=transport,
        )
        request_model = DeviceEnrollmentRequest(
            platform="macos",
            device_id="mac-1",
            identifiers={"platform_uuid": "uuid-1", "serial": "serial-1"},
            location="Office",
            enrollment_token="token-1",
            public_key="-----BEGIN PUBLIC KEY-----\nkey\n-----END PUBLIC KEY-----",
        )

        response = client.enroll_device(request_model)

        request, timeout = transport.requests[0]
        self.assertEqual(request.full_url, "https://backend.example/api/agent/devices/enroll/")
        self.assertEqual(request.get_method(), "POST")
        self.assertNotIn("X-pc-id", request.headers)
        self.assertEqual(timeout, 15)
        self.assertEqual(json.loads(request.data), request_model.to_payload())
        self.assertEqual(response.device_id, "mac-1")
        self.assertEqual(response.enrollment_status, "active")
        self.assertEqual(response.certificate_id, "cert-1")

    def test_enrollment_rejects_unsupported_platform(self):
        with self.assertRaises(ValueError):
            DeviceEnrollmentRequest(
                platform="android",
                device_id="device-1",
                identifiers={},
                location="Office",
                enrollment_token="token",
                public_key="key",
            )


if __name__ == "__main__":
    unittest.main()
