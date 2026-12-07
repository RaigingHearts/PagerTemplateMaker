"""Tests for application identity and path conventions."""
import importlib
import os
import sys

from modules.foundation import appconfig


def test_application_identity_is_defined():
    assert appconfig.APPNAME == "PagerTemplateMaker"
    assert appconfig.APPTITLE == "PagerTemplateMaker"


def test_appdata_directory_uses_shared_name_convention():
    assert appconfig.APPDATA_DIRNAME == "{}_appdata".format(appconfig.APPNAME)
    assert appconfig.APPDATA_DIRPATH == os.path.join(
        appconfig.BASE_DIRPATH, appconfig.APPDATA_DIRNAME
    )


def _assert_base_directory_for_execution_mode(monkeypatch, frozen, executable):
    try:
        with monkeypatch.context() as patch:
            patch.setattr(sys, "frozen", frozen, raising=False)
            patch.setattr(sys, "executable", executable)
            importlib.reload(appconfig)

            assert appconfig.APP_FILEPATH == os.path.abspath(appconfig.__file__)
            if frozen:
                expected_base = os.path.dirname(os.path.abspath(executable))
            else:
                expected_base = os.path.abspath(
                    os.path.join(os.path.dirname(appconfig.__file__), "..", "..")
                )
            assert appconfig.BASE_DIRPATH == expected_base
    finally:
        # Restore module constants after the patched sys attributes are removed.
        importlib.reload(appconfig)


def test_base_directory_uses_application_root_for_normal_execution(monkeypatch):
    executable = os.path.abspath(
        os.path.join(os.path.dirname(appconfig.__file__), "runtime", "python.exe")
    )
    _assert_base_directory_for_execution_mode(monkeypatch, False, executable)


def test_base_directory_uses_executable_directory_for_frozen_execution(monkeypatch):
    executable = os.path.abspath(
        os.path.join(os.path.dirname(appconfig.__file__), "frozen", "PagerTemplateMaker.exe")
    )
    _assert_base_directory_for_execution_mode(monkeypatch, True, executable)
