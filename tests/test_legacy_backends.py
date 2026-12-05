import json
import os
import tempfile
import unittest
from unittest import mock

from modules.foundation.app_adapters import FileIOAdapter, ConfigStoreAdapter
from modules.foundation.legacy_backends import LegacyConfigStoreBackend, StandardFileIOBackend


class StandardFileIOBackendTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.backend = StandardFileIOBackend()
        self.path = os.path.join(self.temp_dir.name, "sample.txt")

    def test_text_round_trip_uses_utf8(self):
        self.backend.write_text(self.path, "佐渡\nコメント")
        self.assertEqual(self.backend.read_text(self.path), "佐渡\nコメント")

    def test_json_round_trip(self):
        value = {"label": "日本語", "items": [1, 2]}
        self.backend.write_json(self.path, value)
        self.assertEqual(self.backend.read_json(self.path), value)
        with open(self.path, "r", encoding="utf-8") as file:
            self.assertIn('"日本語"', file.read())

    def test_atomic_json_round_trip_and_replaces_existing_file(self):
        original = {"version": 1}
        updated = {"version": 2, "label": "日本語"}
        self.backend.write_json(self.path, original)

        self.backend.write_json_atomic(self.path, updated)

        self.assertEqual(self.backend.read_json(self.path), updated)
        self.assertEqual(
            [name for name in os.listdir(self.temp_dir.name) if name.endswith(".tmp")],
            [],
        )

    def test_atomic_json_serialization_failure_preserves_original_and_cleans_temp(self):
        original = {"version": 1}
        self.backend.write_json(self.path, original)

        with self.assertRaises(TypeError):
            self.backend.write_json_atomic(self.path, {"not_serializable": object()})

        self.assertEqual(self.backend.read_json(self.path), original)
        self.assertEqual(os.listdir(self.temp_dir.name), [os.path.basename(self.path)])

    def test_atomic_json_replace_failure_preserves_original_and_cleans_temp(self):
        original = {"version": 1}
        self.backend.write_json(self.path, original)

        with mock.patch("modules.foundation.legacy_backends.os.replace", side_effect=OSError("replace failed")):
            with self.assertRaisesRegex(OSError, "replace failed"):
                self.backend.write_json_atomic(self.path, {"version": 2})

        self.assertEqual(self.backend.read_json(self.path), original)
        self.assertEqual(os.listdir(self.temp_dir.name), [os.path.basename(self.path)])

    def test_exists_and_ensure_directory(self):
        directory = os.path.join(self.temp_dir.name, "nested")
        self.assertFalse(self.backend.exists(directory))
        self.backend.ensure_directory(directory)
        self.assertTrue(self.backend.exists(directory))


class LegacyConfigStoreBackendTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.file_io = StandardFileIOBackend()
        self.path = os.path.join(self.temp_dir.name, "config.json")
        self.store = LegacyConfigStoreBackend(self.file_io, self.path)

    def test_missing_config_returns_supplied_defaults(self):
        defaults = {"feature": False}
        self.assertIs(self.store.load_settings("template_designer", defaults), defaults)

    def test_loads_existing_flat_config_but_refuses_runtime_writes(self):
        settings = {"video_title": True, "comment_text": False}
        self.file_io.write_json(self.path, settings)
        self.assertEqual(self.store.load_settings("template_designer", {}), settings)

        with self.assertRaises(RuntimeError):
            self.store.save_settings("template_designer", {"video_title": False})
        self.assertEqual(self.file_io.read_json(self.path), settings)

    def test_legacy_config_remains_flat_not_namespace_wrapped(self):
        settings = {"reply_text": True}
        self.file_io.write_json(self.path, settings)
        parsed = self.store.load_settings("template_designer", {})
        self.assertEqual(parsed, settings)
        self.assertNotIn("template_designer", parsed)

    def test_adapter_stack_can_read_developer_defaults(self):
        file_io_adapter = FileIOAdapter(self.file_io)
        backend = LegacyConfigStoreBackend(file_io_adapter, self.path)
        config_adapter = ConfigStoreAdapter(backend)
        settings = {"channel_icon": True, "comment_meta": False}
        self.file_io.write_json(self.path, settings)

        self.assertEqual(config_adapter.load_settings({}), settings)
        with self.assertRaises(RuntimeError):
            config_adapter.save_settings({"channel_icon": False})


if __name__ == "__main__":
    unittest.main()
