"""Tests for the injected developer RAW preview service."""
import json
from pathlib import Path
import shutil
import tempfile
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

    def test_malformed_optional_thumbnail_does_not_stop_other_cases(self):
        with tempfile.TemporaryDirectory() as temporary_root:
            root = Path(temporary_root)
            malformed_case = root / "malformed-thumbnail"
            valid_case = root / "valid-thumbnail"
            shutil.copytree(DEV_ROOT / "empty-comments", malformed_case)
            shutil.copytree(DEV_ROOT / "empty-comments", valid_case)

            for case_dir in (malformed_case, valid_case):
                video_path = case_dir / "dummy-video-info.json"
                with video_path.open("r", encoding="utf-8") as stream:
                    video_data = json.load(stream)
                video_data["items"][0]["snippet"].pop("channelThumbnailUrl", None)
                with video_path.open("w", encoding="utf-8") as stream:
                    json.dump(video_data, stream)

            channel_path = malformed_case / "dummy-channel-info.json"
            with channel_path.open("r", encoding="utf-8") as stream:
                channel_data = json.load(stream)
            channel_data["items"][0]["snippet"]["thumbnails"]["high"] = "invalid-value"
            with channel_path.open("w", encoding="utf-8") as stream:
                json.dump(channel_data, stream)

            result = self.service.discover_cases(root)

        self.assertEqual(result["errors"], [])
        self.assertEqual(result["invalid_cases"], [])
        self.assertEqual({path.name for path in result["valid_cases"]},
                         {"malformed-thumbnail", "valid-thumbnail"})
        self.assertIn("malformed-thumbnail", result["preview_contexts"])
        self.assertIn("valid-thumbnail", result["preview_contexts"])
        malformed_video = result["preview_contexts"]["malformed-thumbnail"]["video"]
        valid_video = result["preview_contexts"]["valid-thumbnail"]["video"]
        self.assertNotIn("channelThumbnailUrl", malformed_video["snippet"])
        self.assertEqual(
            valid_video["snippet"]["channelThumbnailUrl"],
            "default/channel_icon_800x800.png",
        )

    def test_missing_root_returns_detector_error_without_contexts(self):
        result = self.service.discover_cases(DEV_ROOT / "does-not-exist")
        self.assertEqual(result["valid_cases"], [])
        self.assertEqual(result["preview_contexts"], {})
        self.assertEqual(len(result["errors"]), 1)


if __name__ == "__main__":
    unittest.main()
