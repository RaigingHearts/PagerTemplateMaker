"""Regression tests for main.py's JSON reader integration."""

import json

import main


def test_load_json_data_delegates_to_generic_json_reader(monkeypatch):
    expected = {"items": [1, 2]}
    calls = []

    def fake_reader(path):
        calls.append(path)
        return expected

    monkeypatch.setattr(main, "read_json_file", fake_reader)

    result = main.TemplateDesignerApp.load_json_data(None, "sample.json")

    assert result is expected
    assert calls == ["sample.json"]


def test_load_json_data_returns_none_for_missing_file(monkeypatch):
    def missing_file(path):
        raise FileNotFoundError(path)

    monkeypatch.setattr(main, "read_json_file", missing_file)

    assert main.TemplateDesignerApp.load_json_data(None, "missing.json") is None


def test_load_json_data_returns_none_for_invalid_json(monkeypatch, capsys):
    def invalid_json(path):
        raise json.JSONDecodeError("invalid", "{", 0)

    monkeypatch.setattr(main, "read_json_file", invalid_json)

    assert main.TemplateDesignerApp.load_json_data(None, "invalid.json") is None
    assert "JSON形式が不正" in capsys.readouterr().out


def test_load_json_data_does_not_swallow_other_io_errors(monkeypatch):
    def unreadable_file(path):
        raise PermissionError(path)

    monkeypatch.setattr(main, "read_json_file", unreadable_file)

    try:
        main.TemplateDesignerApp.load_json_data(None, "restricted.json")
    except PermissionError:
        pass
    else:
        raise AssertionError("PermissionError should propagate")
