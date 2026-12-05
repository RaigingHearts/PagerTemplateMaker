"""Application identity and filesystem conventions for PagerTemplateMaker.

This module is deliberately independent of the GUI, logging, and settings
services. Other layers may import these constants without initializing them.
"""
import os
import sys


APP_FILEPATH = os.path.abspath(__file__)

# Use the executable directory for frozen applications and this module's
# directory for normal source execution.
if getattr(sys, "frozen", False):
    BASE_DIRPATH = os.path.dirname(os.path.abspath(sys.executable))
else:
    BASE_DIRPATH = os.path.dirname(os.path.dirname(os.path.dirname(APP_FILEPATH)))

APPNAME = "PagerTemplateMaker"
APPTITLE = "PagerTemplateMaker"

# Shared convention: each application stores persistent application data in
# a sibling directory named <APPNAME>_appdata.
APPDATA_DIRNAME = "{}_appdata".format(APPNAME)
APPDATA_DIRPATH = os.path.join(BASE_DIRPATH, APPDATA_DIRNAME)

# Shared rotating log file stored with the application data.
LOG_FILENAME = "{}.log".format(APPNAME)
LOG_FILEPATH = os.path.join(APPDATA_DIRPATH, LOG_FILENAME)
