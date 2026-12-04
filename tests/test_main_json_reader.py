"""Regression tests for main.py's JSON reader integration."""

import json

import main
from types import SimpleNamespace


def test_load_json_data_delegates_to_generic_json_reader(monkeypatch):
    expected = {"items": [1, 2]}
    calls = []

    def fake_reader(path):
        calls.append(path)
        return expected

    app = SimpleNamespace(file_io=SimpleNamespace(read_json=fake_reader))

    result = main.TemplateDesignerApp.load_json_data(app, "sample.json")

    assert result is expected
    assert calls == ["sample.json"]


def test_load_json_data_returns_none_for_missing_file(monkeypatch):
    def missing_file(path):
        raise FileNotFoundError(path)

    app = SimpleNamespace(file_io=SimpleNamespace(read_json=missing_file))

    assert main.TemplateDesignerApp.load_json_data(app, "missing.json") is None


def test_load_json_data_returns_none_for_invalid_json(monkeypatch):
    def invalid_json(path):
        raise json.JSONDecodeError("invalid", "{", 0)

    logged_messages = []
    monkeypatch.setattr(
        main.logmessages,
        "error",
        lambda message, **kwargs: logged_messages.append(message),
    )
    app = SimpleNamespace(file_io=SimpleNamespace(read_json=invalid_json))

    assert main.TemplateDesignerApp.load_json_data(app, "invalid.json") is None
    assert len(logged_messages) == 1
    assert "JSON形式が不正" in logged_messages[0]
    assert "invalid.json" in logged_messages[0]


def test_load_json_data_does_not_swallow_other_io_errors(monkeypatch):
    def unreadable_file(path):
        raise PermissionError(path)

    app = SimpleNamespace(file_io=SimpleNamespace(read_json=unreadable_file))

    try:
        main.TemplateDesignerApp.load_json_data(app, "restricted.json")
    except PermissionError:
        pass
    else:
        raise AssertionError("PermissionError should propagate")
