"""Tests for developer defaults and per-user settings persistence."""
import json
import os

import pytest

import logmessages
from legacy_backends import StandardFileIOBackend
from settingsmanager import SettingsManager


@pytest.fixture(autouse=True)
def quiet_logging(monkeypatch):
    for level in ("debug", "info", "warning", "error", "critical"):
        monkeypatch.setattr(logmessages, level, lambda *args, **kwargs: None)


def make_manager(tmp_path):
    defaults_path = str(tmp_path / "config.json")
    user_path = str(tmp_path / "PagerTemplateMaker_appdata" / "settings.json")
    defaults = {"video_description": True, "comment_text": True}
    with open(defaults_path, "w", encoding="utf-8") as stream:
        json.dump(defaults, stream)
    manager = SettingsManager(StandardFileIOBackend(), defaults_path, user_path)
    return manager, defaults_path, user_path, defaults


def read_json(path):
    with open(path, "r", encoding="utf-8") as stream:
        return json.load(stream)


def test_first_run_creates_user_settings_from_read_only_defaults(tmp_path):
    manager, defaults_path, user_path, defaults = make_manager(tmp_path)

    loaded = manager.load_settings("template_designer", {})

    assert loaded == defaults
    assert read_json(user_path) == defaults
    assert read_json(defaults_path) == defaults


def test_user_values_override_defaults_and_new_defaults_are_added(tmp_path):
    manager, defaults_path, user_path, defaults = make_manager(tmp_path)
    os.makedirs(os.path.dirname(user_path))
    with open(user_path, "w", encoding="utf-8") as stream:
        json.dump({"comment_text": False, "custom_option": "kept"}, stream)

    loaded = manager.load_settings("template_designer", {})

    assert loaded == {
        "video_description": True,
        "comment_text": False,
        "custom_option": "kept",
    }
    assert read_json(user_path) == loaded
    assert read_json(defaults_path) == defaults


def test_save_preserves_settings_not_managed_by_current_gui(tmp_path):
    manager, _, user_path, _ = make_manager(tmp_path)
    os.makedirs(os.path.dirname(user_path))
    with open(user_path, "w", encoding="utf-8") as stream:
        json.dump({"video_description": True, "future_setting": "retain"}, stream)
    manager.load_settings("template_designer", {})

    manager.save_settings("template_designer", {"video_description": False})

    assert read_json(user_path) == {
        "video_description": False,
        "comment_text": True,
        "future_setting": "retain",
    }


def test_invalid_user_json_is_preserved_and_blocks_automatic_save(tmp_path):
    manager, _, user_path, defaults = make_manager(tmp_path)
    os.makedirs(os.path.dirname(user_path))
    original = '{"video_description": true, broken'
    with open(user_path, "w", encoding="utf-8") as stream:
        stream.write(original)

    loaded = manager.load_settings("template_designer", {})

    assert loaded == defaults
    assert manager.save_blocked is True
    assert manager.last_error is not None
    with open(user_path, "r", encoding="utf-8") as stream:
        assert stream.read() == original
    with pytest.raises(RuntimeError):
        manager.save_settings("template_designer", {"video_description": False})
    with open(user_path, "r", encoding="utf-8") as stream:
        assert stream.read() == original


def test_non_object_user_json_is_preserved_and_blocks_save(tmp_path):
    manager, _, user_path, defaults = make_manager(tmp_path)
    os.makedirs(os.path.dirname(user_path))
    with open(user_path, "w", encoding="utf-8") as stream:
        json.dump(["not", "an", "object"], stream)

    assert manager.load_settings("template_designer", {}) == defaults
    assert manager.save_blocked is True
    assert read_json(user_path) == ["not", "an", "object"]


def test_atomic_json_write_keeps_original_when_replace_fails(tmp_path, monkeypatch):
    backend = StandardFileIOBackend()
    path = str(tmp_path / "settings.json")
    with open(path, "w", encoding="utf-8") as stream:
        stream.write('{"original": true}')

    def fail_replace(source, destination):
        raise OSError("simulated replace failure")

    monkeypatch.setattr(os, "replace", fail_replace)
    with pytest.raises(OSError):
        backend.write_json_atomic(path, {"replacement": True})

    with open(path, "r", encoding="utf-8") as stream:
        assert stream.read() == '{"original": true}'
    assert not list(tmp_path.glob("*.tmp"))
