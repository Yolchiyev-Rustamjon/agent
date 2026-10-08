"""Compatibility alias for services.disable_manager."""
import importlib
import sys

sys.modules[__name__] = importlib.import_module("services.disable_manager")
