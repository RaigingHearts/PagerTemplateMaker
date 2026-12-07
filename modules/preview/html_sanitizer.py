"""Sanitize externally supplied comment HTML before trusted preview rendering."""

import unicodedata
from urllib.parse import urlsplit

import bleach
from markupsafe import Markup, escape


ALLOWED_TAGS = {
    "a", "b", "strong", "i", "em", "u", "s", "br", "p", "div",
    "span", "ul", "ol", "li", "blockquote",
}
ALLOWED_ATTRIBUTES = {"a": ["href", "title"]}
ALLOWED_PROTOCOLS = {"http", "https", "mailto"}
ALLOWED_IMAGE_HOSTS = (
    "i.ytimg.com", "ytimg.com", "ggpht.com", "googleusercontent.com", "placehold.co",
)


def _safe_link_attribute(tag, name, value):
    """Allow only safe anchor attributes and reject obfuscated URL schemes."""
    if tag != "a" or name not in ALLOWED_ATTRIBUTES["a"]:
        return False
    if name != "href":
        return True
    if not isinstance(value, str) or not value:
        return False

    # Browsers may ignore or normalize control/format characters while parsing
    # URLs. Reject them before urlsplit so an obfuscated scheme cannot pass.
    if any(
        character.isspace()
        or unicodedata.category(character) in ("Cc", "Cf", "Cs")
        for character in value
    ):
        return False
    if chr(92) in value:
        return False

    try:
        parsed = urlsplit(value)
    except ValueError:
        return False

    # A colon before the first path/query/fragment separator denotes a scheme.
    # Relative links remain allowed; explicit schemes must be allow-listed.
    if parsed.scheme and parsed.scheme.lower() not in ALLOWED_PROTOCOLS:
        return False
    if parsed.scheme.lower() in ("http", "https") and not parsed.netloc:
        return False
    return True


def _safe_comment_html(value):
    """Return allow-listed comment markup; all other HTML is stripped/escaped."""
    if not isinstance(value, str):
        return value
    cleaned = bleach.clean(
        value,
        tags=ALLOWED_TAGS,
        attributes=_safe_link_attribute,
        protocols=ALLOWED_PROTOCOLS,
        strip=True,
        strip_comments=True,
    )
    return Markup(cleaned)


def _safe_image_url(value):
    """Allow HTTPS images only from known YouTube/dummy-data image hosts."""
    if not isinstance(value, str):
        return value
    normalized = value.strip()
    try:
        parsed = urlsplit(normalized)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError:
        return ""
    if parsed.scheme.lower() != "https" or not hostname or not parsed.netloc:
        return ""
    if parsed.username is not None or parsed.password is not None:
        return ""
    if port not in (None, 443):
        return ""
    hostname = hostname.rstrip(".").lower()
    if not any(
        hostname == allowed or hostname.endswith("." + allowed)
        for allowed in ALLOWED_IMAGE_HOSTS
    ):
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
