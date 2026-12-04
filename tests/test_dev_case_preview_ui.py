"""GUI integration tests for developer RAW preview case selection."""

import copy
import os
import shutil

import main


class FakeWebView(main.QWidget):
    def setHtml(self, html, base_url=None):
        self.last_html = html
        self.last_base_url = base_url


def make_window(qtbot, monkeypatch):
    monkeypatch.setattr(main, "QWebEngineView", FakeWebView)
    window = main.TemplateDesignerApp()
    qtbot.addWidget(window)
    window.preview_timer.stop()
    return window


def test_detected_valid_cases_are_selectable_and_invalid_cases_are_excluded(
    qtbot, monkeypatch, tmp_path
):
    window = make_window(qtbot, monkeypatch)
    source = os.path.join(os.path.dirname(main.__file__), "dev", "empty-comments")
    shutil.copytree(source, str(tmp_path / "valid-case"))
    (tmp_path / "invalid-case").mkdir()
    window.dev_case_root = str(tmp_path)

    window.refresh_dev_cases()

    options = [
        window.dev_case_selector.itemData(index)
        for index in range(window.dev_case_selector.count())
    ]
    assert options == [None, "valid-case"]
    assert [item["name"] for item in window.dev_case_result["invalid_cases"]] == [
        "invalid-case"
    ]
    assert window.dev_case_selector.currentData() is None


def test_switching_cases_preserves_editor_settings_and_template_sources(
    qtbot, monkeypatch, tmp_path
):
    window = make_window(qtbot, monkeypatch)
    source = os.path.join(os.path.dirname(main.__file__), "dev", "long-comment")
    shutil.copytree(source, str(tmp_path / "long-comment"))
    window.dev_case_root = str(tmp_path)
    window.refresh_dev_cases()

    html = "{{ video.snippet.title }}"
    css = "main { color: teal; }"
    window.html_editor.setPlainText(html)
    window.css_editor.setPlainText(css)
    window.checkbox_video_title.setChecked(False)
    window.checkbox_reply_text.setChecked(False)
    window.current_static_source = "preserved-static-source"
    window.current_css_path = "preserved-style.css"

    original_payload = copy.deepcopy(
        window.dev_case_result["case_data"]["long-comment"]
    )
    selected_index = window.dev_case_selector.findData("long-comment")
    window.dev_case_selector.setCurrentIndex(selected_index)
    preview_data = window._get_preview_data()

    assert preview_data["video"]["snippet"]["title"]
    assert window.html_editor.toPlainText() == html
    assert window.css_editor.toPlainText() == css
    assert not window.checkbox_video_title.isChecked()
    assert not window.checkbox_reply_text.isChecked()
    assert window.current_static_source == "preserved-static-source"
    assert window.current_css_path == "preserved-style.css"
    assert window.dev_case_result["case_data"]["long-comment"] == original_payload

    window._do_update_preview()
    assert preview_data["video"]["snippet"]["title"] in window.web_view.last_html


def test_returning_to_normal_preview_uses_fixed_default_data(
    qtbot, monkeypatch, tmp_path
):
    window = make_window(qtbot, monkeypatch)
    source = os.path.join(os.path.dirname(main.__file__), "dev", "special-characters")
    shutil.copytree(source, str(tmp_path / "special-characters"))
    window.dev_case_root = str(tmp_path)
    window.refresh_dev_cases()

    window.dev_case_selector.setCurrentIndex(
        window.dev_case_selector.findData("special-characters")
    )
    selected_data = window._get_preview_data()
    assert selected_data["video"]["id"] != window._get_dummy_data()["video"]["id"]

    window.dev_case_selector.setCurrentIndex(0)
    normal_data = window._get_preview_data()
    expected_default = window._get_dummy_data()
    assert normal_data["video"]["id"] == expected_default["video"]["id"]
    assert normal_data["comments"] == expected_default["comments"]


def test_missing_dev_root_keeps_normal_preview_available(qtbot, monkeypatch, tmp_path):
    window = make_window(qtbot, monkeypatch)
    window.dev_case_root = str(tmp_path / "missing-dev")
    window.refresh_dev_cases()

    assert window.dev_case_selector.count() == 1
    assert window.dev_case_selector.currentData() is None
    assert window._get_preview_data()["video"]["id"] == window._get_dummy_data()["video"]["id"]
    assert window.dev_case_result["errors"]


def test_detection_result_dialog_explains_invalid_case(
    qtbot, monkeypatch, tmp_path
):
    window = make_window(qtbot, monkeypatch)
    (tmp_path / "broken-case").mkdir()
    window.dev_case_root = str(tmp_path)
    window.refresh_dev_cases()
    captured = []
    monkeypatch.setattr(
        main.QMessageBox, "information",
        lambda *args: captured.append(args[-1]),
    )

    window.show_dev_case_results()

    assert captured
    assert "broken-case" in captured[0]
    assert "required file is missing" in captured[0]
