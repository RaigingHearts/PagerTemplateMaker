"""Tests for the application logging boundary."""
import logging
import unittest

from app_logging import LoggerAdapter, StandardLoggerBackend


class RecordingBackend:
    def __init__(self):
        self.calls = []

    def debug(self, message):
        self.calls.append(("debug", message))

    def info(self, message):
        self.calls.append(("info", message))

    def warning(self, message):
        self.calls.append(("warning", message))

    def error(self, message):
        self.calls.append(("error", message))


class LoggerAdapterTests(unittest.TestCase):
    def test_delegates_all_levels_and_messages_unchanged(self):
        backend = RecordingBackend()
        logger = LoggerAdapter(backend)

        logger.debug("debug message")
        logger.info("info message")
        logger.warning("warning message")
        logger.error("error message")

        self.assertEqual(
            backend.calls,
            [
                ("debug", "debug message"),
                ("info", "info message"),
                ("warning", "warning message"),
                ("error", "error message"),
            ],
        )

    def test_standard_backend_uses_python_logging(self):
        with self.assertLogs("PagerTemplateMaker.test", level="INFO") as captured:
            logger = LoggerAdapter(StandardLoggerBackend("PagerTemplateMaker.test"))
            logger.info("adapter works")

        self.assertTrue(any("adapter works" in message
                           for message in captured.output))


if __name__ == "__main__":
    unittest.main()
