"""Source regression checks; native installer interaction still requires a VM."""
from pathlib import Path
import unittest

SOURCE = Path(__file__).resolve().parents[1] / 'builders/windows/bioguard_installer.iss'

def source_code():
    code = SOURCE.read_text(encoding='utf-8')
    include = SOURCE.with_name('installer_network.iss')
    if include.exists():
        code += '\n' + include.read_text(encoding='utf-8')
    return code


class InstallerCancellationTests(unittest.TestCase):
    def test_server_enrollment_cannot_block_file_installation(self):
        code = source_code()
        for forbidden in ('/api/agent/check-pc/', '/api/agent/validate-code/',
                          'WinHttpRequest', 'NextButtonClick', 'ActivationCodePage'):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, code)

    def test_native_cancel_and_optional_agent_launch_are_preserved(self):
        code = source_code()
        self.assertIn('AllowCancelDuringInstall=yes', code)
        self.assertIn('nowait postinstall skipifsilent runasoriginaluser', code)
        self.assertNotIn('CancelButtonClick', code)

    def test_provisioning_precedes_optional_agent_launch_and_has_no_secret_arguments(self):
        code = source_code()
        self.assertLess(code.index('Parameters: "--installer-activation"'),
                        code.index('Description: "AD BioGuard ni hozir ishga tushirish"'))
        self.assertIn('Flags: skipifsilent runasoriginaluser', code)


if __name__ == '__main__':
    unittest.main()
