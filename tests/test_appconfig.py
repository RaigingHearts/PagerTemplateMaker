"""Tests for application identity and path conventions."""
import os

import appconfig


def test_application_identity_is_defined():
    assert appconfig.APPNAME == "PagerTemplateMaker"
    assert appconfig.APPTITLE == "PagerTemplateMaker"


def test_appdata_directory_uses_shared_name_convention():
    assert appconfig.APPDATA_DIRNAME == "{}_appdata".format(appconfig.APPNAME)
    assert appconfig.APPDATA_DIRPATH == os.path.join(
        appconfig.BASE_DIRPATH, appconfig.APPDATA_DIRNAME
    )


def test_source_execution_uses_module_directory_as_base(monkeypatch):
    monkeypatch.delattr(appconfig.sys, "frozen", raising=False)
    assert appconfig.BASE_DIRPATH == os.path.dirname(appconfig.APP_FILEPATH)
