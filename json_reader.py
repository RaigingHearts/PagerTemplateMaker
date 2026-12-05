"""Compatibility import for modules.foundation.json_reader."""
import sys
from modules.foundation import json_reader as _implementation
sys.modules[__name__] = _implementation
