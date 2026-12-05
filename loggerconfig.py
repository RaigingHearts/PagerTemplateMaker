"""Compatibility import for modules.foundation.loggerconfig."""
import sys
from modules.foundation import loggerconfig as _implementation
sys.modules[__name__] = _implementation
