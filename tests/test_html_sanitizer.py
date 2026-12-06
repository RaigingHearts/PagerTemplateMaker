"""Unit tests for the RAW comment HTML sanitizer."""

from markupsafe import Markup

from modules.preview.html_sanitizer import sanitize_preview_context


def test_sanitizes_comment_and_reply_markup_with_a_small_allowlist():
    context = {
        "comments": [{
            "textDisplay": (
                '<script>alert(1)</script><b>bold</b>'
                '<img src="x" onerror="alert(2)">'
                '<a href="javascript:alert(3)">unsafe</a>'
                '<a href="https://example.com" onclick="alert(4)">safe link</a>'
            ),
            "replies": [{
                "textDisplay": '<svg onload="alert(5)">reply</svg><em>italic</em>'
            }],
        }]
    }

    result = sanitize_preview_context(context)
    comment_text = result["comments"][0]["textDisplay"]
    reply_text = result["comments"][0]["replies"][0]["textDisplay"]

    assert isinstance(comment_text, Markup)
    assert "<script>" not in comment_text
    assert "onerror=" not in comment_text
    assert "onclick=" not in comment_text
    assert 'href="javascript:' not in comment_text
    assert "<b>bold</b>" in comment_text
    assert 'href="https://example.com"' in comment_text
    assert "<svg" not in reply_text
    assert "onload=" not in reply_text
    assert "<em>italic</em>" in reply_text


def test_sanitizer_leaves_non_string_values_for_jinja_autoescaping():
    context = {"comments": [{"textDisplay": {"unexpected": "value"}}]}
    result = sanitize_preview_context(context)
    assert result["comments"][0]["textDisplay"] == {"unexpected": "value"}
