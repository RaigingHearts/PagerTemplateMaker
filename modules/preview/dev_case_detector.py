"""Discover and validate developer-only RAW preview cases.

This module deliberately has no GUI or application-framework dependencies.
"""
import json
from pathlib import Path

from modules.foundation.app_adapters import FileIOAdapter
from modules.foundation.legacy_backends import StandardFileIOBackend


VIDEO_FILE = "dummy-video-info.json"
CHANNEL_FILE = "dummy-channel-info.json"
COMMENTS_FILE = "dummy-comments.json"
REQUIRED_FILES = (VIDEO_FILE, CHANNEL_FILE, COMMENTS_FILE)
EXCLUDED_CASE_NAMES = frozenset(("real-data",))
FILE_ATTRIBUTE_REPARSE_POINT = 0x400


def _is_link_or_reparse_point(path, file_io=None):
    """Return True for links, junctions, reparse points, or unknown metadata."""
    io = (
        file_io
        if file_io is not None
        else FileIOAdapter(StandardFileIOBackend())
    )
    try:
        return io.is_link_or_reparse_point(path)
    except Exception:
        # Unknown path metadata is unsafe: never follow a path we cannot inspect.
        return True


class _CaseValidationError(Exception):
    """Raised internally when one case does not satisfy the preview contract."""


def _require(condition, message):
    if not condition:
        raise _CaseValidationError(message)


def _required_text(mapping, key, label, allow_empty=False):
    value = mapping.get(key) if isinstance(mapping, dict) else None
    _require(isinstance(value, str),
             "{} is missing or is not a string".format(label))
    if not allow_empty:
        _require(bool(value.strip()),
                 "{} must be a non-empty string".format(label))
    return value


def _validate_video(data):
    _require(isinstance(data, dict), "video JSON top level must be an object")
    items = data.get("items")
    _require(isinstance(items, list) and bool(items),
             "video JSON items must be a non-empty list")
    item = items[0]
    _require(isinstance(item, dict), "video JSON items[0] must be an object")
    video_id = _required_text(item, "id", "video items[0].id")
    snippet = item.get("snippet")
    _require(isinstance(snippet, dict), "video items[0].snippet must be an object")
    channel_id = _required_text(snippet, "channelId", "video snippet.channelId")
    _required_text(snippet, "title", "video snippet.title")
    _required_text(snippet, "description", "video snippet.description", allow_empty=True)
    return video_id, channel_id


def _validate_channel(data, expected_channel_id):
    _require(isinstance(data, dict), "channel JSON top level must be an object")
    items = data.get("items")
    _require(isinstance(items, list) and bool(items),
             "channel JSON items must be a non-empty list")
    item = items[0]
    _require(isinstance(item, dict), "channel JSON items[0] must be an object")
    channel_id = _required_text(item, "id", "channel items[0].id")
    _require(channel_id == expected_channel_id,
             "video snippet.channelId does not match channel items[0].id")
    snippet = item.get("snippet")
    _require(isinstance(snippet, dict), "channel items[0].snippet must be an object")
    _required_text(snippet, "title", "channel snippet.title")


def _validate_comment_record(record, label, expected_video_id,
                             expected_channel_id, expected_parent_id=None):
    _require(isinstance(record, dict), "{} must be an object".format(label))
    comment_id = _required_text(record, "id", "{}.id".format(label))
    snippet = record.get("snippet")
    _require(isinstance(snippet, dict),
             "{}.snippet must be an object".format(label))
    _require(snippet.get("videoId") == expected_video_id,
             "{}.snippet.videoId does not match the video ID".format(label))
    _require(snippet.get("channelId") == expected_channel_id,
             "{}.snippet.channelId does not match the channel ID".format(label))
    _required_text(snippet, "authorDisplayName",
                   "{}.snippet.authorDisplayName".format(label))
    _required_text(snippet, "textDisplay", "{}.snippet.textDisplay".format(label), allow_empty=True)
    _required_text(snippet, "publishedAt", "{}.snippet.publishedAt".format(label))
    _require(isinstance(snippet.get("likeCount"), int) and not isinstance(snippet.get("likeCount"), bool),
             "{}.snippet.likeCount must be an integer".format(label))
    if expected_parent_id is not None:
        _require(snippet.get("parentId") == expected_parent_id,
                 "{}.snippet.parentId does not match its parent comment".format(label))
    return comment_id


def _validate_comments(data, expected_video_id, expected_channel_id):
    _require(isinstance(data, list) and bool(data),
             "comments JSON top level must be a non-empty page list")
    for page_index, page in enumerate(data):
        page_label = "comments page {}".format(page_index)
        _require(isinstance(page, dict), "{} must be an object".format(page_label))
        items = page.get("items")
        _require(isinstance(items, list), "{}.items must be a list".format(page_label))
        # An empty items list is valid: it represents a case with no comments.
        for thread_index, thread in enumerate(items):
            label = "{} item {}".format(page_label, thread_index)
            _require(isinstance(thread, dict), "{} must be an object".format(label))
            thread_snippet = thread.get("snippet")
            _require(isinstance(thread_snippet, dict),
                     "{}.snippet must be an object".format(label))
            _require(thread_snippet.get("videoId") == expected_video_id,
                     "{}.snippet.videoId does not match the video ID".format(label))
            _require(thread_snippet.get("channelId") == expected_channel_id,
                     "{}.snippet.channelId does not match the channel ID".format(label))
            parent = thread_snippet.get("topLevelComment")
            parent_id = _validate_comment_record(
                parent, label + " topLevelComment", expected_video_id,
                expected_channel_id)
            if "replies" in thread:
                replies = thread["replies"]
                _require(isinstance(replies, dict),
                         "{}.replies must be an object".format(label))
                reply_items = replies.get("comments")
                _require(isinstance(reply_items, list),
                         "{}.replies.comments must be a list".format(label))
                for reply_index, reply in enumerate(reply_items):
                    _validate_comment_record(
                        reply, "{} reply {}".format(label, reply_index),
                        expected_video_id, expected_channel_id, parent_id)


def _validate_case(case_dir, json_loader, file_io):
    paths = {name: case_dir / name for name in REQUIRED_FILES}
    for name, path in paths.items():
        # Check existence first so a missing file is reported as missing rather
        # than being mistaken for an uninspectable link (lstat raises ENOENT).
        if not file_io.exists(path):
            raise _CaseValidationError("required file is missing: {}".format(name))
        if _is_link_or_reparse_point(path, file_io):
            raise _CaseValidationError(
                "required file is a link or reparse point, or could not be inspected: {}".format(name)
            )
        if not file_io.is_file(path):
            raise _CaseValidationError("required file is missing: {}".format(name))

    try:
        video_data = json_loader(paths[VIDEO_FILE])
        channel_data = json_loader(paths[CHANNEL_FILE])
        comments_data = json_loader(paths[COMMENTS_FILE])
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as error:
        raise _CaseValidationError("JSON could not be read: {}".format(error))

    video_id, channel_id = _validate_video(video_data)
    _validate_channel(channel_data, channel_id)
    _validate_comments(comments_data, video_id, channel_id)
    return {"video": video_data, "channel": channel_data,
            "comments": comments_data}


def detect_dev_cases(dev_root, json_loader=None, include_data=False, file_io=None):
    """Return valid and invalid direct-child cases under dev_root.

    The result has valid_cases (Path objects), invalid_cases (diagnostic
    dictionaries), and errors (root-level diagnostics). Generic filesystem
    operations and JSON reads use the injected FileIO adapter. The optional
    json_loader remains for compatibility with existing callers and tests.
    """
    root = Path(dev_root)
    io = (
        file_io
        if file_io is not None
        else FileIOAdapter(StandardFileIOBackend())
    )
    loader = json_loader if json_loader is not None else io.read_json
    result = {"valid_cases": [], "invalid_cases": [], "errors": []}
    if include_data:
        result["case_data"] = {}
    if _is_link_or_reparse_point(root, io):
        result["errors"].append(
            "dev root is a link or reparse point, or could not be inspected: {}".format(root)
        )
        return result
    if not io.is_dir(root):
        result["errors"].append("dev root does not exist or is not a directory: {}".format(root))
        return result

    try:
        case_dirs = sorted(
            (root / name for name in io.list_directory(root)
             if not _is_link_or_reparse_point(root / name, io)
             and io.is_dir(root / name)),
            key=lambda entry: entry.name.lower(),
        )
    except OSError as error:
        result["errors"].append("dev root could not be listed: {}".format(error))
        return result

    for case_dir in case_dirs:
        if case_dir.name.casefold() in EXCLUDED_CASE_NAMES:
            continue
        try:
            case_data = _validate_case(case_dir, loader, io)
        except _CaseValidationError as error:
            result["invalid_cases"].append({
                "name": case_dir.name,
                "path": case_dir,
                "errors": [str(error)],
            })
        except Exception as error:
            # A malformed case must not prevent the remaining cases being scanned.
            result["invalid_cases"].append({
                "name": case_dir.name,
                "path": case_dir,
                "errors": ["unexpected validation error: {}".format(error)],
            })
        else:
            result["valid_cases"].append(case_dir)
            if include_data:
                result["case_data"][case_dir.name] = case_data
    return result
