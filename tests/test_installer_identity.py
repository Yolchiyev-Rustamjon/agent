from pathlib import Path
import unittest

class InstallerIdentityTests(unittest.TestCase):
    def test_activation_and_launch_preserve_original_desktop_user_through_uac(self):
        source=(Path(__file__).resolve().parents[1]/'builders/windows/bioguard_installer.iss').read_text()
        run=source.split('[Run]',1)[1].split('[UninstallRun]',1)[0]
        entries=[entry for entry in run.split('Filename:') if 'BioGuard' in entry or 'MyAppExeName' in entry]
        self.assertEqual(len(entries),2)
        for entry in entries:
            self.assertIn('runasoriginaluser',entry)
            self.assertNotIn('runascurrentuser',entry)
