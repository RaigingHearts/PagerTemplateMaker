"""Tests for local real-data RAW discovery, validation, and preview conversion."""
import json
import pytest
from modules.foundation.app_adapters import FileIOAdapter
from modules.foundation.legacy_backends import StandardFileIOBackend
from modules.preview.real_data_preview import discover_real_data_sets, load_real_data_preview


def comment(cid, channel, video=None, parent=None):
    snippet = {"channelId": channel, "authorDisplayName": "author",
               "textDisplay": cid, "publishedAt": "2026-01-01T00:00:00Z",
               "likeCount": 0}
    if video is not None:
        snippet["videoId"] = video
    if parent is not None:
        snippet["parentId"] = parent
    return {"id": cid, "snippet": snippet}


def make_dataset(root, pages=None, groups=None):
    folder = root / "youtube_data_video_2026-01-01"
    folder.mkdir()
    video, channel = "video", "channel"
    video_data = {"items": [{"id": video, "snippet": {
        "channelId": channel, "title": "Video", "description": "Description"}}]}
    channel_data = {"items": [{"id": channel, "snippet": {
        "title": "Channel", "thumbnails": {}}}]}
    if pages is None:
        pages = [
            {"items": [{"id": "thread-1", "snippet": {
                "videoId": video, "channelId": channel,
                "topLevelComment": comment("thread-1", channel, video=video)}}]},
            {"items": [{"id": "thread-2", "snippet": {
                "videoId": video, "channelId": channel,
                "topLevelComment": comment("thread-2", channel, video=video)}}]},
        ]
    if groups is None:
        groups = [{"parent_id": "thread-2", "raw_responses": [{
            "items": [comment("reply-1", channel, parent="thread-2")]}]}]
    payloads = {"video_info_raw_video.json": video_data,
                "channel_info_raw_channel.json": channel_data,
                "comments_raw_video.json": pages,
                "comment_replies_raw_video.json": groups}
    for name, payload in payloads.items():
        (folder / name).write_text(json.dumps(payload), encoding="utf-8")
    return folder


def io():
    return FileIOAdapter(StandardFileIOBackend())


def test_discovers_direct_child_directories_only(tmp_path):
    root = tmp_path / "real-data"
    root.mkdir()
    (root / "dataset-a").mkdir()
    (root / "notes.txt").write_text("not a dataset", encoding="utf-8")
    outer = root / "outer"
    outer.mkdir()
    (outer / "nested").mkdir()
    result = discover_real_data_sets(str(root), io())
    assert [item["name"] for item in result["datasets"]] == ["dataset-a", "outer"]
    assert result["errors"] == []


def test_loads_all_pages_and_joins_split_replies(tmp_path):
    folder = make_dataset(tmp_path)
    context = load_real_data_preview(str(folder), io())
    assert [item["id"] for item in context["comments"]] == ["thread-1", "thread-2"]
    assert context["comments"][0]["replies"] == []
    assert [item["id"] for item in context["comments"][1]["replies"]] == ["reply-1"]


def test_rejects_unknown_parent_group(tmp_path):
    folder = make_dataset(tmp_path, groups=[{
        "parent_id": "missing", "raw_responses": [{"items": []}]}])
    with pytest.raises(ValueError, match="親コメント"):
        load_real_data_preview(str(folder), io())


def test_rejects_parent_id_mismatch(tmp_path):
    folder = make_dataset(tmp_path, groups=[{
        "parent_id": "thread-2", "raw_responses": [{"items": [
            comment("reply-1", "channel", parent="wrong")]}]}])
    with pytest.raises(ValueError, match="parentId"):
        load_real_data_preview(str(folder), io())


def test_rejects_duplicate_reply_ids(tmp_path):
    duplicate = comment("reply-1", "channel", parent="thread-2")
    folder = make_dataset(tmp_path, groups=[{
        "parent_id": "thread-2", "raw_responses": [{"items": [duplicate, duplicate]}]}])
    with pytest.raises(ValueError, match="重複"):
        load_real_data_preview(str(folder), io())


def test_validates_video_id_on_every_comment_page(tmp_path):
    pages = [
        {"items": [{"id": "thread-1", "snippet": {
            "videoId": "video", "channelId": "channel",
            "topLevelComment": comment("thread-1", "channel", video="video")}}]},
        {"items": [{"id": "thread-2", "snippet": {
            "videoId": "other", "channelId": "channel",
            "topLevelComment": comment("thread-2", "channel", video="other")}}]},
    ]
    folder = make_dataset(tmp_path, pages=pages, groups=[])
    with pytest.raises(ValueError, match="videoId"):
        load_real_data_preview(str(folder), io())


def test_preserves_embedded_and_external_replies(tmp_path):
    pages = [{"items": [{"id": "thread-1", "snippet": {
        "videoId": "video", "channelId": "channel",
        "topLevelComment": comment("thread-1", "channel", video="video")},
        "replies": {"comments": [comment("embedded", "channel", parent="thread-1")]}}]}]
    groups = [{"parent_id": "thread-1", "raw_responses": [{
        "items": [comment("external", "channel", parent="thread-1")]}]}]
    folder = make_dataset(tmp_path, pages=pages, groups=groups)
    context = load_real_data_preview(str(folder), io())
    assert [r["id"] for r in context["comments"][0]["replies"]] == ["embedded", "external"]


def test_deduplicates_identical_embedded_and_external_replies(tmp_path):
    embedded = comment("reply-shared", "channel", parent="thread-1")
    embedded["etag"] = "embedded-etag"
    embedded["snippet"]["videoId"] = "video"
    external = comment("reply-shared", "channel", parent="thread-1")
    external["etag"] = "external-etag"

    pages = [{"items": [{
        "id": "thread-1",
        "snippet": {
            "videoId": "video", "channelId": "channel",
            "topLevelComment": comment("thread-1", "channel", video="video"),
        },
        "replies": {"comments": [embedded]},
    }]}]
    groups = [{"parent_id": "thread-1", "raw_responses": [{"items": [external]}]}]
    folder = make_dataset(tmp_path, pages=pages, groups=groups)

    context = load_real_data_preview(str(folder), io())
    assert [reply["id"] for reply in context["comments"][0]["replies"]] == [
        "reply-shared"
    ]


def test_rejects_conflicting_embedded_and_external_reply_content(tmp_path):
    embedded = comment("reply-shared", "channel", parent="thread-1")
    external = comment("reply-shared", "channel", parent="thread-1")
    external["snippet"]["textDisplay"] = "different content"

    pages = [{"items": [{
        "id": "thread-1",
        "snippet": {
            "videoId": "video", "channelId": "channel",
            "topLevelComment": comment("thread-1", "channel", video="video"),
        },
        "replies": {"comments": [embedded]},
    }]}]
    groups = [{"parent_id": "thread-1", "raw_responses": [{"items": [external]}]}]
    folder = make_dataset(tmp_path, pages=pages, groups=groups)

    with pytest.raises(ValueError, match="返信内容"):
        load_real_data_preview(str(folder), io())


@pytest.mark.parametrize("field,value", [
    ("title", None),
    ("description", None),
])
def test_rejects_non_string_video_text_fields(tmp_path, field, value):
    folder = make_dataset(tmp_path)
    path = folder / "video_info_raw_video.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["items"][0]["snippet"][field] = value
    path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(ValueError, match="snippet.{}".format(field)):
        load_real_data_preview(str(folder), io())


def test_rejects_missing_video_description_field(tmp_path):
    folder = make_dataset(tmp_path)
    path = folder / "video_info_raw_video.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    del payload["items"][0]["snippet"]["description"]
    path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(ValueError, match="snippet.description"):
        load_real_data_preview(str(folder), io())


def test_rejects_ambiguous_input_files(tmp_path):
    folder = make_dataset(tmp_path)
    (folder / "video_info_raw_extra.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="1ファイル必要"):
        load_real_data_preview(str(folder), io())



def test_combines_multiple_reply_responses_for_one_parent(tmp_path):
    folder = make_dataset(tmp_path, groups=[{
        "parent_id": "thread-2",
        "raw_responses": [
            {"items": [comment("reply-a", "channel", parent="thread-2")]},
            {"items": [comment("reply-b", "channel", parent="thread-2")]},
        ],
    }])
    context = load_real_data_preview(str(folder), io())
    assert [reply["id"] for reply in context["comments"][1]["replies"]] == [
        "reply-a", "reply-b"
    ]



def test_diagnostic_logging_is_opt_in_and_reports_processing_stages(
    tmp_path, monkeypatch
):
    from modules.preview import real_data_preview

    messages = []
    monkeypatch.setattr(real_data_preview.logmessages, "info", messages.append)
    folder = make_dataset(tmp_path)

    load_real_data_preview(str(folder), io(), diagnostic=False)
    assert messages == []

    load_real_data_preview(str(folder), io(), diagnostic=True)
    assert messages
    assert all(message.startswith("[REAL-DATA]") for message in messages)
    assert any("コメント検証完了" in message for message in messages)
    assert any("親コメント照合完了" in message for message in messages)
    assert any("返信処理完了" in message for message in messages)
    assert any("プレビュー読み込み完了" in message for message in messages)
    assert not any(str(folder) in message for message in messages)
    assert not any("reply-" in message or "thread-" in message for message in messages)


def test_rejects_top_level_comment_video_id_mismatch(tmp_path):
    pages = [{"items": [{
        "id": "thread-1",
        "snippet": {
            "videoId": "video", "channelId": "channel",
            "topLevelComment": comment(
                "thread-1", "channel", video="other"
            ),
        },
    }]}]
    folder = make_dataset(tmp_path, pages=pages, groups=[])
    with pytest.raises(ValueError, match="topLevelComment.*videoId"):
        load_real_data_preview(str(folder), io())


def test_rejects_embedded_reply_video_id_mismatch(tmp_path):
    pages = [{"items": [{
        "id": "thread-1",
        "snippet": {
            "videoId": "video", "channelId": "channel",
            "topLevelComment": comment(
                "thread-1", "channel", video="video"
            ),
        },
        "replies": {
            "comments": [
                comment("embedded", "channel", video="other", parent="thread-1")
            ]
        },
    }]}]
    folder = make_dataset(tmp_path, pages=pages, groups=[])
    with pytest.raises(ValueError, match="embedded reply.*videoId"):
        load_real_data_preview(str(folder), io())


def test_accepts_external_reply_without_video_id(tmp_path):
    folder = make_dataset(tmp_path, groups=[{
        "parent_id": "thread-2",
        "raw_responses": [{
            "items": [comment("reply-without-video", "channel", parent="thread-2")]
        }],
    }])
    context = load_real_data_preview(str(folder), io())
    assert [reply["id"] for reply in context["comments"][1]["replies"]] == [
        "reply-without-video"
    ]


def test_rejects_external_reply_video_id_mismatch(tmp_path):
    folder = make_dataset(tmp_path, groups=[{
        "parent_id": "thread-2",
        "raw_responses": [{
            "items": [
                comment("reply-wrong-video", "channel", video="other",
                        parent="thread-2")
            ]
        }],
    }])
    with pytest.raises(ValueError, match="response 1 item 1.*videoId"):
        load_real_data_preview(str(folder), io())
