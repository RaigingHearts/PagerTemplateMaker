"""GUI tests for the independent real-data preview path."""
import json
import main


class FakeWebView(main.QWidget):
    def setHtml(self, html, base_url=None):
        self.last_html = html
        self.last_base_url = base_url


def write_dataset(root, name="youtube_data_video_2026-01-01", video_id="video", channel_id="channel"):
    folder = root / name
    folder.mkdir(parents=True)
    payloads = {
        "video_info_raw_{}.json".format(video_id): {"items": [{"id": video_id, "snippet": {
            "channelId": channel_id, "title": "Real Data Video", "description": "Description",
            "thumbnails": {"high": {"url": "https://i.ytimg.com/vi/{}/hqdefault.jpg".format(video_id)}}}}}]},
        "channel_info_raw_{}.json".format(channel_id): {"items": [{"id": channel_id, "snippet": {
            "title": "Real Channel", "thumbnails": {}}}]},
        "comments_raw_{}.json".format(video_id): [{"items": [{"id": "thread", "snippet": {
            "videoId": video_id, "channelId": channel_id,
            "topLevelComment": {"id": "thread", "snippet": {
                "channelId": channel_id, "videoId": video_id, "authorDisplayName": "Author",
                "textDisplay": "Real comment", "publishedAt": "2026-01-01T00:00:00Z",
                "likeCount": 0}}}}]}],
        "comment_replies_raw_{}.json".format(video_id): [],
    }
    for name, value in payloads.items():
        (folder / name).write_text(json.dumps(value), encoding="utf-8")
    return folder


def make_window(qtbot, monkeypatch):
    monkeypatch.setattr(main, "QWebEngineView", FakeWebView)
    window = main.TemplateDesignerApp()
    qtbot.addWidget(window)
    window.preview_timer.stop()
    return window


def test_real_data_preview_preserves_editors_toggles_and_template_refs(
    qtbot, monkeypatch, tmp_path
):
    window = make_window(qtbot, monkeypatch)
    root = tmp_path / "real-data"
    root.mkdir()
    dataset = write_dataset(root)
    window.real_data_root = str(root)
    window.refresh_real_data_sets()
    # 実際のGUIと同様、読込前に対象データセットを明示的に選択する。
    window.real_data_selector.setCurrentIndex(1)
    html, css = "{{ video.snippet.title }}", "main { color: teal; }"
    window.html_editor.setPlainText(html)
    window.css_editor.setPlainText(css)
    window.checkbox_video_title.setChecked(False)
    window.checkbox_reply_text.setChecked(False)
    window.current_static_source = "preserved-static"
    window.current_css_path = "preserved-style.css"
    window.load_real_data_button.click()
    assert window.real_data_preview_data is not None
    assert not window.dev_case_group.isEnabled()
    assert window._get_preview_data()["video"]["id"] == "video"
    assert window.html_editor.toPlainText() == html
    assert window.css_editor.toPlainText() == css
    assert not window.checkbox_video_title.isChecked()
    assert not window.checkbox_reply_text.isChecked()
    assert window.current_static_source == "preserved-static"
    assert window.current_css_path == "preserved-style.css"
    assert window.real_data_selector.currentData() == str(dataset)
    window.end_real_data_button.click()
    assert window.real_data_preview_data is None
    assert window.dev_case_group.isEnabled()
    assert window._get_preview_data()["video"]["id"] != "video"
    assert window.html_editor.toPlainText() == html
    assert window.css_editor.toPlainText() == css


def test_real_data_discovery_is_separate_from_dev_case_selector(
    qtbot, monkeypatch, tmp_path
):
    window = make_window(qtbot, monkeypatch)
    root = tmp_path / "real-data"
    root.mkdir()
    write_dataset(root)
    window.real_data_root = str(root)
    window.refresh_real_data_sets()
    assert window.real_data_selector.count() == 2
    assert window.real_data_selector.itemText(1) == "youtube_data_video_2026-01-01"
    assert window.dev_case_selector.itemData(0) is None
    assert window.dev_case_selector.count() >= 1



def test_real_data_diagnostic_logging_checkbox_is_opt_in(qtbot, monkeypatch, tmp_path):
    window = make_window(qtbot, monkeypatch)
    root = tmp_path / "real-data"
    root.mkdir()
    write_dataset(root)
    window.real_data_root = str(root)
    window.refresh_real_data_sets()
    window.real_data_selector.setCurrentIndex(1)

    calls = []
    original_loader = main.load_real_data_preview

    def recording_loader(dataset_path, file_io, diagnostic=False):
        calls.append(diagnostic)
        return original_loader(dataset_path, file_io, diagnostic=diagnostic)

    monkeypatch.setattr(main, "load_real_data_preview", recording_loader)
    assert not window.real_data_diagnostic_checkbox.isChecked()
    window.load_real_data_button.click()
    assert calls[-1] is False

    window.end_real_data_button.click()
    window.real_data_diagnostic_checkbox.setChecked(True)
    window.load_real_data_button.click()
    assert calls[-1] is True



def test_real_data_preview_escapes_fields_and_sanitizes_comment_html(
    qtbot, monkeypatch, tmp_path
):
    window = make_window(qtbot, monkeypatch)
    root = tmp_path / "real-data"
    root.mkdir()
    dataset = write_dataset(root)

    video_path = dataset / "video_info_raw_video.json"
    video_data = json.loads(video_path.read_text(encoding="utf-8"))
    video_data["items"][0]["snippet"]["title"] = '<img src=x onerror="alert(1)">title'
    video_data["items"][0]["snippet"]["description"] = '<script>alert(2)</script>description\nsecond line'
    video_data["items"][0]["snippet"]["thumbnails"] = {"high": {"url": "file:///private/local.png"}}
    video_path.write_text(json.dumps(video_data), encoding="utf-8")

    comments_path = dataset / "comments_raw_video.json"
    comments_data = json.loads(comments_path.read_text(encoding="utf-8"))
    channel_path = dataset / "channel_info_raw_channel.json"
    channel_data = json.loads(channel_path.read_text(encoding="utf-8"))
    channel_data["items"][0]["snippet"]["thumbnails"] = {"high": {"url": "javascript:alert(6)"}}
    channel_path.write_text(json.dumps(channel_data), encoding="utf-8")
    snippet = comments_data[0]["items"][0]["snippet"]["topLevelComment"]["snippet"]
    snippet["authorProfileImageUrl"] = "file:///private/avatar.png"
    snippet["textDisplay"] = (
        '<script>alert(3)</script><b>bold</b>'
        '<img src=x onerror="alert(4)">'
        '<a href="javascript:alert(5)">bad</a>'
        '<a href="https://example.com">good</a>'
    )
    comments_path.write_text(json.dumps(comments_data), encoding="utf-8")

    window.real_data_root = str(root)
    window.refresh_real_data_sets()
    window.real_data_selector.setCurrentIndex(1)
    window.load_real_data_button.click()
    window.html_editor.setPlainText(
        "<p>{{ video.snippet.title }}</p>"
        "<p>{{ video.snippet.description }}</p>"
        "<p>{{ comments[0].textDisplay }}</p>"
        "<img src=\"{{ video.snippet.thumbnails.high.url }}\">"
        "<img src=\"{{ video.snippet.channelThumbnailUrl }}\">"
        "<img src=\"{{ comments[0].authorProfileImageUrl }}\">"
    )
    window._do_update_preview()

    rendered = window.web_view.last_html
    assert '&lt;img src=x onerror=&#34;alert(1)&#34;&gt;title' in rendered
    assert '&lt;script&gt;alert(2)&lt;/script&gt;description' in rendered
    assert "<br>" in rendered
    assert "<script>" not in rendered
    assert '<img src=x onerror=' not in rendered
    assert 'href="javascript:' not in rendered
    assert "<b>bold</b>" in rendered
    assert 'href="https://example.com"' in rendered
    assert "file://" not in rendered
    assert "javascript:alert(6)" not in rendered


def test_failed_real_data_load_restores_last_successful_selection(
    qtbot, monkeypatch, tmp_path
):
    window = make_window(qtbot, monkeypatch)
    root = tmp_path / "real-data"
    root.mkdir()
    dataset_a = write_dataset(root, name="dataset-a", video_id="video-a", channel_id="channel-a")
    dataset_b = write_dataset(root, name="dataset-b", video_id="video-b", channel_id="channel-b")
    bad_video = dataset_b / "video_info_raw_video-b.json"
    bad_video.write_text("{invalid json", encoding="utf-8")

    warnings = []
    monkeypatch.setattr(main.QMessageBox, "warning", lambda *args: warnings.append(args))
    window.real_data_root = str(root)
    window.refresh_real_data_sets()
    window.real_data_selector.setCurrentIndex(
        window.real_data_selector.findData(str(dataset_a))
    )
    window.load_real_data_button.click()
    assert window.real_data_preview_data["video"]["id"] == "video-a"

    window.real_data_selector.setCurrentIndex(
        window.real_data_selector.findData(str(dataset_b))
    )
    window.load_real_data_button.click()

    assert warnings
    assert window.real_data_selector.currentData() == str(dataset_a)
    assert window.last_successful_real_data_path == str(dataset_a)
    assert window.real_data_preview_data["video"]["id"] == "video-a"

def test_refresh_clears_preview_when_loaded_dataset_was_removed(
    qtbot, monkeypatch, tmp_path
):
    window = make_window(qtbot, monkeypatch)
    root = tmp_path / "real-data"
    root.mkdir()
    dataset_a = write_dataset(
        root, name="dataset-a", video_id="video-a", channel_id="channel-a"
    )
    write_dataset(
        root, name="dataset-b", video_id="video-b", channel_id="channel-b"
    )
    window.real_data_root = str(root)
    window.refresh_real_data_sets()
    window.real_data_selector.setCurrentIndex(
        window.real_data_selector.findData(str(dataset_a))
    )
    window.load_real_data_button.click()
    assert window.real_data_preview_data["video"]["id"] == "video-a"
    assert window.last_successful_real_data_path == str(dataset_a)
    assert not window.dev_case_group.isEnabled()
    qtbot.waitUntil(
        lambda: "Real Data Video" in getattr(window.web_view, "last_html", ""), timeout=2000
    )

    import shutil
    shutil.rmtree(str(dataset_a))
    window.refresh_real_data_button.click()

    assert window.real_data_selector.currentData() is None
    assert window.real_data_preview_data is None
    assert window.last_successful_real_data_path is None
    assert window.dev_case_group.isEnabled()
    assert window._get_preview_data()["video"]["id"] != "video-a"
    qtbot.waitUntil(
        lambda: "【Python開発日記】" in getattr(window.web_view, "last_html", ""), timeout=2000
    )
    assert "Real Data Video" not in getattr(window.web_view, "last_html", "")
