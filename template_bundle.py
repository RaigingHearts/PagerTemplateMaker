"""Compatibility import for modules.templates.template_bundle."""
import sys
from modules.templates import template_bundle as _implementation
sys.modules[__name__] = _implementation
