"""Sanitize externally supplied comment HTML before trusted preview rendering."""

from urllib.parse import urlsplit

import bleach
from markupsafe import Markup, escape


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


def _safe_image_url(value):
    """Allow only absolute HTTP(S) URLs in image sources from RAW data."""
    if not isinstance(value, str):
        return value
    normalized = value.strip()
    try:
        parsed = urlsplit(normalized)
    except ValueError:
        return ""
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        return ""
    return normalized


def sanitize_preview_context(context):
    """Sanitize external display fields before marking limited HTML as safe."""
    if not isinstance(context, dict):
        return context
    video = context.get("video")
    snippet = video.get("snippet") if isinstance(video, dict) else None
    if isinstance(snippet, dict):
        description = snippet.get("description")
        if isinstance(description, str):
            escaped_description = escape(description).replace("\n", Markup("<br>"))
            snippet["description"] = Markup(escaped_description)
        if "channelThumbnailUrl" in snippet:
            snippet["channelThumbnailUrl"] = _safe_image_url(
                snippet["channelThumbnailUrl"]
            )
        thumbnails = snippet.get("thumbnails")
        if isinstance(thumbnails, dict):
            for thumbnail in thumbnails.values():
                if isinstance(thumbnail, dict) and "url" in thumbnail:
                    thumbnail["url"] = _safe_image_url(thumbnail["url"])
    comments = context.get("comments")
    if not isinstance(comments, list):
        return context
    for comment in comments:
        if not isinstance(comment, dict):
            continue
        if "textDisplay" in comment:
            comment["textDisplay"] = _safe_comment_html(comment["textDisplay"])
        if "authorProfileImageUrl" in comment:
            comment["authorProfileImageUrl"] = _safe_image_url(
                comment["authorProfileImageUrl"]
            )
        replies = comment.get("replies")
        if not isinstance(replies, list):
            continue
        for reply in replies:
            if isinstance(reply, dict):
                if "textDisplay" in reply:
                    reply["textDisplay"] = _safe_comment_html(reply["textDisplay"])
                if "authorProfileImageUrl" in reply:
                    reply["authorProfileImageUrl"] = _safe_image_url(
                        reply["authorProfileImageUrl"]
                    )
    return context
