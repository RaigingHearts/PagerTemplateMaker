"""Compatibility import for modules.templates.template_markers."""
import sys
from modules.templates import template_markers as _implementation
sys.modules[__name__] = _implementation
