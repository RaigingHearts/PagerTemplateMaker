"""Sanitize externally supplied comment HTML before trusted preview rendering."""

import bleach
from markupsafe import Markup


ALLOWED_TAGS = {
    "a", "b", "strong", "i", "em", "u", "s", "br", "p", "div",
    "span", "ul", "ol", "li", "blockquote",
}
ALLOWED_ATTRIBUTES = {"a": ["href", "title"]}
ALLOWED_PROTOCOLS = {"http", "https", "mailto"}


def _safe_comment_html(value):
    """Return allow-listed comment markup; all other HTML is stripped/escaped."""
    if not isinstance(value, str):
        return value
    cleaned = bleach.clean(
        value,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        protocols=ALLOWED_PROTOCOLS,
        strip=True,
        strip_comments=True,
    )
    return Markup(cleaned)


def sanitize_preview_context(context):
    """Mark only sanitized comment/reply text as safe for Jinja autoescaping."""
    if not isinstance(context, dict):
        return context
    comments = context.get("comments")
    if not isinstance(comments, list):
        return context
    for comment in comments:
        if not isinstance(comment, dict):
            continue
        if "textDisplay" in comment:
            comment["textDisplay"] = _safe_comment_html(comment["textDisplay"])
        replies = comment.get("replies")
        if not isinstance(replies, list):
            continue
        for reply in replies:
            if isinstance(reply, dict) and "textDisplay" in reply:
                reply["textDisplay"] = _safe_comment_html(reply["textDisplay"])
    return context
