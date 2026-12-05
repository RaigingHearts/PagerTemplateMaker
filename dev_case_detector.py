"""Compatibility import for modules.preview.dev_case_detector."""
import sys
from modules.preview import dev_case_detector as _implementation
sys.modules[__name__] = _implementation
