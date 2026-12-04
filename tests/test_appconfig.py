"""Tests for application identity and path conventions."""
import os
import sys

import appconfig


def test_application_identity_is_defined():
    assert appconfig.APPNAME == "PagerTemplateMaker"
    assert appconfig.APPTITLE == "PagerTemplateMaker"


def test_appdata_directory_uses_shared_name_convention():
    assert appconfig.APPDATA_DIRNAME == "{}_appdata".format(appconfig.APPNAME)
    assert appconfig.APPDATA_DIRPATH == os.path.join(
        appconfig.BASE_DIRPATH, appconfig.APPDATA_DIRNAME
    )


def test_base_directory_matches_execution_mode():
    if getattr(sys, "frozen", False):
        expected_base = os.path.dirname(os.path.abspath(sys.executable))
    else:
        expected_base = os.path.dirname(os.path.abspath(appconfig.__file__))
    assert appconfig.APP_FILEPATH == os.path.abspath(appconfig.__file__)
    assert appconfig.BASE_DIRPATH == expected_base
