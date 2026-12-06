"""GUI-independent YouTube comment preview-data transformations."""


def process_youtube_comments(comments_data):
    """Convert every YouTube commentThreads page into display records."""
    processed_comments = []
    if not isinstance(comments_data, list):
        return processed_comments
    for page in comments_data:
        if not isinstance(page, dict) or not isinstance(page.get("items"), list):
            continue
        for item in page["items"]:
            top_level_comment = item["snippet"]["topLevelComment"]
            top_snippet = top_level_comment["snippet"]
            comment_info = {
                "id": top_level_comment["id"],
                "authorDisplayName": top_snippet["authorDisplayName"],
                "authorProfileImageUrl": top_snippet.get("authorProfileImageUrl", ""),
                "textDisplay": top_snippet["textDisplay"],
                "publishedAt": top_snippet["publishedAt"],
                "likeCount": top_snippet["likeCount"],
                "replies": [],
            }
            if "replies" in item:
                for reply in item["replies"]["comments"]:
                    snippet = reply["snippet"]
                    comment_info["replies"].append({
                        "id": reply["id"],
                        "authorDisplayName": snippet["authorDisplayName"],
                        "authorProfileImageUrl": snippet.get("authorProfileImageUrl", ""),
                        "textDisplay": snippet["textDisplay"],
                        "publishedAt": snippet["publishedAt"],
                        "likeCount": snippet["likeCount"],
                    })
            processed_comments.append(comment_info)
    return processed_comments


def build_preview_context(video_data, comments_raw_data, channel_data,
                          source_paths=None):
    """Validate loaded RAW values and build the Jinja preview context."""
    source_paths = source_paths or {}
    video_path = source_paths.get("video", "video data")
    comments_path = source_paths.get("comments", "comments data")
    channel_path = source_paths.get("channel", "channel data")
    if not isinstance(video_data, dict) or not isinstance(video_data.get("items"), list) or not video_data["items"]:
        raise ValueError("Preview video data has an invalid structure: {}".format(video_path))
    if not isinstance(comments_raw_data, list) or not comments_raw_data:
        raise ValueError("Preview comments data has an invalid structure: {}".format(comments_path))
    for page_index, page in enumerate(comments_raw_data):
        if not isinstance(page, dict) or not isinstance(page.get("items"), list):
            raise ValueError("Preview comments page {} is invalid: {}".format(page_index + 1, comments_path))
    if not isinstance(channel_data, dict) or not isinstance(channel_data.get("items"), list) or not channel_data["items"]:
        raise ValueError("Preview channel data has an invalid structure: {}".format(channel_path))
    video_item = video_data["items"][0]
    if not isinstance(video_item, dict):
        raise ValueError("Preview video item is invalid: {}".format(video_path))
    video_snippet = video_item.get("snippet")
    channel_item = channel_data["items"][0]
    if not isinstance(channel_item, dict):
        raise ValueError("Preview channel item is invalid: {}".format(channel_path))
    channel_snippet = channel_item.get("snippet")
    if not isinstance(video_snippet, dict):
        raise ValueError("Preview video snippet is missing: {}".format(video_path))
    if not isinstance(channel_snippet, dict):
        raise ValueError("Preview channel snippet is missing: {}".format(channel_path))
    if "title" in video_snippet and not isinstance(video_snippet["title"], str):
        raise ValueError("Preview video title must be a string: {}".format(video_path))
    if "description" in video_snippet and not isinstance(video_snippet["description"], str):
        raise ValueError("Preview video description must be a string: {}".format(video_path))
    video_id = video_item.get("id")
    channel_id = channel_item.get("id")
    if not video_id or not channel_id:
        raise ValueError("Preview video/channel data has no ID")
    if video_snippet.get("channelId") != channel_id:
        raise ValueError("Preview video and channel IDs do not match")
    for page in comments_raw_data:
        for thread in page["items"]:
            snippet = thread.get("snippet", {})
            if snippet.get("videoId") != video_id:
                raise ValueError("Preview comment videoId does not match video data")
            if snippet.get("channelId") != channel_id:
                raise ValueError("Preview comment channelId does not match channel data")
    processed_comments = process_youtube_comments(comments_raw_data)
    thumbnails = channel_snippet.get("thumbnails")
    high_thumbnail = thumbnails.get("high") if isinstance(thumbnails, dict) else None
    thumbnail_url = high_thumbnail.get("url") if isinstance(high_thumbnail, dict) else None
    if isinstance(thumbnail_url, str) and thumbnail_url:
        video_snippet["channelThumbnailUrl"] = thumbnail_url
    if "channelTitle" not in video_snippet:
        video_snippet["channelTitle"] = channel_snippet.get("title", "不明なチャンネル")
    if "description" in video_snippet:
        video_snippet["description"] = video_snippet["description"].replace("\n", "<br>")
    return {
        "video": video_item,
        "comments": processed_comments,
        "channel_data": channel_data,
    }


def load_preview_case(case_data):
    """Build preview context from the detector's already-loaded case payload."""
    if not isinstance(case_data, dict):
        raise ValueError("Developer preview case data must be a mapping")
    required = ("video", "channel", "comments")
    if any(key not in case_data for key in required):
        raise ValueError("Developer preview case data is incomplete")
    return build_preview_context(
        case_data["video"], case_data["comments"], case_data["channel"]
    )
