"""Compatibility import for modules.preview.preview_data."""
import sys
from modules.preview import preview_data as _implementation
sys.modules[__name__] = _implementation
