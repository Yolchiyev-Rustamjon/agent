"""Source regression checks; native installer interaction still requires a VM."""
from pathlib import Path
import re
import unittest

SOURCE = Path(__file__).resolve().parents[1] / 'builders/windows/bioguard_installer.iss'

def source_code():
    code = SOURCE.read_text(encoding='utf-8')
    include = SOURCE.with_name('installer_network.iss')
    if include.exists():
        code += '\n' + include.read_text(encoding='utf-8')
    return code


class InstallerCancellationTests(unittest.TestCase):
    def test_timer_callback_types_are_supported_by_inno_setup_6(self):
        code = source_code()
        self.assertNotRegex(code, r'\bNativeInt\b')
        self.assertRegex(code, r'lpTimerFunc:\s*Longword')

    def test_network_checks_never_use_synchronous_send_or_wait(self):
        code = source_code()
        self.assertNotRegex(code, r"\.Open\('POST',\s*Url,\s*False\)")
        self.assertIn('WaitForResponse(0)', code)
        self.assertIn('AllowCancelDuringInstall=yes', code)

    def test_cancel_and_teardown_abort_pending_request_and_stop_timer(self):
        code = source_code()
        for name in ('CancelButtonClick', 'DeinitializeSetup'):
            body = re.search(r'procedure ' + name + r'\b.*?\nend;', code, re.S)
            self.assertIsNotNone(body, name)
            self.assertIn('StopPendingRequest', body.group())
        self.assertIn('PendingRequest.Abort', code)
        self.assertIn('KillTimer', code)


if __name__ == '__main__':
    unittest.main()
