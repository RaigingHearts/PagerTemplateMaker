"""Compatibility import for modules.foundation.appconfig."""
import sys
from modules.foundation import appconfig as _implementation
sys.modules[__name__] = _implementation
