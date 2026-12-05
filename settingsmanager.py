"""Compatibility import for modules.foundation.settingsmanager."""
import sys
from modules.foundation import settingsmanager as _implementation
sys.modules[__name__] = _implementation
