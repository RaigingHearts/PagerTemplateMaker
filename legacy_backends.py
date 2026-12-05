"""Compatibility import for modules.foundation.legacy_backends."""
import sys
from modules.foundation import legacy_backends as _implementation
sys.modules[__name__] = _implementation
