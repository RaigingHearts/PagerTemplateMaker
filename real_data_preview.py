"""Compatibility import for modules.preview.real_data_preview."""
import sys
from modules.preview import real_data_preview as _implementation
sys.modules[__name__] = _implementation
