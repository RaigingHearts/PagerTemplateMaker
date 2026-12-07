"""Tests for the generic JSON file reader."""
import json

import pytest

from modules.foundation.json_reader import read_json_file


@pytest.mark.parametrize(
    "raw, expected",
    [
        ('{"name": "sample", "items": [1, 2]}', {"name": "sample", "items": [1, 2]}),
        ("null", None),
        ("[]", []),
        ("{}", {}),
        ('""', ""),
        ("0", 0),
        ("false", False),
    ],
)
def test_returns_decoded_json_value(tmp_path, raw, expected):
    path = tmp_path / "sample.json"
    path.write_text(raw, encoding="utf-8")
    assert read_json_file(path) == expected


def test_reads_utf8(tmp_path):
    path = tmp_path / "japanese.json"
    path.write_text('{"message": "日本語"}', encoding="utf-8")
    assert read_json_file(path) == {"message": "日本語"}


def test_read_json_uses_falsey_injected_file_io_adapter():
    class FalseyFileIO:
        def __init__(self):
            self.calls = []

        def __bool__(self):
            return False

        def read_json(self, path):
            self.calls.append(path)
            return {"injected": True}

    file_io = FalseyFileIO()

    assert read_json_file("injected.json", file_io=file_io) == {"injected": True}
    assert file_io.calls == ["injected.json"]


def test_missing_file_propagates_file_not_found(tmp_path):
    with pytest.raises(FileNotFoundError):
        read_json_file(tmp_path / "missing.json")


@pytest.mark.parametrize("raw", ["", "{", '{"key": }', "not-json"])
def test_invalid_json_propagates_decode_error(tmp_path, raw):
    path = tmp_path / "invalid.json"
    path.write_text(raw, encoding="utf-8")
    with pytest.raises(json.JSONDecodeError):
        read_json_file(path)


def test_invalid_utf8_propagates_decode_error(tmp_path):
    path = tmp_path / "invalid-encoding.json"
    path.write_bytes(b"\xff")
    with pytest.raises(UnicodeDecodeError):
        read_json_file(path)
