import unittest
from unittest.mock import Mock, patch
import sys

from platform_adapters.windows import service_security


class ServiceAdministrationTests(unittest.TestCase):
    def test_missing_vm_flag_never_calls_service_mutation(self):
        native = Mock()
        with patch.dict(sys.modules, {'win32serviceutil': native}):
            for command in ('install', 'start', 'stop', 'remove'):
                with self.subTest(command=command), self.assertRaises(SystemExit):
                    service_security.service_cli(Mock(), [command])
        native.InstallService.assert_not_called()
        native.StartService.assert_not_called()
        native.StopService.assert_not_called()
        native.RemoveService.assert_not_called()

    def test_status_is_read_only_without_vm_flag(self):
        native = Mock()
        with patch.dict(sys.modules, {'win32serviceutil': native}), patch('builtins.print'):
            self.assertEqual(service_security.service_cli(Mock(), ['status']), 0)
        native.QueryServiceStatus.assert_called_once_with('BioGuardAuthority')
        native.InstallService.assert_not_called()

    def test_non_elevated_vm_mutation_is_rejected(self):
        native = Mock()
        windll = Mock()
        windll.shell32.IsUserAnAdmin.return_value = False
        with patch.dict(sys.modules, {'win32serviceutil': native}), patch('ctypes.windll', windll, create=True):
            with self.assertRaises(SystemExit):
                service_security.service_cli(Mock(), ['install', '--vm-test'])
        native.InstallService.assert_not_called()

    def test_workspace_install_path_is_rejected(self):
        with self.assertRaises(ValueError):
            service_security.validate_install_tree('C:/Users/User/Desktop/BioGuardService.exe', 'C:/Program Files')

    def test_protected_files_have_administrative_owner_not_original_user(self):
        security = Mock(SE_FILE_OBJECT=1, DACL_SECURITY_INFORMATION=4,
                        PROTECTED_DACL_SECURITY_INFORMATION=0x80000000, OWNER_SECURITY_INFORMATION=1)
        with patch.dict(sys.modules, {'win32security': security}):
            service_security._protect_files(['file'], 'S-1-5-80-1')
        call = security.SetNamedSecurityInfo.call_args.args
        self.assertEqual(call[3], security.ConvertStringSidToSid.return_value)
        self.assertTrue(call[2] & 1)
        security.ConvertStringSidToSid.assert_called_once_with('S-1-5-32-544')

    def test_non_crash_service_failures_trigger_recovery(self):
        service = Mock(SC_MANAGER_CONNECT=1, SERVICE_ALL_ACCESS=2,
                       SERVICE_CONFIG_SERVICE_SID_INFO=5, SERVICE_SID_TYPE_UNRESTRICTED=1,
                       SERVICE_CONFIG_FAILURE_ACTIONS=2, SERVICE_CONFIG_FAILURE_ACTIONS_FLAG=4,
                       SC_ACTION_RESTART=1, SC_ACTION_NONE=0)
        security = Mock(DACL_SECURITY_INFORMATION=4)
        with patch.dict(sys.modules, {'win32service': service, 'win32security': security}), \
             patch.object(service_security, '_service_sid', return_value='S-1-5-80-1'):
            service_security._configure_service()
        service.ChangeServiceConfig2.assert_any_call(service.OpenService.return_value, 4, True)


if __name__ == '__main__':
    unittest.main()
