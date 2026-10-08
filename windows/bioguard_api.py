"""Compatibility alias for app.controller."""
import importlib
import sys

sys.modules[__name__] = importlib.import_module("app.controller")
