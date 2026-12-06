"""GUI-independent logging configuration for PagerTemplateMaker."""

import logging
import os
import sys
from logging.handlers import RotatingFileHandler

from modules.foundation import appconfig


_LOGGER_MARKER = "_pager_template_maker_configured"
_MAX_LOG_BYTES = 1024 * 1024
_BACKUP_COUNT = 5
_FILE_FORMAT = "%(asctime)s - %(levelname)s - %(name)s - %(message)s"
_CONSOLE_FORMAT = "%(levelname)s - %(message)s"


def _available_console_stream():
    """Return a usable standard stream, or None for windowed/frozen launches."""
    for stream in (sys.__stderr__, sys.__stdout__, sys.stderr, sys.stdout):
        if stream is not None and not getattr(stream, "closed", False):
            return stream
    return None


def initialize_logging(level=logging.INFO, appdata_dir=None):
    """Initialize the application logger once and return it.

    Logs are written to a UTF-8 rotating file in APPDATA_DIRPATH. A console
    handler is added only when Python exposes a usable standard stream.
    If the appdata directory or log file cannot be opened, logging remains
    available through the console handler when one exists.
    """
    logger = logging.getLogger(appconfig.APPNAME)
    logger.setLevel(level)
    logger.propagate = False

    if getattr(logger, _LOGGER_MARKER, False):
        return logger

    log_directory = appdata_dir or appconfig.APPDATA_DIRPATH
    console_stream = _available_console_stream()

    if console_stream is not None:
        console_handler = logging.StreamHandler(console_stream)
        console_handler.setFormatter(logging.Formatter(_CONSOLE_FORMAT))
        logger.addHandler(console_handler)

    try:
        os.makedirs(log_directory, exist_ok=True)
        log_path = (
            appconfig.LOG_FILEPATH
            if appdata_dir is None
            else os.path.join(log_directory, appconfig.LOG_FILENAME)
        )
        file_handler = RotatingFileHandler(
            log_path,
            maxBytes=_MAX_LOG_BYTES,
            backupCount=_BACKUP_COUNT,
            encoding="utf-8",
        )
        file_handler.setFormatter(logging.Formatter(_FILE_FORMAT))
        logger.addHandler(file_handler)
    except OSError:
        # Keep the application usable even when persistent logging is unavailable.
        if logger.handlers:
            logger.exception(
                "ログファイルを初期化できませんでした。コンソール出力へ切り替えます。"
            )
        else:
            logger.addHandler(logging.NullHandler())

    setattr(logger, _LOGGER_MARKER, True)
    return logger


def get_logger(name=None):
    """Return the application logger or a named child logger."""
    logger = logging.getLogger(appconfig.APPNAME)
    if not getattr(logger, _LOGGER_MARKER, False):
        initialize_logging()
    if name:
        return logger.getChild(name)
    return logger
