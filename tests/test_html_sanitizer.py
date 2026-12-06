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


def test_rejects_obfuscated_or_unsafe_link_schemes():
    context = {
        "comments": [{
            "textDisplay": (
                '<a href="javascript:alert(1)">plain scheme</a>'
                '<a href="java&#x09;script:alert(2)">tab obfuscation</a>'
                '<a href="java&#x0a;script:alert(3)">newline obfuscation</a>'
                '<a href="java&#x200b;script:alert(4)">zero-width obfuscation</a>'
                '<a href="\\\\\\\\evil.example/path">backslash URL</a>'
                '<a href="https://example.com/path">safe absolute</a>'
                '<a href="/relative/path">safe relative</a>'
                '<a href="mailto:user@example.com">safe mailto</a>'
            )
        }]
    }

    result = sanitize_preview_context(context)
    html = result["comments"][0]["textDisplay"]

    assert 'href="javascript:' not in html
    assert "tab obfuscation</a>" in html
    assert "newline obfuscation</a>" in html
    assert "zero-width obfuscation</a>" in html
    assert "backslash URL</a>" in html
    assert 'href="https://example.com/path"' in html
    assert 'href="/relative/path"' in html
    assert 'href="mailto:user@example.com"' in html


def test_image_urls_are_limited_to_trusted_https_hosts():
    context = {
        "video": {"snippet": {
            "channelThumbnailUrl": "https://yt3.ggpht.com/channel.png",
            "thumbnails": {
                "high": {"url": "https://i.ytimg.com/vi/example/hqdefault.jpg"},
                "dummy": {"url": "https://placehold.co/40x40/avatar.png"},
                "untrusted": {"url": "https://example.com/image.png"},
                "localhost": {"url": "http://localhost/avatar.png"},
                "loopback": {"url": "http://127.0.0.1:8080/image.png"},
                "private": {"url": "https://192.168.1.20/image.png"},
                "link_local": {"url": "https://169.254.169.254/latest/meta-data"},
                "ipv6_loopback": {"url": "https://[::1]/image.png"},
                "nonstandard_port": {"url": "https://i.ytimg.com:8443/image.png"},
            },
        }},
        "comments": [{
            "authorProfileImageUrl": "https://lh3.googleusercontent.com/avatar.png",
            "replies": [],
        }],
    }

    result = sanitize_preview_context(context)
    snippet = result["video"]["snippet"]
    thumbnails = snippet["thumbnails"]
    assert snippet["channelThumbnailUrl"] == "https://yt3.ggpht.com/channel.png"
    assert thumbnails["high"]["url"] == "https://i.ytimg.com/vi/example/hqdefault.jpg"
    assert thumbnails["dummy"]["url"] == "https://placehold.co/40x40/avatar.png"
    for name in ("untrusted", "localhost", "loopback", "private", "link_local",
                 "ipv6_loopback", "nonstandard_port"):
        assert thumbnails[name]["url"] == ""
    assert result["comments"][0]["authorProfileImageUrl"] == (
        "https://lh3.googleusercontent.com/avatar.png"
    )
