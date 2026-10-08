"""Compatibility alias for platform_adapters.windows.display_mode."""
import importlib
import sys

sys.modules[__name__] = importlib.import_module("platform_adapters.windows.display_mode")
