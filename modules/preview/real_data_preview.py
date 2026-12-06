"""Read-only discovery, validation, and loading of local YouTube RAW datasets."""
import copy
import os

from modules.preview.preview_data import build_preview_context
from modules.foundation import logmessages


def _trace(diagnostic, message):
    """Emit real-data diagnostics only when the UI opt-in is enabled."""
    if diagnostic:
        logmessages.info("[REAL-DATA] {}".format(message))


PREFIXES = {
    "video": "video_info_raw_",
    "channel": "channel_info_raw_",
    "comments": "comments_raw_",
    "replies": "comment_replies_raw_",
}


def _unsafe(path, file_io):
    try:
        return file_io.is_link_or_reparse_point(path)
    except Exception:
        return True


def discover_real_data_sets(real_data_root, file_io, diagnostic=False):
    """List direct-child dataset folders; never recursively inspect real data."""
    root = str(real_data_root)
    _trace(diagnostic, "データセット検出開始")
    result = {"datasets": [], "errors": []}
    if not file_io.exists(root) or not file_io.is_dir(root):
        result["errors"].append("実データルートが存在しないかフォルダーではありません: {}".format(root))
        return result
    if _unsafe(root, file_io):
        result["errors"].append("実データルートの安全性を確認できません: {}".format(root))
        return result
    try:
        names = file_io.list_directory(root)
    except OSError as error:
        result["errors"].append("実データルートを列挙できません: {} ({})".format(root, error))
        return result
    for name in sorted(names, key=lambda value: value.lower()):
        path = os.path.join(root, name)
        try:
            if file_io.is_dir(path):
                if _unsafe(path, file_io):
                    result["errors"].append("リンク/Junctionのためデータセットを除外しました: {}".format(path))
                else:
                    result["datasets"].append({"name": name, "path": path})
        except OSError as error:
            result["errors"].append("データセットを確認できません: {} ({})".format(path, error))
    _trace(
        diagnostic,
        "データセット検出完了: {}件 / エラー{}件".format(
            len(result["datasets"]), len(result["errors"])
        ),
    )
    # Dataset names and filesystem errors may contain identifying paths or IDs.
    # The aggregate counts above are sufficient for diagnostic progress tracking.
    return result


def _find_file(dataset_dir, kind, file_io):
    prefix = PREFIXES[kind]
    try:
        matches = [name for name in file_io.list_directory(dataset_dir)
                   if name.startswith(prefix) and name.lower().endswith(".json")]
    except OSError as error:
        raise ValueError("データセットを列挙できません: {} ({})".format(dataset_dir, error))
    if len(matches) != 1:
        raise ValueError("{}: {}*.json は1ファイル必要です（検出数: {}）".format(
            dataset_dir, prefix, len(matches)))
    path = os.path.join(dataset_dir, matches[0])
    if not file_io.exists(path) or not file_io.is_file(path) or _unsafe(path, file_io):
        raise ValueError("入力ファイルが存在しないか、安全な通常ファイルではありません: {}".format(path))
    return path


def _read(path, file_io):
    try:
        return file_io.read_json(path)
    except Exception as error:
        raise ValueError("JSONを読み込めません: {} ({})".format(path, error))


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _validate_comment(comment, label, channel_id, parent_id=None,
                      video_id=None, require_video_id=False):
    _require(isinstance(comment, dict), "{} はオブジェクトではありません".format(label))
    comment_id = comment.get("id")
    _require(isinstance(comment_id, str) and bool(comment_id), "{}.idがありません".format(label))
    snippet = comment.get("snippet")
    _require(isinstance(snippet, dict), "{}.snippetが不正です".format(label))
    _require(snippet.get("channelId") == channel_id,
             "{}.snippet.channelIdが一致しません".format(label))
    if video_id is not None:
        if require_video_id or "videoId" in snippet:
            _require(snippet.get("videoId") == video_id,
                     "{}.snippet.videoIdが一致しません".format(label))
    if parent_id is not None:
        _require(snippet.get("parentId") == parent_id,
                 "{}.snippet.parentIdが親IDと一致しません".format(label))
    for field in ("authorDisplayName", "textDisplay", "publishedAt"):
        _require(isinstance(snippet.get(field), str),
                 "{}.snippet.{}が文字列ではありません".format(label, field))
    likes = snippet.get("likeCount")
    _require(isinstance(likes, int) and not isinstance(likes, bool),
             "{}.snippet.likeCountが整数ではありません".format(label))
    return comment_id


def load_real_data_preview(dataset_dir, file_io, diagnostic=False):
    """Read four RAW files, validate relationships, join replies, and build context."""
    dataset_dir = str(dataset_dir)
    _trace(diagnostic, "プレビュー読み込み開始")
    _require(file_io.exists(dataset_dir) and file_io.is_dir(dataset_dir),
             "データセットフォルダーが存在しません: {}".format(dataset_dir))
    _require(not _unsafe(dataset_dir, file_io),
             "データセットフォルダーの安全性を確認できません: {}".format(dataset_dir))
    paths = {kind: _find_file(dataset_dir, kind, file_io) for kind in PREFIXES}
    for kind in paths:
        _trace(diagnostic, "{} RAWを検出".format(kind))
    video = _read(paths["video"], file_io)
    _trace(diagnostic, "動画RAW読み込み完了")
    channel = _read(paths["channel"], file_io)
    _trace(diagnostic, "チャンネルRAW読み込み完了")
    pages = _read(paths["comments"], file_io)
    _trace(diagnostic, "コメントRAW読み込み完了: {}ページ".format(
        len(pages) if isinstance(pages, list) else "構造不正"
    ))
    groups = _read(paths["replies"], file_io)
    _trace(diagnostic, "返信RAW読み込み完了: {}グループ".format(
        len(groups) if isinstance(groups, list) else "構造不正"
    ))
    _require(isinstance(video, dict) and isinstance(video.get("items"), list) and video["items"],
             "動画RAWのトップレベル構造/itemsが不正です: {}".format(paths["video"]))
    _require(isinstance(channel, dict) and isinstance(channel.get("items"), list) and channel["items"],
             "チャンネルRAWのトップレベル構造/itemsが不正です: {}".format(paths["channel"]))
    video_item, channel_item = video["items"][0], channel["items"][0]
    _require(isinstance(video_item, dict) and isinstance(video_item.get("snippet"), dict),
             "動画RAWのitems[0]/snippetが不正です")
    _require(isinstance(channel_item, dict) and isinstance(channel_item.get("snippet"), dict),
             "チャンネルRAWのitems[0]/snippetが不正です")
    video_id, channel_id = video_item.get("id"), channel_item.get("id")
    _require(isinstance(video_id, str) and bool(video_id), "動画RAWのitems[0].idがありません")
    _require(isinstance(channel_id, str) and bool(channel_id), "チャンネルRAWのitems[0].idがありません")
    _require(video_item["snippet"].get("channelId") == channel_id,
             "動画RAWとチャンネルRAWのchannelIdが一致しません")
    video_snippet = video_item["snippet"]
    _require(isinstance(video_snippet.get("title"), str)
             and bool(video_snippet["title"].strip()),
             "動画RAWのitems[0].snippet.titleが空か文字列ではありません")
    _require(isinstance(video_snippet.get("description"), str),
             "動画RAWのitems[0].snippet.descriptionが文字列ではありません")
    for kind, expected in (("video", video_id), ("channel", channel_id),
                           ("comments", video_id), ("replies", video_id)):
        filename = os.path.basename(paths[kind])
        actual = filename[len(PREFIXES[kind]):-5]
        _require(actual == expected, "ファイル名のIDとJSON内IDが一致しません: {}".format(paths[kind]))
    _require(isinstance(pages, list) and bool(pages),
             "コメントRAWは1ページ以上のlistである必要があります: {}".format(paths["comments"]))
    _require(isinstance(groups, list),
             "返信RAWのトップレベルはlistである必要があります: {}".format(paths["replies"]))

    _trace(diagnostic, "動画ID・チャンネルID・ファイル名の整合性確認完了")
    normalized = copy.deepcopy(pages)
    threads = {}
    parent_lookup = {}
    seen_embedded = set()
    embedded_reply_count = 0
    for page_index, page in enumerate(normalized):
        label = "コメントRAW page {}".format(page_index + 1)
        _require(isinstance(page, dict) and isinstance(page.get("items"), list),
                 "{} のitems構造が不正です: {}".format(label, paths["comments"]))
        _trace(diagnostic, "{}: コメントスレッド{}件".format(
            label, len(page["items"])
        ))
        for item_index, thread in enumerate(page["items"]):
            item_label = "{} item {}".format(label, item_index + 1)
            _require(isinstance(thread, dict) and isinstance(thread.get("snippet"), dict),
                     "{} の構造が不正です".format(item_label))
            thread_id = thread.get("id")
            _require(isinstance(thread_id, str) and bool(thread_id),
                     "{}.idがありません".format(item_label))
            _require(thread_id not in threads, "コメントスレッドIDが重複しています: {}".format(thread_id))
            _require(thread_id not in parent_lookup,
                     "コメントIDが別スレッドの親IDと衝突しています: {}".format(thread_id))
            snippet = thread["snippet"]
            _require(snippet.get("videoId") == video_id, "{}.videoIdが一致しません".format(item_label))
            _require(snippet.get("channelId") == channel_id, "{}.channelIdが一致しません".format(item_label))
            top_id = _validate_comment(
                snippet.get("topLevelComment"),
                item_label + ".topLevelComment", channel_id,
                video_id=video_id, require_video_id=True
            )
            _require(top_id not in parent_lookup or parent_lookup[top_id] is thread,
                     "topLevelComment.idが重複しています: {}".format(top_id))
            threads[thread_id] = thread
            parent_lookup[thread_id] = thread
            parent_lookup[top_id] = thread
            if "replies" in thread:
                embedded = thread["replies"]
                _require(isinstance(embedded, dict) and isinstance(embedded.get("comments"), list),
                         "{}.replies.commentsが不正です".format(item_label))
                for reply in embedded["comments"]:
                    reply_id = _validate_comment(
                        reply, item_label + ".embedded reply",
                        channel_id, top_id, video_id=video_id
                    )
                    _require(reply_id not in seen_embedded, "埋め込み返信IDが重複しています: {}".format(reply_id))
                    seen_embedded.add(reply_id)
                    embedded_reply_count += 1

    _trace(
        diagnostic,
        "コメント検証完了: {}ページ / {}スレッド / 埋め込み返信{}件".format(
            len(normalized), len(threads), embedded_reply_count
        ),
    )

    # Reply IDs may be present in both comments.list embedded replies and
    # commentThreads.list replies. Compare their semantic payloads rather than
    # transport metadata (etag / snippet.videoId).
    def comparable_reply(reply):
        value = copy.deepcopy(reply)
        value.pop("etag", None)
        value.get("snippet", {}).pop("videoId", None)
        return value

    reply_records = {}
    for thread in threads.values():
        top_id = thread["snippet"]["topLevelComment"]["id"]
        for reply in thread.get("replies", {}).get("comments", []):
            reply_records[reply["id"]] = {
                "parent_id": top_id,
                "record": comparable_reply(reply),
                "source": "embedded",
            }

    seen_external_reply_ids = set()
    parent_groups = set()
    external_reply_count = 0
    duplicate_reply_count = 0
    for group_index, group in enumerate(groups):
        label = "返信RAW group {}".format(group_index + 1)
        _require(isinstance(group, dict), "{} がオブジェクトではありません".format(label))
        parent_id = group.get("parent_id")
        _require(isinstance(parent_id, str) and bool(parent_id), "{}.parent_idがありません".format(label))
        _require(parent_id in parent_lookup, "{}.parent_idに対応する親コメントがありません".format(label))
        parent = parent_lookup[parent_id]
        canonical_parent_id = parent.get("id")
        _require(canonical_parent_id not in parent_groups,
                 "{}.parent_idのグループが重複しています".format(label))
        parent_groups.add(canonical_parent_id)
        responses = group.get("raw_responses")
        _require(isinstance(responses, list) and bool(responses),
                 "{}.raw_responsesが空かlistではありません".format(label))
        _trace(
            diagnostic,
            "{}: 親コメント照合完了 / response{}件".format(
                label, len(responses)
            ),
        )
        target = parent.setdefault("replies", {"comments": []})
        group_added_count = 0
        _require(isinstance(target, dict) and isinstance(target.get("comments"), list),
                 "親スレッドのreplies.commentsが不正です: {}".format(parent_id))
        for response_index, response in enumerate(responses):
            response_label = "{} response {}".format(label, response_index + 1)
            _require(isinstance(response, dict) and isinstance(response.get("items"), list),
                     "{}.itemsが不正です".format(response_label))
            _trace(diagnostic, "{}: 返信{}件".format(
                response_label, len(response["items"])
            ))
            for reply_index, reply in enumerate(response["items"]):
                reply_label = "{} item {}".format(response_label, reply_index + 1)
                reply_id = _validate_comment(
                    reply, reply_label, channel_id, parent_id, video_id=video_id
                )
                _require(reply_id not in seen_external_reply_ids,
                         "返信RAW内で返信IDが重複しています: {}".format(reply_id))
                seen_external_reply_ids.add(reply_id)

                existing = reply_records.get(reply_id)
                if existing is not None:
                    _require(existing["parent_id"] == canonical_parent_id,
                             "同じ返信IDが異なる親コメントに属しています: {}".format(reply_id))
                    _require(existing["record"] == comparable_reply(reply),
                             "同じ返信IDの返信内容が取得経路間で一致しません: {}".format(reply_id))
                    # Identical reply already supplied by the embedded source.
                    duplicate_reply_count += 1
                    _trace(diagnostic, "重複返信を除外")
                    continue

                reply_records[reply_id] = {
                    "parent_id": canonical_parent_id,
                    "record": comparable_reply(reply),
                    "source": "external",
                }
                target["comments"].append(reply)
                external_reply_count += 1
                group_added_count += 1
        _trace(
            diagnostic,
            "{}: 返信結合完了 / 新規{}件".format(label, group_added_count),
        )
    _trace(
        diagnostic,
        "返信処理完了: 埋め込み{}件 / 外部から追加{}件 / 重複除外{}件".format(
            embedded_reply_count, external_reply_count, duplicate_reply_count
        ),
    )
    context = build_preview_context(
        video, normalized, channel,
        source_paths={"video": paths["video"], "comments": paths["comments"],
                      "channel": paths["channel"]},
    )
    comment_count = len(context.get("comments", []))
    reply_count = sum(
        len(comment.get("replies", [])) for comment in context.get("comments", [])
    )
    _trace(
        diagnostic,
        "プレビュー用データ構築完了: コメント{}件 / 返信{}件".format(
            comment_count, reply_count
        ),
    )
    _trace(diagnostic, "プレビュー読み込み完了")
    return context
