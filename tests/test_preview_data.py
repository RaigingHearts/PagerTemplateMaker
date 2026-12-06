"""Tests for GUI-independent preview-data generation and RAW case handoff."""
import json
from pathlib import Path
import unittest

from modules.preview.dev_case_detector import detect_dev_cases
from modules.preview.preview_data import build_preview_context, load_preview_case

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / "default"
DEV = ROOT / "dev"


def read_json(path):
    with path.open("r", encoding="utf-8") as stream:
        return json.load(stream)


class PreviewDataTests(unittest.TestCase):
    def test_default_raw_values_build_context(self):
        context = build_preview_context(
            read_json(DEFAULT / "dummy-video-info.json"),
            read_json(DEFAULT / "dummy-comments.json"),
            read_json(DEFAULT / "dummy-channel-info.json"),
        )
        self.assertIn("video", context)
        self.assertIn("comments", context)
        self.assertIn("channel_data", context)
        self.assertIsInstance(context["comments"], list)

    def test_developer_case_data_is_passed_without_second_file_read(self):
        detected = detect_dev_cases(DEV, include_data=True)
        self.assertEqual(len(detected["valid_cases"]), 4)
        case_data = detected["case_data"]["empty-comments"]
        context = load_preview_case(case_data)
        self.assertEqual(context["comments"], [])

    def test_long_comment_case_transforms_parent_and_replies(self):
        detected = detect_dev_cases(DEV, include_data=True)
        context = load_preview_case(detected["case_data"]["multiple-replies"])
        self.assertTrue(context["comments"])
        self.assertIn("replies", context["comments"][0])
        self.assertIsInstance(context["comments"][0]["replies"], list)

    def test_invalid_case_payload_is_rejected(self):
        with self.assertRaises(ValueError):
            load_preview_case({"video": {}, "channel": {}})

    def test_video_description_must_be_a_string_when_present(self):
        video = read_json(DEFAULT / "dummy-video-info.json")
        video["items"][0]["snippet"]["description"] = None
        with self.assertRaisesRegex(ValueError, "description"):
            build_preview_context(
                video,
                read_json(DEFAULT / "dummy-comments.json"),
                read_json(DEFAULT / "dummy-channel-info.json"),
            )

    def test_comment_transformation_preserves_empty_page(self):
        self.assertEqual(build_preview_context(
            read_json(DEFAULT / "dummy-video-info.json"),
            [{"items": []}],
            read_json(DEFAULT / "dummy-channel-info.json"),
        )["comments"], [])


if __name__ == "__main__":
    unittest.main()
