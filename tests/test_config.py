import importlib
import os
import sys
import tempfile
import unittest
from unittest.mock import patch


def load_config(environment: dict[str, str]):
    """Import config with isolated runtime storage and supplied environment."""
    with tempfile.TemporaryDirectory() as app_data:
        values = {"APPDATA": app_data, **environment}
        with patch.dict(os.environ, values, clear=False):
            sys.modules.pop("core.config", None)
            return importlib.import_module("core.config")


class ConfigurationDefaultsTests(unittest.TestCase):
    def test_production_defaults_disable_developer_controls(self):
        """Would fail if an installation exposes developer unlocking by default."""
        config = load_config({"ADBIOGUARD_ENV": "production"})

        self.assertFalse(config.DEV_MODE)

    def test_explicit_development_environment_enables_developer_controls(self):
        """Would fail if environment-based deployment settings are ignored."""
        config = load_config({"ADBIOGUARD_ENV": "production"})

        settings = config.get_settings({
            "ADBIOGUARD_ENV": "development",
            "ADBIOGUARD_API_BASE": "https://sibilantly-penanceless-young.ngrok-free.dev",
            "ADBIOGUARD_DEV_MODE": "true",
            "ADBIOGUARD_DEMO_MODE": "true",
        })

        self.assertEqual(settings.environment, "development")
        self.assertEqual(settings.api_base, "https://sibilantly-penanceless-young.ngrok-free.dev")
        self.assertTrue(settings.dev_mode)
        self.assertTrue(settings.demo_mode)


if __name__ == "__main__":
    unittest.main()
