"""Tests for the shared, GUI-independent logging API."""

import logging
import os

from modules.foundation from modules.foundation import appconfig
from modules.foundation import loggerconfig
from modules.foundation import logmessages
import pytest


@pytest.fixture(autouse=True)
def reset_logger_after_test():
    yield
    logger = logging.getLogger(appconfig.APPNAME)
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
    if hasattr(logger, loggerconfig._LOGGER_MARKER):
        delattr(logger, loggerconfig._LOGGER_MARKER)


def _reset_application_logger():
    logger = logging.getLogger(appconfig.APPNAME)
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
    if hasattr(logger, loggerconfig._LOGGER_MARKER):
        delattr(logger, loggerconfig._LOGGER_MARKER)
    return logger


def test_initialize_logging_creates_utf8_rotating_file(tmp_path, monkeypatch):
    logger = _reset_application_logger()
    monkeypatch.setattr(appconfig, "LOG_FILENAME", "test.log")

    initialized = loggerconfig.initialize_logging(
        appdata_dir=str(tmp_path)
    )
    initialized.info("日本語ログ")

    for handler in initialized.handlers:
        handler.flush()

    log_path = tmp_path / "test.log"
    assert log_path.is_file()
    assert "日本語ログ" in log_path.read_text(encoding="utf-8")
    file_handlers = [
        handler for handler in initialized.handlers
        if isinstance(handler, loggerconfig.RotatingFileHandler)
    ]
    assert len(file_handlers) == 1
    assert file_handlers[0].maxBytes == 1024 * 1024
    assert file_handlers[0].backupCount == 5
    assert logger is initialized


def test_initialize_logging_is_idempotent(tmp_path):
    logger = _reset_application_logger()

    first = loggerconfig.initialize_logging(appdata_dir=str(tmp_path))
    handler_ids = [id(handler) for handler in first.handlers]
    second = loggerconfig.initialize_logging(appdata_dir=str(tmp_path))

    assert second is first
    assert [id(handler) for handler in second.handlers] == handler_ids


def test_logmessages_routes_levels_and_exception_information(tmp_path, monkeypatch):
    logger = _reset_application_logger()
    loggerconfig.initialize_logging(appdata_dir=str(tmp_path))

    logmessages.debug("debug-message")
    logmessages.info("info-message")
    logmessages.warning("warning-message")
    logmessages.error("error-message")
    try:
        raise ValueError("exception-message")
    except ValueError:
        logmessages.error("caught-exception", exc_info=True)

    for handler in logger.handlers:
        handler.flush()

    content = (tmp_path / appconfig.LOG_FILENAME).read_text(encoding="utf-8")
    assert "debug-message" not in content
    assert "info-message" in content
    assert "warning-message" in content
    assert "error-message" in content
    assert "caught-exception" in content
    assert "ValueError: exception-message" in content


def test_unknown_log_level_is_recorded_as_warning(tmp_path):
    logger = _reset_application_logger()
    loggerconfig.initialize_logging(appdata_dir=str(tmp_path))

    logmessages.log_message("NOT_A_LEVEL", "unknown-level-message")

    for handler in logger.handlers:
        handler.flush()

    content = (tmp_path / appconfig.LOG_FILENAME).read_text(encoding="utf-8")
    assert "WARNING" in content
    assert "unknown-level-message" in content


def test_log_directory_failure_does_not_raise(tmp_path, monkeypatch):
    logger = _reset_application_logger()

    def fail_makedirs(*args, **kwargs):
        raise OSError("permission denied")

    monkeypatch.setattr(loggerconfig.os, "makedirs", fail_makedirs)
    initialized = loggerconfig.initialize_logging(
        appdata_dir=os.path.join(str(tmp_path), "unavailable")
    )

    assert initialized is logger
    assert getattr(initialized, loggerconfig._LOGGER_MARKER)
    assert initialized.handlers
