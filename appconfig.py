"""Application identity and filesystem conventions.

This root-level compatibility module mirrors modules.foundation.appconfig so
legacy imports and reload-based path tests continue to work.
"""
import os
import sys

APP_FILEPATH = os.path.abspath(__file__)

# The source entry point remains in the project root.
if getattr(sys, "frozen", False):
    BASE_DIRPATH = os.path.dirname(os.path.abspath(sys.executable))
else:
    BASE_DIRPATH = os.path.dirname(APP_FILEPATH)

APPNAME = "PagerTemplateMaker"
APPTITLE = "PagerTemplateMaker"
APPDATA_DIRNAME = "{}_appdata".format(APPNAME)
APPDATA_DIRPATH = os.path.join(BASE_DIRPATH, APPDATA_DIRNAME)
LOG_FILENAME = "{}.log".format(APPNAME)
LOG_FILEPATH = os.path.join(APPDATA_DIRPATH, LOG_FILENAME)
