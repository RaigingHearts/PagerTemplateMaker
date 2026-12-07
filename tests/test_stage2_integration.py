"""Stage 2-C integration coverage across the Maker adapter stack and GUI."""

import json
import os
import shutil

from modules.foundation import appconfig
import main
from modules.foundation.app_adapters import ConfigStoreAdapter, FileIOAdapter
from modules.foundation.legacy_backends import StandardFileIOBackend
from modules.templates.template_bundle import save_template_bundle, load_template_bundle


class FakeWebView(main.QWidget):
    def setHtml(self, html, base_url=None):
        self.last_html = html
        self.last_base_url = base_url


class RecordingFileBackend(StandardFileIOBackend):
    def __init__(self):
        self.calls = []

    def __getattribute__(self, name):
        # Keep normal object attributes and wrap only the backend operations
        # exercised by these integration tests.
        operation_names = {
            "read_text", "write_text", "read_json", "write_json",
            "exists", "is_file", "is_dir", "list_directory",
            "ensure_directory",
        }
        value = object.__getattribute__(self, name)
        if name not in operation_names:
            return value

        def recorded(*args, **kwargs):
            object.__getattribute__(self, "calls").append((name, args))
            return value(*args, **kwargs)

        return recorded


class MemoryConfigBackend:
    def __init__(self):
        self.settings = None

    def load_settings(self, namespace, defaults):
        return dict(self.settings if self.settings is not None else defaults)

    def save_settings(self, namespace, settings):
        self.settings = dict(settings)


def patch_web_view(monkeypatch):
    monkeypatch.setattr(main, "QWebEngineView", FakeWebView)


def test_default_gui_adapter_stack_round_trips_legacy_flat_config(
    qtbot, monkeypatch, tmp_path
):
    """The default stack keeps developer defaults read-only and saves user settings separately."""
    patch_web_view(monkeypatch)
    for level in ("debug", "info", "warning", "error", "critical"):
        monkeypatch.setattr(main.logmessages, level, lambda *args, **kwargs: None)
    source_root = appconfig.BASE_DIRPATH
    source_default = os.path.join(source_root, "default")
    shutil.copytree(source_default, str(tmp_path / "default"))
    shutil.copy2(os.path.join(source_root, "config.json"), str(tmp_path / "config.json"))
    monkeypatch.setattr(main, "__file__", str(tmp_path / "main.py"))
    monkeypatch.setattr(appconfig, "BASE_DIRPATH", str(tmp_path))
    monkeypatch.setattr(appconfig, "APPDATA_DIRPATH", str(tmp_path / "PagerTemplateMaker_appdata"))

    config_path = str(tmp_path / "config.json")
    with open(config_path, "r", encoding="utf-8") as stream:
        defaults_before_save = json.load(stream)

    first = main.TemplateDesignerApp()
    qtbot.addWidget(first)
    first.preview_timer.stop()
    first.checkbox_video_title.setChecked(False)
    first.checkbox_reply_text.setChecked(False)
    expected = first.get_settings()
    first.save_settings()

    user_settings_path = os.path.join(
        str(tmp_path / "PagerTemplateMaker_appdata"), "settings.json"
    )
    with open(config_path, "r", encoding="utf-8") as stream:
        defaults_after_save = json.load(stream)
    with open(user_settings_path, "r", encoding="utf-8") as stream:
        saved = json.load(stream)

    assert saved == expected
    assert defaults_after_save == defaults_before_save
    assert "template_designer" not in saved

    second = main.TemplateDesignerApp()
    qtbot.addWidget(second)
    second.preview_timer.stop()
    assert second.get_settings() == expected


def test_japanese_template_bundle_round_trips_through_file_adapter(tmp_path):
    """Japanese HTML/CSS content survives bundle persistence and adapter reads."""
    html = "<main>佐渡のコメントページ</main>\n"
    css = "main::after { content: 'こんにちは'; }\n"
    bundle = save_template_bundle(
        str(tmp_path), "日本語デザイン", html, css
    )

    file_io = FileIOAdapter(StandardFileIOBackend())
    loaded_html, loaded_css, static_source = load_template_bundle(
        bundle, file_io=file_io
    )

    assert loaded_html == html
    assert loaded_css == css
    assert static_source == os.path.join(bundle, "static")


def test_gui_bundle_dialog_reads_through_injected_file_adapter(
    qtbot, monkeypatch, tmp_path
):
    """The GUI bundle action uses the injected adapter through to file reads."""
    patch_web_view(monkeypatch)
    file_backend = RecordingFileBackend()
    file_io = FileIOAdapter(file_backend)
    config_store = ConfigStoreAdapter(MemoryConfigBackend())
    window = main.TemplateDesignerApp(
        file_io=file_io, config_store=config_store
    )
    qtbot.addWidget(window)
    window.preview_timer.stop()

    bundle = save_template_bundle(
        str(tmp_path), "Injected", "<main>読込確認</main>",
        "main { color: teal; }",
    )
    monkeypatch.setattr(
        main.QFileDialog, "getExistingDirectory",
        lambda *args: bundle,
    )

    window.load_bundle_button.click()

    html_path = os.path.join(bundle, "template.html")
    css_path = os.path.join(bundle, "static", "css", "style.css")
    assert window.html_editor.toPlainText() == "<main>読込確認</main>"
    assert window.css_editor.toPlainText() == "main { color: teal; }"
    assert ("is_dir", (bundle,)) in file_backend.calls
    assert ("is_file", (html_path,)) in file_backend.calls
    assert ("read_text", (html_path,)) in file_backend.calls
    assert ("is_file", (css_path,)) in file_backend.calls
    assert ("read_text", (css_path,)) in file_backend.calls
