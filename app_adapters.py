"""Compatibility import for modules.foundation.app_adapters."""
import sys
from modules.foundation import app_adapters as _implementation
sys.modules[__name__] = _implementation
