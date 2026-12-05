"""Compatibility import for modules.foundation.logmessages."""
import sys
from modules.foundation import logmessages as _implementation
sys.modules[__name__] = _implementation
