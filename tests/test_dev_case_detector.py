"""Tests for developer RAW case discovery and validation."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest import mock

from modules.preview import dev_case_detector
from modules.foundation import legacy_backends
from modules.preview.dev_case_detector import detect_dev_cases

ROOT = Path(__file__).resolve().parents[1]
DEV = ROOT / "dev"
REQUIRED = ("dummy-video-info.json", "dummy-channel-info.json", "dummy-comments.json")


class DevCaseDetectorTests(unittest.TestCase):
    def test_falsey_file_adapter_is_used(self):
        class RecordingBackend(legacy_backends.StandardFileIOBackend):
            def __init__(self):
                self.calls = []

            def list_directory(self, path):
                self.calls.append("list_directory")
                return super().list_directory(path)

            def read_json(self, path):
                self.calls.append("read_json")
                return super().read_json(path)

        class FalseyFileIOAdapter(dev_case_detector.FileIOAdapter):
            def __bool__(self):
                return False

        backend = RecordingBackend()
        adapter = FalseyFileIOAdapter(backend)
        result = detect_dev_cases(DEV, file_io=adapter)

        self.assertEqual(result["errors"], [])
        self.assertTrue(result["valid_cases"])
        self.assertIn("list_directory", backend.calls)
        self.assertIn("read_json", backend.calls)

    def test_falsey_json_loader_is_used(self):
        class FalseyJsonLoader:
            def __init__(self):
                self.calls = 0

            def __bool__(self):
                return False

            def __call__(self, path):
                self.calls += 1
                with Path(path).open("r", encoding="utf-8") as stream:
                    return json.load(stream)

        loader = FalseyJsonLoader()
        result = detect_dev_cases(DEV, json_loader=loader)

        self.assertEqual(result["errors"], [])
        self.assertTrue(result["valid_cases"])
        self.assertGreater(loader.calls, 0)

    def test_discovers_all_existing_valid_cases(self):
        result = detect_dev_cases(DEV)
        self.assertEqual(
            [path.name for path in result["valid_cases"]],
            ["empty-comments", "long-comment", "multiple-replies", "special-characters"],
        )
        self.assertEqual(result["invalid_cases"], [])
        self.assertEqual(result["errors"], [])

    def test_empty_comment_items_are_valid(self):
        result = detect_dev_cases(DEV)
        empty_case = next(path for path in result["valid_cases"]
                          if path.name == "empty-comments")
        with (empty_case / "dummy-comments.json").open("r", encoding="utf-8") as stream:
            comments = json.load(stream)
        self.assertTrue(comments)
        self.assertEqual(comments[0]["items"], [])

    def test_missing_dev_root_is_reported(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            result = detect_dev_cases(Path(temp_dir) / "missing")
        self.assertEqual(result["valid_cases"], [])
        self.assertEqual(result["invalid_cases"], [])
        self.assertEqual(len(result["errors"]), 1)

    def test_empty_dev_root_returns_no_cases(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            result = detect_dev_cases(temp_dir)
        self.assertEqual(result["valid_cases"], [])
        self.assertEqual(result["invalid_cases"], [])
        self.assertEqual(result["errors"], [])

    def test_real_data_directory_is_excluded(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            (Path(temp_dir) / "real-data").mkdir()
            result = detect_dev_cases(temp_dir)
        self.assertEqual(result["valid_cases"], [])
        self.assertEqual(result["invalid_cases"], [])

    def test_real_data_directory_exclusion_is_case_insensitive(self):
        for name in ("REAL-DATA", "Real-Data"):
            with tempfile.TemporaryDirectory() as temp_dir:
                (Path(temp_dir) / name).mkdir()
                result = detect_dev_cases(temp_dir)
            self.assertEqual(result["valid_cases"], [])
            self.assertEqual(result["invalid_cases"], [])

    def test_link_or_reparse_dev_root_is_rejected_before_directory_check(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            with mock.patch.object(
                dev_case_detector, "_is_link_or_reparse_point", return_value=True
            ):
                with mock.patch.object(
                    dev_case_detector.FileIOAdapter, "is_dir",
                    side_effect=AssertionError("linked root must not be traversed"),
                ):
                    result = detect_dev_cases(root)
        self.assertEqual(result["valid_cases"], [])
        self.assertEqual(result["invalid_cases"], [])
        self.assertIn("dev root is a link or reparse point", result["errors"][0])

    def test_uninspectable_dev_root_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            with mock.patch.object(
                dev_case_detector.FileIOAdapter, "is_link_or_reparse_point",
                side_effect=OSError("metadata denied"),
            ):
                result = detect_dev_cases(root)
        self.assertEqual(result["valid_cases"], [])
        self.assertEqual(result["invalid_cases"], [])
        self.assertIn("dev root is a link or reparse point", result["errors"][0])

    def test_required_json_links_are_rejected_before_reading(self):
        for linked_name in REQUIRED:
            with self.subTest(filename=linked_name):
                with tempfile.TemporaryDirectory() as temp_dir:
                    case = self._copy_case("empty-comments", Path(temp_dir))
                    loaded = []
                    def loader(path):
                        loaded.append(Path(path).name)
                        return json.loads(Path(path).read_text(encoding="utf-8"))
                    original = dev_case_detector._is_link_or_reparse_point
                    def inspect(path, file_io=None):
                        if Path(path).name == linked_name:
                            return True
                        return original(path, file_io)
                    with mock.patch.object(
                        dev_case_detector, "_is_link_or_reparse_point", side_effect=inspect
                    ):
                        result = detect_dev_cases(temp_dir, json_loader=loader)
                self.assertEqual(result["valid_cases"], [])
                self.assertEqual(len(result["invalid_cases"]), 1)
                self.assertIn("required file is a link or reparse point",
                              result["invalid_cases"][0]["errors"][0])
                self.assertNotIn(linked_name, loaded)

    def test_uninspectable_required_json_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            self._copy_case("empty-comments", Path(temp_dir))
            original = legacy_backends.StandardFileIOBackend.is_link_or_reparse_point
            def inspect(backend, path):
                if Path(path).name == dev_case_detector.VIDEO_FILE:
                    raise OSError("metadata denied")
                return original(backend, path)
            with mock.patch.object(
                legacy_backends.StandardFileIOBackend,
                "is_link_or_reparse_point", new=inspect,
            ):
                result = detect_dev_cases(temp_dir)
        self.assertEqual(result["valid_cases"], [])
        self.assertEqual(len(result["invalid_cases"]), 1)
        self.assertIn("required file is a link or reparse point",
                      result["invalid_cases"][0]["errors"][0])

    def test_link_or_reparse_case_directory_is_excluded(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            alias = Path(temp_dir) / "alias-case"
            alias.mkdir()
            with mock.patch.object(
                dev_case_detector, "_is_link_or_reparse_point",
                side_effect=lambda path, file_io=None: Path(path).name == "alias-case",
            ):
                result = detect_dev_cases(temp_dir)
        self.assertEqual(result["valid_cases"], [])
        self.assertEqual(result["invalid_cases"], [])

    def test_reparse_point_attribute_is_excluded(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            case = Path(temp_dir) / "junction-case"
            case.mkdir()
            fake_stat = type("Stat", (), {
                "st_file_attributes": dev_case_detector.FILE_ATTRIBUTE_REPARSE_POINT
            })()
            with mock.patch.object(legacy_backends.os.path, "islink", return_value=False):
                with mock.patch.object(legacy_backends.os, "lstat", return_value=fake_stat):
                    self.assertTrue(dev_case_detector._is_link_or_reparse_point(case))

    def test_uninspectable_case_directory_is_excluded(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            case = Path(temp_dir) / "unknown-case"
            case.mkdir()
            with mock.patch.object(legacy_backends.os.path, "islink", return_value=False):
                with mock.patch.object(legacy_backends.os, "lstat", side_effect=OSError("denied")):
                    self.assertTrue(dev_case_detector._is_link_or_reparse_point(case))

    def test_nested_directories_are_not_recursively_discovered(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            nested = Path(temp_dir) / "outer" / "inner"
            nested.mkdir(parents=True)
            result = detect_dev_cases(temp_dir)
        self.assertEqual(result["invalid_cases"][0]["name"], "outer")
        self.assertEqual(len(result["invalid_cases"]), 1)

    def test_missing_required_file_is_invalid(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            case = Path(temp_dir) / "missing-file"
            case.mkdir()
            result = detect_dev_cases(temp_dir)
        self.assertIn("required file is missing", result["invalid_cases"][0]["errors"][0])

    def test_invalid_json_is_reported_without_stopping_scan(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            case = Path(temp_dir) / "broken-json"
            case.mkdir()
            for name in REQUIRED:
                (case / name).write_text("{broken", encoding="utf-8")
            result = detect_dev_cases(temp_dir)
        self.assertEqual(len(result["invalid_cases"]), 1)
        self.assertIn("JSON could not be read", result["invalid_cases"][0]["errors"][0])

    def test_wrong_top_level_structure_is_invalid(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            case = Path(temp_dir) / "wrong-shape"
            case.mkdir()
            for name in REQUIRED:
                (case / name).write_text("[]", encoding="utf-8")
            result = detect_dev_cases(temp_dir)
        self.assertIn("video JSON top level must be an object",
                      result["invalid_cases"][0]["errors"][0])

    def test_video_channel_id_mismatch_is_invalid(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            case = self._copy_case("empty-comments", Path(temp_dir))
            path = case / "dummy-channel-info.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            data["items"][0]["id"] = "different-channel"
            path.write_text(json.dumps(data), encoding="utf-8")
            result = detect_dev_cases(temp_dir)
        self.assertIn("does not match channel items[0].id",
                      result["invalid_cases"][0]["errors"][0])

    def test_comment_video_id_mismatch_is_invalid(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            case = self._copy_case("multiple-replies", Path(temp_dir))
            path = case / "dummy-comments.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            data[0]["items"][0]["snippet"]["videoId"] = "different-video"
            path.write_text(json.dumps(data), encoding="utf-8")
            result = detect_dev_cases(temp_dir)
        self.assertIn("does not match the video ID",
                      result["invalid_cases"][0]["errors"][0])

    def test_reply_parent_id_mismatch_is_invalid(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            case = self._copy_case("multiple-replies", Path(temp_dir))
            path = case / "dummy-comments.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            thread = data[0]["items"][0]
            reply = {
                "id": "reply-1",
                "snippet": {
                    "videoId": thread["snippet"]["videoId"],
                    "channelId": thread["snippet"]["channelId"],
                    "parentId": "wrong-parent",
                    "authorDisplayName": "reply author",
                    "textDisplay": "reply text",
                    "publishedAt": "now",
                    "likeCount": 0,
                },
            }
            thread["replies"] = {"comments": [reply]}
            path.write_text(json.dumps(data), encoding="utf-8")
            result = detect_dev_cases(temp_dir)
        self.assertIn("parentId does not match",
                      result["invalid_cases"][0]["errors"][0])

    def test_empty_display_strings_are_valid(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            case = self._copy_case("long-comment", Path(temp_dir))
            video_path = case / "dummy-video-info.json"
            video = json.loads(video_path.read_text(encoding="utf-8"))
            video["items"][0]["snippet"]["description"] = ""
            video_path.write_text(json.dumps(video), encoding="utf-8")
            comments_path = case / "dummy-comments.json"
            comments = json.loads(comments_path.read_text(encoding="utf-8"))
            comments[0]["items"][0]["snippet"]["topLevelComment"]["snippet"]["textDisplay"] = ""
            comments_path.write_text(json.dumps(comments), encoding="utf-8")
            result = detect_dev_cases(temp_dir)
        self.assertEqual([path.name for path in result["valid_cases"]], ["long-comment"])
        self.assertEqual(result["invalid_cases"], [])

    def test_boolean_like_count_is_invalid(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            case = self._copy_case("long-comment", Path(temp_dir))
            path = case / "dummy-comments.json"
            comments = json.loads(path.read_text(encoding="utf-8"))
            comments[0]["items"][0]["snippet"]["topLevelComment"]["snippet"]["likeCount"] = True
            path.write_text(json.dumps(comments), encoding="utf-8")
            result = detect_dev_cases(temp_dir)
        self.assertIn("likeCount must be an integer",
                      result["invalid_cases"][0]["errors"][0])

    def test_one_invalid_case_does_not_hide_other_cases(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            base = Path(temp_dir)
            good = self._copy_case("empty-comments", base)
            bad = base / "bad-case"
            shutil.copytree(good, bad)
            (bad / "dummy-video-info.json").write_text("{broken", encoding="utf-8")
            result = detect_dev_cases(base)
        self.assertEqual([path.name for path in result["valid_cases"]], ["empty-comments"])
        self.assertEqual([item["name"] for item in result["invalid_cases"]], ["bad-case"])

    def test_non_directory_entries_are_ignored(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            (Path(temp_dir) / "README.txt").write_text("not a case", encoding="utf-8")
            result = detect_dev_cases(temp_dir)
        self.assertEqual(result["valid_cases"], [])
        self.assertEqual(result["invalid_cases"], [])

    def test_include_data_returns_validated_payload_and_is_opt_in(self):
        default_result = detect_dev_cases(DEV)
        self.assertNotIn("case_data", default_result)

        result = detect_dev_cases(DEV, include_data=True)
        self.assertEqual(
            set(result["case_data"]),
            {"empty-comments", "long-comment", "multiple-replies", "special-characters"},
        )
        payload = result["case_data"]["empty-comments"]
        self.assertEqual(set(payload), {"video", "channel", "comments"})
        self.assertEqual(payload["comments"][0]["items"], [])

    def _copy_case(self, name, destination):
        target = destination / name
        shutil.copytree(DEV / name, target)
        return target


if __name__ == "__main__":
    unittest.main()
