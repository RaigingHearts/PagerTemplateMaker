"""Tests for the bundled default preview service."""
import tempfile
import unittest
from pathlib import Path

from app_adapters import FileIOAdapter
from bundled_preview_service import BundledPreviewService, DEFAULT_RAW_FILES
from legacy_backends import StandardFileIOBackend


ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / "default"


class RecordingFileIOBackend(StandardFileIOBackend):
    def __init__(self):
        self.json_reads = []

    def read_json(self, path):
        self.json_reads.append(str(path))
        return super().read_json(path)


class RecordingLogger:
    def __init__(self):
        self.errors = []

    def error(self, message):
        self.errors.append(message)


class BundledPreviewServiceTests(unittest.TestCase):
    def setUp(self):
        self.backend = RecordingFileIOBackend()
        self.file_io = FileIOAdapter(self.backend)
        self.logger = RecordingLogger()
        self.service = BundledPreviewService(
            self.file_io, str(DEFAULT), logger=self.logger
        )

    def test_reads_only_bundled_dummy_files_through_injected_io(self):
        context = self.service.load_default_context()

        self.assertEqual(
            self.backend.json_reads,
            [str(DEFAULT / DEFAULT_RAW_FILES[key])
             for key in ("video", "comments", "channel")],
        )
        self.assertIn("video", context)
        self.assertIn("comments", context)
        self.assertIn("channel_data", context)

    def test_context_uses_shared_preview_data_shape(self):
        context = self.service.load_default_context()
        self.assertIsInstance(context["comments"], list)
        self.assertIn("channelThumbnailUrl", context["video"]["snippet"])

    def test_invalid_json_is_reported_through_injected_logger(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            invalid_json = Path(temp_dir) / "invalid.json"
            invalid_json.write_text("{", encoding="utf-8")

            result = self.service._load_json_data(str(invalid_json))

        self.assertIsNone(result)
        self.assertEqual(
            self.logger.errors,
            ["エラー: JSON形式が不正です - {}".format(invalid_json)],
        )

    def test_missing_bundled_files_preserve_invalid_context_error(self):
        with tempfile.TemporaryDirectory() as missing_dir:
            service = BundledPreviewService(self.file_io, missing_dir)
            with self.assertRaisesRegex(ValueError, "video data"):
                service.load_default_context()


if __name__ == "__main__":
    unittest.main()
