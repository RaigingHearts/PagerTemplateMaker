"""Stable, GUI-independent logging API for application modules."""

import logging

from modules.foundation import loggerconfig


def get_logger(name=None):
    """Return the shared application logger or a named child logger."""
    return loggerconfig.get_logger(name)


def log_message(level, message, exc_info=False):
    """Write a message at the requested standard logging level.

    Unknown level names are recorded as warnings instead of silently
    disappearing or raising from a caller's error-handling path.
    """
    logger = get_logger()
    numeric_level = getattr(logging, str(level).upper(), None)
    if not isinstance(numeric_level, int):
        logger.warning("未知のログレベル %r: %s", level, message, exc_info=exc_info)
        return
    logger.log(numeric_level, message, exc_info=exc_info)


def debug(message, exc_info=False):
    log_message("DEBUG", message, exc_info)


def info(message, exc_info=False):
    log_message("INFO", message, exc_info)


def warning(message, exc_info=False):
    log_message("WARNING", message, exc_info)


def error(message, exc_info=False):
    log_message("ERROR", message, exc_info)


def critical(message, exc_info=False):
    log_message("CRITICAL", message, exc_info)
