"""GUI integration tests for injected file and configuration adapters."""

import os

import main
from modules.foundation.app_adapters import FileIOAdapter, ConfigStoreAdapter
from modules.foundation.legacy_backends import StandardFileIOBackend


class FakeWebView(main.QWidget):
    def setHtml(self, html, base_url=None):
        self.last_html = html
        self.last_base_url = base_url


class RecordingFileBackend:
    def __init__(self):
        self.backend = StandardFileIOBackend()
        self.calls = []

    def __getattr__(self, name):
        operation = getattr(self.backend, name)

        def recorded(*args, **kwargs):
            self.calls.append((name, args))
            return operation(*args, **kwargs)

        return recorded


class RecordingConfigBackend:
    def __init__(self):
        self.calls = []
        self.settings = None

    def load_settings(self, namespace, defaults):
        self.calls.append(("load_settings", namespace, defaults))
        return dict(self.settings if self.settings is not None else defaults)

    def save_settings(self, namespace, settings):
        self.calls.append(("save_settings", namespace, dict(settings)))
        self.settings = dict(settings)


def make_window(qtbot, monkeypatch):
    monkeypatch.setattr(main, "QWebEngineView", FakeWebView)
    file_backend = RecordingFileBackend()
    config_backend = RecordingConfigBackend()
    window = main.TemplateDesignerApp(
        file_io=FileIOAdapter(file_backend),
        config_store=ConfigStoreAdapter(config_backend),
    )
    qtbot.addWidget(window)
    window.preview_timer.stop()
    return window, file_backend, config_backend


def test_gui_uses_injected_adapters_for_initial_content_settings_and_file_loads(
    qtbot, monkeypatch, tmp_path
):
    window, file_backend, config_backend = make_window(qtbot, monkeypatch)

    default_dir = os.path.join(os.path.dirname(main.__file__), "default")
    assert ("read_text", (os.path.join(default_dir, "pager-template.html"),)) in file_backend.calls
    assert ("read_text", (os.path.join(default_dir, "style.css"),)) in file_backend.calls
    assert config_backend.calls[0][0:2] == ("load_settings", "template_designer")

    html_path = tmp_path / "selected.html"
    css_path = tmp_path / "selected.css"
    html_path.write_text("<main>Selected HTML</main>", encoding="utf-8")
    css_path.write_text("main { color: teal; }", encoding="utf-8")

    selected = [str(html_path), str(css_path)]
    monkeypatch.setattr(
        main.QFileDialog, "getOpenFileName",
        lambda *args: (selected.pop(0), "All Files (*)"),
    )

    window.load_html()
    window.load_css()

    assert window.html_editor.toPlainText() == "<main>Selected HTML</main>"
    assert window.css_editor.toPlainText() == "main { color: teal; }"
    assert ("read_text", (str(html_path),)) in file_backend.calls
    assert ("read_text", (str(css_path),)) in file_backend.calls

    window.save_settings()
    assert config_backend.calls[-1][0:2] == ("save_settings", "template_designer")
    assert config_backend.settings == window.get_settings()



def test_normal_preview_json_reads_use_injected_file_adapter(qtbot, monkeypatch):
    window, file_backend, _ = make_window(qtbot, monkeypatch)

    json_reads = [
        args[0] for name, args in file_backend.calls if name == "read_json"
    ]
    default_reads = [
        path for path in json_reads
        if os.path.dirname(path).endswith("default")
    ]
    assert len(default_reads) == 3


def test_bundle_overwrite_confirmation_uses_injected_exists(qtbot, monkeypatch):
    window, file_backend, _ = make_window(qtbot, monkeypatch)
    target = os.path.join(
        os.path.dirname(main.__file__),
        "custom_template_output",
        "Existing_commentspager_template",
    )
    exists_calls = []

    original_exists = file_backend.backend.exists

    def fake_exists(path):
        exists_calls.append(path)
        if path == target:
            return True
        return original_exists(path)

    file_backend.backend.exists = fake_exists
    monkeypatch.setattr(
        main.QInputDialog, "getText", lambda *args: ("Existing", True)
    )
    monkeypatch.setattr(
        main.QMessageBox, "question", lambda *args: main.QMessageBox.No
    )

    window.save_template_bundle_dialog()

    assert target in exists_calls


def test_gui_preserves_falsey_injected_settings_manager(qtbot, monkeypatch):
    monkeypatch.setattr(main, "QWebEngineView", FakeWebView)

    class FalseySettingsManager:
        last_error = None
        save_blocked = False

        def __bool__(self):
            return False

        def load_settings(self, namespace, defaults):
            return dict(defaults)

        def save_settings(self, namespace, settings):
            return None

    manager = FalseySettingsManager()
    window = main.TemplateDesignerApp(settings_manager_instance=manager)
    qtbot.addWidget(window)
    window.preview_timer.stop()

    assert window.settings_manager is manager


def test_falsey_settings_manager_protects_blocked_settings_on_close(qtbot, monkeypatch):
    monkeypatch.setattr(main, "QWebEngineView", FakeWebView)

    class FalseySettingsManager:
        last_error = None
        save_blocked = True

        def __bool__(self):
            return False

        def load_settings(self, namespace, defaults):
            return dict(defaults)

        def save_settings(self, namespace, settings):
            raise AssertionError("blocked settings must not be saved")

    window = main.TemplateDesignerApp(settings_manager_instance=FalseySettingsManager())
    qtbot.addWidget(window)
    window.preview_timer.stop()

    class Event:
        accepted = False

        def accept(self):
            self.accepted = True

    event = Event()
    window.closeEvent(event)

    assert event.accepted is True


def test_gui_preserves_falsey_injected_file_adapter(qtbot, monkeypatch):
    monkeypatch.setattr(main, "QWebEngineView", FakeWebView)
    backend = RecordingFileBackend()

    class FalseyFileIOAdapter(FileIOAdapter):
        def __bool__(self):
            return False

    window = main.TemplateDesignerApp(
        file_io=FalseyFileIOAdapter(backend),
        config_store=ConfigStoreAdapter(RecordingConfigBackend()),
    )
    qtbot.addWidget(window)
    window.preview_timer.stop()

    assert any(name == "read_text" for name, _ in backend.calls)
    assert any(name == "read_json" for name, _ in backend.calls)

