"""Compatibility alias for platform_adapters.windows.taskbar."""
import importlib
import sys

sys.modules[__name__] = importlib.import_module("platform_adapters.windows.taskbar")
