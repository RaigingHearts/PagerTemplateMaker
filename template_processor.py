"""GUI-independent HTML template rendering and preview processing.

This module extracts the processing steps currently performed by
TemplateDesignerApp. It preserves the existing marker behavior while fixing
preview asset replacement; defining a new display-toggle marker format is
outside this extraction.
"""
import os
import re

from jinja2 import Environment, FileSystemLoader


DISPLAY_OPTION_KEYS = (
    ("CHANNEL_ICON", "channel_icon"),
    ("VIDEO_TITLE", "video_title"),
    ("VIDEO_DESCRIPTION", "video_description"),
    ("VIDEO_THUMBNAIL", "video_thumbnail"),
    ("VIDEO_META", "video_meta"),
    ("COMMENT_AUTHOR", "comment_author"),
    ("COMMENT_TEXT", "comment_text"),
    ("COMMENT_META", "comment_meta"),
    ("REPLY_AUTHOR", "reply_author"),
    ("REPLY_TEXT", "reply_text"),
    ("REPLY_META", "reply_meta"),
    ("COMMENT_SUBMISSION", None),
)


def render_template(html_template, preview_context, template_root=None):
    """Render an HTML/Jinja2 template using the preview context.

    Only the video and comments values are currently passed to Jinja2, matching
    the existing preview implementation.
    """
    if template_root is None:
        template_root = os.path.dirname(os.path.abspath(__file__))
    environment = Environment(loader=FileSystemLoader(template_root))
    template = environment.from_string(html_template)

    def static_url(path):
        # The preview historically uses this placeholder URL helper.
        return "static/{}".format(path)

    environment.globals["static_url"] = static_url
    return template.render(
        video=preview_context["video"],
        comments=preview_context["comments"],
    )


def apply_display_options(html_string, display_options):
    """Apply the existing percent-marker processing to an HTML string.

    This is not a specification for per-checkbox markers. The current
    implementation uses '%' for every option and is known to be incomplete.
    """
    processed_html = html_string
    for marker_key, option_key in DISPLAY_OPTION_KEYS:
        is_checked = (
            display_options.get(option_key, False)
            if option_key is not None else False
        )
        start_marker = "%"
        end_marker = "%"
        pattern = re.compile(
            "{}(.*?){}".format(re.escape(start_marker), re.escape(end_marker)),
            re.DOTALL,
        )

        if not is_checked:
            processed_html = pattern.sub("", processed_html)
        else:
            processed_html = (
                processed_html.replace(start_marker, "")
                .replace(end_marker, "")
            )
    return processed_html


def build_preview_html(html_template, css_content, preview_context,
                       display_options, template_root=None):
    """Render the template and apply preview-only processing."""
    rendered_html = render_template(
        html_template, preview_context, template_root=template_root
    )
    processed_html = apply_display_options(rendered_html, display_options)

    # Replace the URLs after Jinja2 has expanded static_url().
    processed_html = processed_html.replace(
        '<link rel="stylesheet" href="static/css/style.css">',
        "<style>{}</style>".format(css_content),
    )
    processed_html = processed_html.replace(
        '<script src="static/js/script.js"></script>',
        "<script></script>",
    )

    footer_start = "<footer>"
    footer_end = "</footer>"
    if footer_start in processed_html and footer_end in processed_html:
        start_index = processed_html.find(footer_start)
        end_index = processed_html.find(footer_end, start_index) + len(footer_end)
        processed_html = (
            processed_html[:start_index] + processed_html[end_index:]
        )

    return processed_html
