"""Regression tests for malformed channel thumbnail metadata."""
import json
from pathlib import Path

import pytest

from modules.preview.preview_data import build_preview_context

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / "default"


def load_json(name):
    with (DEFAULT / name).open("r", encoding="utf-8") as stream:
        return json.load(stream)


@pytest.mark.parametrize(
    "thumbnails",
    [
        None,
        "not-a-mapping",
        [],
        {"high": None},
        {"high": []},
        {"high": "not-a-mapping"},
        {"high": {"url": 123}},
        {"high": {"url": ""}},
    ],
)
def test_malformed_thumbnail_metadata_does_not_break_preview(thumbnails):
    video = load_json("dummy-video-info.json")
    comments = load_json("dummy-comments.json")
    channel = load_json("dummy-channel-info.json")
    # The fixture video already contains a bundled fallback URL. Remove it so
    # this test verifies that malformed channel metadata does not add one.
    video["items"][0]["snippet"].pop("channelThumbnailUrl", None)
    channel["items"][0]["snippet"]["thumbnails"] = thumbnails

    context = build_preview_context(video, comments, channel)

    assert "channelThumbnailUrl" not in context["video"]["snippet"]


def test_valid_high_thumbnail_url_is_added_to_preview_context():
    video = load_json("dummy-video-info.json")
    comments = load_json("dummy-comments.json")
    channel = load_json("dummy-channel-info.json")
    channel["items"][0]["snippet"]["thumbnails"] = {
        "high": {"url": "https://example.invalid/channel.png"}
    }

    context = build_preview_context(video, comments, channel)

    assert context["video"]["snippet"]["channelThumbnailUrl"] == (
        "https://example.invalid/channel.png"
    )
