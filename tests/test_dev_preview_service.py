"""Tests for the injected developer RAW preview service."""
from pathlib import Path
import unittest

from app_adapters import FileIOAdapter
from dev_preview_service import DeveloperPreviewService
from legacy_backends import StandardFileIOBackend


ROOT = Path(__file__).resolve().parents[1]
DEV_ROOT = ROOT / "dev"


class RecordingFileIOBackend(StandardFileIOBackend):
    def __init__(self):
        self.json_reads = []
        self.directory_reads = []
        self.file_checks = []
        self.directory_checks = []

    def read_json(self, path):
        self.json_reads.append(str(path))
        return super().read_json(path)

    def list_directory(self, path):
        self.directory_reads.append(str(path))
        return super().list_directory(path)

    def is_file(self, path):
        self.file_checks.append(str(path))
        return super().is_file(path)

    def is_dir(self, path):
        self.directory_checks.append(str(path))
        return super().is_dir(path)


class DeveloperPreviewServiceTests(unittest.TestCase):
    def setUp(self):
        self.backend = RecordingFileIOBackend()
        self.file_io = FileIOAdapter(self.backend)
        self.service = DeveloperPreviewService(self.file_io)

    def test_reads_raw_through_injected_file_io_and_builds_contexts(self):
        result = self.service.discover_cases(DEV_ROOT)

        self.assertEqual(result["errors"], [])
        self.assertEqual(result["invalid_cases"], [])
        self.assertEqual(len(result["valid_cases"]), 4)
        self.assertEqual(
            set(result["preview_contexts"]),
            {path.name for path in result["valid_cases"]},
        )
        self.assertEqual(len(self.backend.json_reads), 12)
        self.assertEqual(len(self.backend.directory_reads), 1)
        self.assertTrue(self.backend.file_checks)
        self.assertTrue(self.backend.directory_checks)
        for context in result["preview_contexts"].values():
            self.assertIn("video", context)
            self.assertIn("comments", context)
            self.assertIn("channel_data", context)

    def test_contexts_use_shared_preview_data_shape(self):
        result = self.service.discover_cases(DEV_ROOT)
        sample = result["preview_contexts"]["empty-comments"]
        self.assertEqual(sample["comments"], [])
        self.assertIn("channelThumbnailUrl",
                      sample["video"]["snippet"])

    def test_missing_root_returns_detector_error_without_contexts(self):
        result = self.service.discover_cases(DEV_ROOT / "does-not-exist")
        self.assertEqual(result["valid_cases"], [])
        self.assertEqual(result["preview_contexts"], {})
        self.assertEqual(len(result["errors"]), 1)


if __name__ == "__main__":
    unittest.main()
