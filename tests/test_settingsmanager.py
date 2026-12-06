"""Tests for developer defaults and per-user settings persistence."""
import json
import os

import pytest

from modules.foundation import logmessages
from modules.foundation.legacy_backends import StandardFileIOBackend
from modules.foundation.settingsmanager import SettingsManager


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


def test_failed_default_migration_preserves_user_file_and_blocks_save(
    tmp_path, monkeypatch
):
    manager, _, user_path, _ = make_manager(tmp_path)
    os.makedirs(os.path.dirname(user_path))
    original = {"comment_text": False, "future_setting": "keep"}
    with open(user_path, "w", encoding="utf-8") as stream:
        json.dump(original, stream)

    def fail_write(path, data):
        raise OSError("simulated migration write failure")

    monkeypatch.setattr(manager._file_io, "write_json_atomic", fail_write)

    loaded = manager.load_settings("template_designer", {})

    assert loaded["video_description"] is True
    assert loaded["comment_text"] is False
    assert loaded["future_setting"] == "keep"
    assert manager._settings == original
    assert manager.save_blocked is True
    assert isinstance(manager.last_error, OSError)
    with open(user_path, "r", encoding="utf-8") as stream:
        assert json.load(stream) == original
    with pytest.raises(RuntimeError):
        manager.save_settings("template_designer", {"video_description": False})
    with open(user_path, "r", encoding="utf-8") as stream:
        assert json.load(stream) == original


@pytest.mark.parametrize(
    "defaults_content",
    [None, "{broken", '["not", "an", "object"]'],
    ids=["missing", "malformed-json", "non-object-json"],
)
def test_unavailable_defaults_do_not_persist_fallback_values(
    tmp_path, defaults_content
):
    manager, defaults_path, user_path, _ = make_manager(tmp_path)
    if defaults_content is None:
        os.remove(defaults_path)
    else:
        with open(defaults_path, "w", encoding="utf-8") as stream:
            stream.write(defaults_content)

    loaded = manager.load_settings("template_designer", {
        "video_description": True,
        "comment_text": True,
    })

    assert loaded == {"video_description": True, "comment_text": True}
    assert manager.defaults_loaded is False
    assert manager.save_blocked is True
    assert not os.path.exists(user_path)


@pytest.mark.parametrize(
    "defaults_content",
    [None, "{broken", '["not", "an", "object"]'],
    ids=["missing", "malformed-json", "non-object-json"],
)
def test_existing_user_settings_are_preserved_until_defaults_recover(
    tmp_path, defaults_content
):
    manager, defaults_path, user_path, defaults = make_manager(tmp_path)
    os.makedirs(os.path.dirname(user_path))
    original = {"comment_text": False, "custom_option": "keep"}
    with open(user_path, "w", encoding="utf-8") as stream:
        json.dump(original, stream)
    if defaults_content is None:
        os.remove(defaults_path)
    else:
        with open(defaults_path, "w", encoding="utf-8") as stream:
            stream.write(defaults_content)

    loaded = manager.load_settings("template_designer", {
        "video_description": True,
        "comment_text": True,
    })

    assert loaded["comment_text"] is False
    assert loaded["video_description"] is True
    assert manager.save_blocked is True
    with open(user_path, "r", encoding="utf-8") as stream:
        assert json.load(stream) == original

    with open(defaults_path, "w", encoding="utf-8") as stream:
        json.dump(defaults, stream)
    recovered = manager.load_settings("template_designer", {})

    assert manager.defaults_loaded is True
    assert manager.save_blocked is False
    assert recovered == {
        "video_description": True,
        "comment_text": False,
        "custom_option": "keep",
    }
    with open(user_path, "r", encoding="utf-8") as stream:
        assert json.load(stream) == recovered



@pytest.mark.parametrize("exists_behavior", ["false", "raises"])
def test_existing_user_settings_are_loaded_without_exists_check(
    tmp_path, monkeypatch, exists_behavior
):
    manager, _, user_path, _ = make_manager(tmp_path)
    os.makedirs(os.path.dirname(user_path))
    original = {
        "video_description": True,
        "comment_text": False,
        "custom_option": "preserve",
    }
    with open(user_path, "w", encoding="utf-8") as stream:
        json.dump(original, stream)

    def unexpected_exists_check(path):
        if exists_behavior == "raises":
            raise OSError("simulated exists check failure")
        return False

    monkeypatch.setattr(manager._file_io, "exists", unexpected_exists_check)

    loaded = manager.load_settings("template_designer", {})

    assert loaded == original
    assert manager.save_blocked is False
    assert read_json(user_path) == original

@pytest.mark.parametrize(
    "failure_stage",
    ["defaults_read", "user_read", "initial_create", "defaults_migration"],
)
def test_settings_manager_logs_do_not_expose_absolute_paths(
    tmp_path, monkeypatch, failure_stage
):
    manager, defaults_path, user_path, defaults = make_manager(tmp_path)
    if failure_stage == "user_read" or failure_stage == "defaults_migration":
        os.makedirs(os.path.dirname(user_path))
        with open(user_path, "w", encoding="utf-8") as stream:
            json.dump({"comment_text": False}, stream)

    backend = manager._file_io
    original_read_json = backend.read_json
    original_write_json_atomic = backend.write_json_atomic

    def read_json(path):
        if failure_stage == "defaults_read" and path == defaults_path:
            raise OSError("cannot read {}".format(path))
        if failure_stage == "user_read" and path == user_path:
            raise PermissionError("cannot read {}".format(path))
        return original_read_json(path)

    def write_json_atomic(path, data):
        if (
            failure_stage == "initial_create" and path == user_path
        ) or (
            failure_stage == "defaults_migration" and path == user_path
        ):
            raise OSError("cannot write {}".format(path))
        return original_write_json_atomic(path, data)

    monkeypatch.setattr(backend, "read_json", read_json)
    monkeypatch.setattr(backend, "write_json_atomic", write_json_atomic)
    messages = []
    monkeypatch.setattr(
        logmessages, "error",
        lambda message, **kwargs: messages.append((message, kwargs)),
    )

    manager.load_settings("template_designer", defaults)

    assert messages
    assert str(tmp_path) not in "\\n".join(message for message, _ in messages)
    assert all("error=" in message for message, _ in messages)
    assert all(not kwargs.get("exc_info") for _, kwargs in messages)

def test_initial_settings_creation_log_does_not_expose_absolute_path(
    tmp_path, monkeypatch
):
    manager, _, _, defaults = make_manager(tmp_path)
    messages = []
    monkeypatch.setattr(logmessages, "info", messages.append)

    assert manager.load_settings("template_designer", {}) == defaults

    assert "[SETTINGS] event=initial_create_complete" in messages
    assert str(tmp_path) not in "\\n".join(messages)

