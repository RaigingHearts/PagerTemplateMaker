"""Regression checks for the template maker's bundled preview samples."""
import ast
import json
import re
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
MAKER = ROOT
DEFAULT = MAKER / "default"


def read_json(name):
    with (DEFAULT / name).open("r", encoding="utf-8") as stream:
        return json.load(stream)


class PreviewSampleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.video = read_json("dummy-video-info.json")
        cls.comments = read_json("dummy-comments.json")
        cls.channel = read_json("dummy-channel-info.json")

    def test_video_channel_and_comment_ids_are_consistent(self):
        video_item = self.video["items"][0]
        channel_item = self.channel["items"][0]
        video_id = video_item["id"]
        channel_id = channel_item["id"]
        self.assertEqual(video_item["snippet"]["channelId"], channel_id)
        self.assertTrue(self.comments)
        for response in self.comments:
            for thread in response["items"]:
                snippet = thread["snippet"]
                self.assertEqual(snippet["videoId"], video_id)
                self.assertEqual(snippet["channelId"], channel_id)
                parent_id = snippet["topLevelComment"]["id"]
                for reply in thread.get("replies", {}).get("comments", []):
                    self.assertEqual(reply["snippet"]["videoId"], video_id)
                    self.assertEqual(reply["snippet"]["channelId"], channel_id)
                    self.assertEqual(reply["snippet"]["parentId"], parent_id)

    def test_normal_preview_loads_only_bundled_dummy_files(self):
        service_source = (MAKER / "bundled_preview_service.py").read_text(encoding="utf-8")
        service_module = ast.parse(service_source)
        assignment = next(node for node in service_module.body
                         if isinstance(node, ast.Assign)
                         and any(isinstance(target, ast.Name)
                                 and target.id == "DEFAULT_RAW_FILES"
                                 for target in node.targets))
        raw_files = ast.literal_eval(assignment.value)
        self.assertEqual(
            raw_files,
            {
                "video": "dummy-video-info.json",
                "comments": "dummy-comments.json",
                "channel": "dummy-channel-info.json",
            },
        )

        service_class = next(node for node in service_module.body
                            if isinstance(node, ast.ClassDef)
                            and node.name == "BundledPreviewService")
        method = next(node for node in service_class.body
                      if isinstance(node, ast.FunctionDef)
                      and node.name == "load_default_context")
        method_source = ast.get_source_segment(service_source, method)
        self.assertIn("build_preview_context", service_source)
        self.assertIn("DEFAULT_RAW_FILES", method_source)

        main_source = (MAKER / "main.py").read_text(encoding="utf-8")
        main_module = ast.parse(main_source)
        maker_class = next(node for node in main_module.body
                           if isinstance(node, ast.ClassDef)
                           and node.name == "TemplateDesignerApp")
        main_method = next(node for node in maker_class.body
                           if isinstance(node, ast.FunctionDef)
                           and node.name == "_get_dummy_data")
        main_method_source = ast.get_source_segment(main_source, main_method)
        self.assertIn("self.preview_service.load_default_context()", main_method_source)
        self.assertNotIn("dummy-video-info.json", main_method_source)
        self.assertNotIn("dummy-comments.json", main_method_source)
        self.assertNotIn("dummy-channel-info.json", main_method_source)



if __name__ == "__main__":
    unittest.main()
