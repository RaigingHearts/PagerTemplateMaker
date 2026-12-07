import os
import unittest

from modules.templates.template_markers import MARKER_KEYS, apply_display_item_markers


class DisplayItemMarkerTests(unittest.TestCase):
    def test_enabled_block_is_kept_without_marker_comments(self):
        source = "before<!-- VIDEO_TITLE_START --><h2>title</h2><!-- VIDEO_TITLE_END -->after"
        self.assertEqual(
            apply_display_item_markers(source, {"VIDEO_TITLE": True}),
            "before<h2>title</h2>after",
        )

    def test_disabled_block_is_removed(self):
        source = "before<!-- VIDEO_TITLE_START --><h2>title</h2><!-- VIDEO_TITLE_END -->after"
        self.assertEqual(
            apply_display_item_markers(source, {"VIDEO_TITLE": False}),
            "beforeafter",
        )

    def test_each_display_item_is_processed_independently(self):
        source = (
            "<!-- VIDEO_TITLE_START -->title<!-- VIDEO_TITLE_END -->"
            "<!-- COMMENT_TEXT_START -->comment<!-- COMMENT_TEXT_END -->"
        )
        result = apply_display_item_markers(
            source, {"VIDEO_TITLE": True, "COMMENT_TEXT": False}
        )
        self.assertEqual(result, "title")

    def test_all_occurrences_of_same_marker_are_processed(self):
        source = (
            "<!-- COMMENT_META_START -->parent<!-- COMMENT_META_END -->"
            "<!-- COMMENT_META_START -->reply<!-- COMMENT_META_END -->"
        )
        self.assertEqual(
            apply_display_item_markers(source, {"COMMENT_META": False}), ""
        )

    def test_unmarked_html_is_unchanged(self):
        source = "<p>ordinary template</p>"
        self.assertEqual(
            apply_display_item_markers(source, {key: False for key in MARKER_KEYS}),
            source,
        )

    def test_invalid_arguments_are_rejected(self):
        with self.assertRaises(ValueError):
            apply_display_item_markers(None, {})
        with self.assertRaises(ValueError):
            apply_display_item_markers("html", None)


    def test_default_template_has_balanced_markers_for_every_item(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        template_path = os.path.join(root, "default", "pager-template.html")
        with open(template_path, "r", encoding="utf-8") as stream:
            template = stream.read()
        for key in MARKER_KEYS:
            with self.subTest(key=key):
                start = "<!-- {}_START -->".format(key)
                end = "<!-- {}_END -->".format(key)
                self.assertGreater(template.count(start), 0)
                self.assertEqual(template.count(start), template.count(end))


if __name__ == "__main__":
    unittest.main()
