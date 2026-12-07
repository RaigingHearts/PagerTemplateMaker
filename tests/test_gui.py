"""Qt widget-level regression tests for the template designer GUI."""

import json
import os
import shutil

from modules.foundation import appconfig
import main
from modules.templates.template_bundle import save_template_bundle


class FakeWebView(main.QWidget):
    """Avoid launching Chromium while still exercising the real Qt window."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.last_html = None

    def setHtml(self, html, base_url=None):
        self.last_html = html
        self.last_base_url = base_url


def make_window(qtbot, monkeypatch, tmp_path):
    monkeypatch.setattr(main, "QWebEngineView", FakeWebView)
    monkeypatch.setattr(appconfig, "APPDATA_DIRPATH", str(tmp_path / "test_appdata"))
    for level in ("debug", "info", "warning", "error", "critical"):
        monkeypatch.setattr(main.logmessages, level, lambda *args, **kwargs: None)
    window = main.TemplateDesignerApp()
    qtbot.addWidget(window)
    window.preview_timer.stop()
    return window


def test_operation_logs_cover_preview_and_dev_case_detection(
    qtbot, monkeypatch, tmp_path
):
    window = make_window(qtbot, monkeypatch, tmp_path)
    messages = []
    monkeypatch.setattr(main.logmessages, "info", messages.append)
    monkeypatch.setattr(
        main, "detect_dev_cases",
        lambda *args, **kwargs: {
            "valid_cases": [], "invalid_cases": [], "errors": [], "case_data": {}
        },
    )

    window.refresh_dev_cases()
    window._do_update_preview()

    assert any("[DEV-CASE] event=detect_complete" in m for m in messages)
    assert any("[DEV-CASE] event=selection_restored" in m for m in messages)
    assert any("[PREVIEW] event=start source=normal" in m for m in messages)
    assert any("[PREVIEW] event=render_submitted source=normal" in m for m in messages)


def test_checkbox_selection_changes_processed_template(qtbot, monkeypatch, tmp_path):
    window = make_window(qtbot, monkeypatch, tmp_path)
    source = (
        "<!-- VIDEO_TITLE_START --><h1>Title</h1><!-- VIDEO_TITLE_END -->"
        "<!-- VIDEO_DESCRIPTION_START --><p>Description</p><!-- VIDEO_DESCRIPTION_END -->"
    )

    window.checkbox_video_title.setChecked(True)
    window.checkbox_video_description.setChecked(False)

    result = window._apply_toggle_markers(source)

    assert "<h1>Title</h1>" in result
    assert "Description" not in result
    assert "_START" not in result
    assert "_END" not in result


def test_save_button_writes_selected_html_and_editor_css(
    qtbot, monkeypatch, tmp_path
):
    window = make_window(qtbot, monkeypatch, tmp_path)
    monkeypatch.setattr(main, "__file__", str(tmp_path / "main.py"))
    monkeypatch.setattr(
        main.QInputDialog, "getText", lambda *args: ("GuiTest", True)
    )
    monkeypatch.setattr(main.QMessageBox, "information", lambda *args: None)
    window.save_settings = lambda: None

    window.html_editor.setPlainText(
        "<!-- VIDEO_TITLE_START --><h1>Keep</h1><!-- VIDEO_TITLE_END -->"
        "<!-- VIDEO_DESCRIPTION_START --><p>Remove</p><!-- VIDEO_DESCRIPTION_END -->"
    )
    window.css_editor.setPlainText("h1 { color: purple; }")
    window.checkbox_video_title.setChecked(True)
    window.checkbox_video_description.setChecked(False)

    window.save_bundle_button.click()

    bundle = (
        tmp_path
        / "custom_template_output"
        / "GuiTest_commentspager_template"
    )
    saved_html = (bundle / "template.html").read_text(encoding="utf-8")
    saved_css = (
        bundle / "static" / "css" / "style.css"
    ).read_text(encoding="utf-8")

    assert "<h1>Keep</h1>" in saved_html
    assert "Remove" not in saved_html
    assert "_START" not in saved_html
    assert saved_css == "h1 { color: purple; }"


def test_load_button_restores_bundle_into_editors(qtbot, monkeypatch, tmp_path):
    window = make_window(qtbot, monkeypatch, tmp_path)
    bundle = save_template_bundle(
        str(tmp_path),
        "Reloaded",
        "<main>Loaded HTML</main>",
        "main { color: teal; }",
    )
    monkeypatch.setattr(
        main.QFileDialog,
        "getExistingDirectory",
        lambda *args: bundle,
    )

    window.load_bundle_button.click()

    assert window.html_editor.toPlainText() == "<main>Loaded HTML</main>"
    assert window.css_editor.toPlainText() == "main { color: teal; }"
    assert window.current_static_source == os.path.join(bundle, "static")
    assert window.web_view.last_html is not None
    assert "<main>Loaded HTML</main>" in window.web_view.last_html



def test_preview_inlines_rendered_css_and_uses_bundle_base_url(qtbot, monkeypatch, tmp_path):
    window = make_window(qtbot, monkeypatch, tmp_path)
    bundle = save_template_bundle(
        str(tmp_path),
        "Preview",
        '<link rel="stylesheet" href="{{ static_url(\'css/style.css\') }}">'
        "<main>Preview content</main>",
        "main { color: orange; }",
    )
    monkeypatch.setattr(
        main.QFileDialog,
        "getExistingDirectory",
        lambda *args: bundle,
    )

    window.load_bundle_button.click()

    assert '<style>main { color: orange; }</style>' in window.web_view.last_html
    assert 'href="static/css/style.css"' not in window.web_view.last_html
    actual_base = os.path.normcase(os.path.normpath(window.web_view.last_base_url.toLocalFile()))
    expected_base = os.path.normcase(os.path.normpath(bundle + os.sep))
    assert actual_base == expected_base


def test_preview_preserves_javascript_and_resolves_css_relative_assets(
    qtbot, monkeypatch, tmp_path
):
    window = make_window(qtbot, monkeypatch, tmp_path)
    bundle = save_template_bundle(
        str(tmp_path),
        "AssetPreview",
        '<link rel="stylesheet" href="{{ static_url(\'css/style.css\') }}">'
        '<script src="{{ static_url(\'js/script.js\') }}"></script>',
        "@import 'extra.css'; body { background-image: url('../images/logo.svg'); }",
    )
    images = os.path.join(bundle, "static", "images")
    scripts = os.path.join(bundle, "static", "js")
    css_dir = os.path.join(bundle, "static", "css")
    os.makedirs(images)
    os.makedirs(scripts)
    with open(os.path.join(css_dir, "extra.css"), "w", encoding="utf-8") as stream:
        stream.write("body { color: navy; }")
    with open(os.path.join(images, "logo.svg"), "w", encoding="utf-8") as stream:
        stream.write("<svg/>")
    with open(os.path.join(scripts, "script.js"), "w", encoding="utf-8") as stream:
        stream.write("window.previewAssetLoaded = true;")

    monkeypatch.setattr(
        main.QFileDialog,
        "getExistingDirectory",
        lambda *args: bundle,
    )
    window.load_bundle_button.click()

    expected_image_url = main.QUrl.fromLocalFile(
        os.path.join(images, "logo.svg")
    ).toString()
    expected_import_url = main.QUrl.fromLocalFile(
        os.path.join(css_dir, "extra.css")
    ).toString()
    assert expected_image_url in window.web_view.last_html
    assert expected_import_url in window.web_view.last_html
    assert '<script src="static/js/script.js"></script>' in window.web_view.last_html
    assert "<script></script>" not in window.web_view.last_html




def test_preview_renders_jinja_include_from_application_directory(
    qtbot, monkeypatch, tmp_path
):
    window = make_window(qtbot, monkeypatch, tmp_path)
    monkeypatch.setattr(main, "__file__", str(tmp_path / "main.py"))
    (tmp_path / "included-fragment.html").write_text(
        "<section>{{ video.title }}</section>", encoding="utf-8"
    )
    monkeypatch.setattr(
        window, "_get_preview_data",
        lambda: {"video": {"title": "Included title"}, "comments": []},
    )
    window.html_editor.setPlainText(
        "{% include 'included-fragment.html' %}"
    )
    window.preview_timer.stop()

    window._do_update_preview()

    assert "<section>Included title</section>" in window.web_view.last_html


def test_preview_removes_footer_and_preserves_surrounding_content(
    qtbot, monkeypatch, tmp_path
):
    window = make_window(qtbot, monkeypatch, tmp_path)
    window.html_editor.setPlainText(
        "<main>Keep before</main>"
        "<footer>Copyright notice</footer>"
        "<p>Keep after</p>"
    )

    window._do_update_preview()

    assert "<main>Keep before</main>" in window.web_view.last_html
    assert "<p>Keep after</p>" in window.web_view.last_html
    assert "<footer>" not in window.web_view.last_html
    assert "Copyright notice" not in window.web_view.last_html


def test_checkbox_settings_are_saved_when_window_closes(qtbot, monkeypatch, tmp_path):
    source_root = appconfig.BASE_DIRPATH
    shutil.copytree(os.path.join(source_root, "default"), str(tmp_path / "default"))
    shutil.copy2(os.path.join(source_root, "config.json"), str(tmp_path / "config.json"))

    monkeypatch.setattr(main, "__file__", str(tmp_path / "main.py"))
    monkeypatch.setattr(appconfig, "BASE_DIRPATH", str(tmp_path))
    monkeypatch.setattr(
        appconfig, "APPDATA_DIRPATH",
        str(tmp_path / "PagerTemplateMaker_appdata"),
    )
    window = make_window(qtbot, monkeypatch, tmp_path)
    window.checkbox_video_description.setChecked(False)

    window.close()

    settings_path = (
        tmp_path / "test_appdata" / "settings.json"
    )
    with open(str(settings_path), "r", encoding="utf-8") as stream:
        saved = json.load(stream)
    assert saved["video_description"] is False
    with open(str(tmp_path / "config.json"), "r", encoding="utf-8") as stream:
        assert json.load(stream)["video_description"] is True


def test_failed_settings_migration_is_not_overwritten_on_window_close(
    qtbot, monkeypatch, tmp_path
):
    appdata = tmp_path / "test_appdata"
    appdata.mkdir()
    settings_path = appdata / "settings.json"
    original = {"comment_text": False, "future_setting": "keep"}
    settings_path.write_text(json.dumps(original), encoding="utf-8")

    def fail_atomic_write(self, path, data):
        raise OSError("simulated migration write failure")

    monkeypatch.setattr(
        main.StandardFileIOBackend, "write_json_atomic", fail_atomic_write
    )
    monkeypatch.setattr(
        main.QMessageBox, "warning", lambda *args: None
    )
    monkeypatch.setattr(appconfig, "APPDATA_DIRPATH", str(appdata))
    window = make_window(qtbot, monkeypatch, tmp_path)

    assert window.checkbox_comment_text.isChecked() is False
    assert window.settings_manager.save_blocked is True

    window.close()

    with open(str(settings_path), "r", encoding="utf-8") as stream:
        assert json.load(stream) == original



def test_settings_read_failure_is_not_overwritten_on_window_close(
    qtbot, monkeypatch, tmp_path
):
    appdata = tmp_path / "test_appdata"
    appdata.mkdir()
    settings_path = appdata / "settings.json"
    original_text = '{"video_description": false, "future_setting": "keep"}'
    settings_path.write_text(original_text, encoding="utf-8")

    original_read_json = main.StandardFileIOBackend.read_json

    def fail_user_settings_read(self, path):
        if os.path.normcase(os.path.abspath(path)) == os.path.normcase(
            os.path.abspath(str(settings_path))
        ):
            raise PermissionError("simulated settings read failure")
        return original_read_json(self, path)

    monkeypatch.setattr(
        main.StandardFileIOBackend, "read_json", fail_user_settings_read
    )
    monkeypatch.setattr(main.QMessageBox, "warning", lambda *args: None)
    monkeypatch.setattr(appconfig, "APPDATA_DIRPATH", str(appdata))
    window = make_window(qtbot, monkeypatch, tmp_path)

    assert window.settings_manager.save_blocked is True

    window.close()

    assert settings_path.read_text(encoding="utf-8") == original_text



def test_close_retries_settings_save_after_transient_failure(
    qtbot, monkeypatch, tmp_path
):
    window = make_window(qtbot, monkeypatch, tmp_path)
    save_attempts = []

    def save_settings():
        save_attempts.append(True)
        return len(save_attempts) > 1

    monkeypatch.setattr(window, "save_settings", save_settings)
    monkeypatch.setattr(
        window, "_ask_close_after_settings_save_failure", lambda: "retry"
    )

    assert window.close() is True
    assert len(save_attempts) == 2


def test_close_can_discard_unsaved_settings_after_save_failure(
    qtbot, monkeypatch, tmp_path
):
    window = make_window(qtbot, monkeypatch, tmp_path)
    save_attempts = []
    monkeypatch.setattr(
        window, "save_settings",
        lambda: save_attempts.append(True) and False,
    )
    monkeypatch.setattr(
        window, "_ask_close_after_settings_save_failure", lambda: "discard"
    )

    assert window.close() is True
    assert len(save_attempts) == 1


def test_close_is_cancelled_when_user_does_not_choose_discard_or_retry(
    qtbot, monkeypatch, tmp_path
):
    window = make_window(qtbot, monkeypatch, tmp_path)
    save_attempts = []
    monkeypatch.setattr(
        window, "save_settings",
        lambda: save_attempts.append(True) and False,
    )
    monkeypatch.setattr(
        window, "_ask_close_after_settings_save_failure", lambda: "cancel"
    )

    assert window.close() is False
    assert len(save_attempts) == 1


def test_close_does_not_retry_when_settings_are_blocked_for_file_protection(
    qtbot, monkeypatch, tmp_path
):
    window = make_window(qtbot, monkeypatch, tmp_path)
    window.settings_manager.save_blocked = True

    def unexpected_save():
        raise AssertionError("blocked settings must not be saved on close")

    monkeypatch.setattr(window, "save_settings", unexpected_save)

    assert window.close() is True


def test_close_retries_real_settings_save_after_transient_atomic_write_failure(
    qtbot, monkeypatch, tmp_path
):
    appdata = tmp_path / "test_appdata"
    appdata.mkdir()
    settings_path = appdata / "settings.json"

    with open(os.path.join(appconfig.BASE_DIRPATH, "config.json"), "r", encoding="utf-8") as stream:
        defaults = json.load(stream)
    original_settings = dict(defaults)
    original_settings["future_setting"] = {"preserve": True}
    settings_path.write_text(
        json.dumps(original_settings), encoding="utf-8"
    )

    original_atomic_write = main.StandardFileIOBackend.write_json_atomic
    write_attempts = []
    selected_buttons = []

    def fail_once_then_write(self, path, data):
        write_attempts.append(path)
        if len(write_attempts) == 1:
            raise OSError("simulated transient atomic write failure")
        return original_atomic_write(self, path, data)

    def choose_retry_button(dialog):
        for button in dialog.buttons():
            if button.text() == "再試行":
                selected_buttons.append(button.text())
                button.click()
                return 0
        raise AssertionError("retry button was not present in the close dialog")

    monkeypatch.setattr(appconfig, "APPDATA_DIRPATH", str(appdata))
    monkeypatch.setattr(
        main.StandardFileIOBackend,
        "write_json_atomic",
        fail_once_then_write,
    )
    monkeypatch.setattr(main.QMessageBox, "warning", lambda *args: None)
    monkeypatch.setattr(main.QMessageBox, "exec_", choose_retry_button)

    window = make_window(qtbot, monkeypatch, tmp_path)
    assert window.settings_manager.save_blocked is False
    window.checkbox_video_description.setChecked(False)

    assert window.close() is True

    assert len(write_attempts) == 2
    assert selected_buttons == ["再試行"]
    with open(str(settings_path), "r", encoding="utf-8") as stream:
        saved_settings = json.load(stream)
    assert saved_settings["video_description"] is False
    assert saved_settings["future_setting"] == {"preserve": True}



def test_first_run_settings_creation_failure_can_retry_on_close(
    qtbot, monkeypatch, tmp_path
):
    appdata = tmp_path / "test_appdata"
    settings_path = appdata / "settings.json"
    original_atomic_write = main.StandardFileIOBackend.write_json_atomic
    write_attempts = []
    warnings = []
    selected_buttons = []

    def fail_twice_then_write(self, path, data):
        write_attempts.append(path)
        if len(write_attempts) <= 2:
            raise OSError("simulated transient first-run settings write failure")
        return original_atomic_write(self, path, data)

    def choose_retry_button(dialog):
        for button in dialog.buttons():
            if button.text() == "再試行":
                selected_buttons.append(button.text())
                button.click()
                return 0
        raise AssertionError("retry button was not present in the close dialog")

    monkeypatch.setattr(appconfig, "APPDATA_DIRPATH", str(appdata))
    monkeypatch.setattr(
        main.StandardFileIOBackend,
        "write_json_atomic",
        fail_twice_then_write,
    )
    monkeypatch.setattr(
        main.QMessageBox, "warning",
        lambda *args: warnings.append(args[2] if len(args) > 2 else ""),
    )
    monkeypatch.setattr(main.QMessageBox, "exec_", choose_retry_button)

    window = make_window(qtbot, monkeypatch, tmp_path)

    assert window.settings_manager.save_blocked is False
    assert not settings_path.exists()
    assert any("終了時に保存を再試行します" in message for message in warnings)

    window.checkbox_video_description.setChecked(False)

    assert window.close() is True

    assert len(write_attempts) == 3
    assert selected_buttons == ["再試行"]
    assert settings_path.exists()
    with open(str(settings_path), "r", encoding="utf-8") as stream:
        saved_settings = json.load(stream)
    assert saved_settings["video_description"] is False
    assert window.settings_manager.last_error is None

def test_settings_operation_logs_redact_paths_and_keep_event_names(
    qtbot, monkeypatch, tmp_path
):
    window = make_window(qtbot, monkeypatch, tmp_path)
    messages = []
    monkeypatch.setattr(main.logmessages, "info", messages.append)

    window.load_settings()
    assert window.save_settings() is True

    assert "[SETTINGS] event=load_complete" in messages
    assert "[SETTINGS] event=save_complete" in messages
    assert str(tmp_path) not in "\\n".join(messages)


def test_settings_failure_logs_keep_exception_type_without_path(
    qtbot, monkeypatch, tmp_path
):
    window = make_window(qtbot, monkeypatch, tmp_path)
    messages = []
    monkeypatch.setattr(
        main.logmessages, "error", messages.append
    )
    monkeypatch.setattr(main.QMessageBox, "warning", lambda *args: None)

    class FailingConfigStore:
        def load_settings(self, defaults):
            raise PermissionError("cannot read {}".format(tmp_path / "settings.json"))

        def save_settings(self, settings):
            raise OSError("cannot write {}".format(tmp_path / "settings.json"))

    window.config_store = FailingConfigStore()
    window.load_settings()
    assert window.save_settings() is False

    combined = "\\n".join(messages)
    assert "[SETTINGS] event=load_failed error=PermissionError" in combined
    assert "[SETTINGS] event=save_failed error=OSError" in combined
    assert str(tmp_path) not in combined

