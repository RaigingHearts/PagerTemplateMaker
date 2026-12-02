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


class BundledPreviewServiceTests(unittest.TestCase):
    def setUp(self):
        self.backend = RecordingFileIOBackend()
        self.file_io = FileIOAdapter(self.backend)
        self.service = BundledPreviewService(self.file_io, str(DEFAULT))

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

    def test_missing_bundled_files_preserve_invalid_context_error(self):
        with tempfile.TemporaryDirectory() as missing_dir:
            service = BundledPreviewService(self.file_io, missing_dir)
            with self.assertRaisesRegex(ValueError, "video data"):
                service.load_default_context()


if __name__ == "__main__":
    unittest.main()
