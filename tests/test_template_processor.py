"""Tests for GUI-independent template rendering and preview processing."""
import tempfile
import unittest
from pathlib import Path

from template_processor import (
    apply_display_options,
    build_preview_html,
    render_template,
)


class TemplateProcessorTests(unittest.TestCase):
    def setUp(self):
        self.context = {
            "video": {"snippet": {"title": "Sample title"}},
            "comments": [{"textDisplay": "Sample comment"}],
            "channel_data": {},
        }

    def test_render_template_supports_jinja_variables_conditions_and_loops(self):
        template = (
            "{% if video %}<h1>{{ video.snippet.title }}</h1>{% endif %}"
            "{% for comment in comments %}<p>{{ comment.textDisplay }}</p>{% endfor %}"
        )
        rendered = render_template(template, self.context)
        self.assertEqual(
            rendered,
            "<h1>Sample title</h1><p>Sample comment</p>",
        )

    def test_render_template_supports_file_includes(self):
        with tempfile.TemporaryDirectory() as temporary_root:
            include_path = Path(temporary_root) / "fragment.html"
            include_path.write_text("<strong>Included fragment</strong>", encoding="utf-8")
            rendered = render_template(
                '<main>{% include "fragment.html" %}</main>',
                self.context,
                template_root=temporary_root,
            )

        self.assertEqual(
            rendered,
            "<main><strong>Included fragment</strong></main>",
        )

    def test_render_template_provides_static_url_helper(self):
        rendered = render_template(
            '<link href="{{ static_url("css/style.css") }}">',
            self.context,
        )
        self.assertEqual(rendered, '<link href="static/css/style.css">')

    def test_existing_marker_processing_removes_percent_block_when_off(self):
        result = apply_display_options(
            "before %hidden% after",
            {"channel_icon": False},
        )
        self.assertEqual(result, "before  after")

    def test_existing_marker_processing_removes_percent_characters_when_on(self):
        result = apply_display_options(
            "before %visible% after",
            {"channel_icon": True},
        )
        self.assertEqual(result, "before visible after")

    def test_preview_html_removes_footer(self):
        result = build_preview_html(
            "<main>{{ video.snippet.title }}</main><footer>copyright</footer>",
            "",
            self.context,
            {"channel_icon": True},
        )
        self.assertEqual(result, "<main>Sample title</main>")

    def test_preview_html_embeds_css_after_jinja_rendering(self):
        result = build_preview_html(
            '<link rel="stylesheet" href="{{ static_url(\'css/style.css\') }}">',
            "body { color: red; }",
            self.context,
            {"channel_icon": True},
        )
        self.assertEqual(result, "<style>body { color: red; }</style>")

    def test_preview_html_replaces_javascript_asset_after_jinja_rendering(self):
        result = build_preview_html(
            '<script src="{{ static_url(\'js/script.js\') }}"></script>',
            "",
            self.context,
            {"channel_icon": True},
        )
        self.assertEqual(result, "<script></script>")


if __name__ == "__main__":
    unittest.main()
