"""Compatibility alias for platform_adapters.windows.keyboard."""
import importlib
import sys

sys.modules[__name__] = importlib.import_module("platform_adapters.windows.keyboard")
