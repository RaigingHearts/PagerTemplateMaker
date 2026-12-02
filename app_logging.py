"""Small logging interface for application-specific and future shared backends.

The adapter contract is intentionally independent of the common foundation API.
A backend implements debug/info/warning/error(message); the standard-library
backend keeps the application runnable until a shared backend is selected.
"""
import logging


class LoggerAdapter:
    """Expose a stable four-level logging interface over an injected backend."""

    def __init__(self, backend):
        self._backend = backend

    def debug(self, message):
        return self._backend.debug(message)

    def info(self, message):
        return self._backend.info(message)

    def warning(self, message):
        return self._backend.warning(message)

    def error(self, message):
        return self._backend.error(message)


class StandardLoggerBackend:
    """Legacy-compatible backend implemented with Python's logging module."""

    def __init__(self, name="PagerTemplateMaker"):
        self._logger = logging.getLogger(name)

    def debug(self, message):
        self._logger.debug(message)

    def info(self, message):
        self._logger.info(message)

    def warning(self, message):
        self._logger.warning(message)

    def error(self, message):
        self._logger.error(message)
