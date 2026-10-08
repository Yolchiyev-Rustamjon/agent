"""Compatibility alias for services.lan_server."""
import importlib
import sys

sys.modules[__name__] = importlib.import_module("services.lan_server")
