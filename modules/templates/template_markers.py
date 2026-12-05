"""Apply Maker display-item selections to marked HTML template blocks."""
import re


MARKER_KEYS = (
    "CHANNEL_ICON",
    "VIDEO_TITLE",
    "VIDEO_DESCRIPTION",
    "VIDEO_THUMBNAIL",
    "VIDEO_META",
    "COMMENT_AUTHOR",
    "COMMENT_TEXT",
    "COMMENT_META",
    "REPLY_AUTHOR",
    "REPLY_TEXT",
    "REPLY_META",
)


def apply_display_item_markers(html_content, enabled_items):
    """Keep enabled blocks and remove their markers; remove disabled blocks."""
    if not isinstance(html_content, str):
        raise ValueError("HTML内容は文字列で指定してください。")
    if not isinstance(enabled_items, dict):
        raise ValueError("表示項目設定は辞書で指定してください。")

    processed = html_content
    for key in MARKER_KEYS:
        start = "<!-- {}_START -->".format(key)
        end = "<!-- {}_END -->".format(key)
        pattern = re.compile(re.escape(start) + r"(.*?)" + re.escape(end), re.DOTALL)
        if enabled_items.get(key, True):
            processed = pattern.sub(lambda match: match.group(1), processed)
        else:
            processed = pattern.sub("", processed)
    return processed
