"""GUI tests for the independent real-data preview path."""
import json
import main


class FakeWebView(main.QWidget):
    def setHtml(self, html, base_url=None):
        self.last_html = html
        self.last_base_url = base_url


def write_dataset(root):
    folder = root / "youtube_data_video_2026-01-01"
    folder.mkdir(parents=True)
    video, channel = "video", "channel"
    payloads = {
        "video_info_raw_video.json": {"items": [{"id": video, "snippet": {
            "channelId": channel, "title": "Real Data Video", "description": "Description"}}]},
        "channel_info_raw_channel.json": {"items": [{"id": channel, "snippet": {
            "title": "Real Channel", "thumbnails": {}}}]},
        "comments_raw_video.json": [{"items": [{"id": "thread", "snippet": {
            "videoId": video, "channelId": channel,
            "topLevelComment": {"id": "thread", "snippet": {
                "channelId": channel, "videoId": video, "authorDisplayName": "Author",
                "textDisplay": "Real comment", "publishedAt": "2026-01-01T00:00:00Z",
                "likeCount": 0}}}}]}],
        "comment_replies_raw_video.json": [],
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
