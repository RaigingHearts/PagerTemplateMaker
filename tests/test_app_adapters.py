import unittest

from modules.foundation.app_adapters import ConfigStoreAdapter, FileIOAdapter


class FileBackend:
    def __init__(self):
        self.calls = []

    def read_text(self, path):
        self.calls.append(("read_text", path))
        return "text"

    def write_text(self, path, content):
        self.calls.append(("write_text", path, content))

    def read_json(self, path):
        self.calls.append(("read_json", path))
        return {"loaded": True}

    def write_json(self, path, data):
        self.calls.append(("write_json", path, data))

    def write_json_atomic(self, path, data):
        self.calls.append(("write_json_atomic", path, data))

    def exists(self, path):
        self.calls.append(("exists", path))
        return True

    def is_file(self, path):
        self.calls.append(("is_file", path))
        return True

    def is_dir(self, path):
        self.calls.append(("is_dir", path))
        return True

    def list_directory(self, path):
        self.calls.append(("list_directory", path))
        return ["child"]

    def ensure_directory(self, path):
        self.calls.append(("ensure_directory", path))


class ConfigBackend:
    def __init__(self):
        self.calls = []

    def load_settings(self, namespace, defaults):
        self.calls.append(("load_settings", namespace, defaults))
        return dict(defaults)

    def save_settings(self, namespace, settings):
        self.calls.append(("save_settings", namespace, settings))


class FileIOAdapterTests(unittest.TestCase):
    def test_delegates_file_operations_without_transforming_values(self):
        backend = FileBackend()
        adapter = FileIOAdapter(backend)
        payload = {"items": [1, 2]}

        self.assertEqual(adapter.read_text("sample.txt"), "text")
        adapter.write_text("sample.txt", "content")
        self.assertEqual(adapter.read_json("sample.json"), {"loaded": True})
        adapter.write_json("sample.json", payload)
        adapter.write_json_atomic("sample.json", payload)
        self.assertTrue(adapter.exists("sample.txt"))
        self.assertTrue(adapter.is_file("sample.txt"))
        self.assertTrue(adapter.is_dir("sample-dir"))
        self.assertEqual(adapter.list_directory("sample-dir"), ["child"])
        adapter.ensure_directory("sample-dir")

        self.assertEqual(
            backend.calls,
            [
                ("read_text", "sample.txt"),
                ("write_text", "sample.txt", "content"),
                ("read_json", "sample.json"),
                ("write_json", "sample.json", payload),
                ("write_json_atomic", "sample.json", payload),
                ("exists", "sample.txt"),
                ("is_file", "sample.txt"),
                ("is_dir", "sample-dir"),
                ("list_directory", "sample-dir"),
                ("ensure_directory", "sample-dir"),
            ],
        )

    def test_propagates_backend_exception(self):
        class FailingBackend(FileBackend):
            def read_text(self, path):
                raise OSError("backend failure")

        adapter = FileIOAdapter(FailingBackend())
        with self.assertRaisesRegex(OSError, "backend failure"):
            adapter.read_text("sample.txt")


class ConfigStoreAdapterTests(unittest.TestCase):
    def test_uses_maker_namespace_and_passes_defaults(self):
        backend = ConfigBackend()
        adapter = ConfigStoreAdapter(backend)
        defaults = {"comment_text": True}

        self.assertEqual(adapter.load_settings(defaults), defaults)
        self.assertEqual(
            backend.calls,
            [("load_settings", "template_designer", defaults)],
        )

    def test_save_uses_same_namespace(self):
        backend = ConfigBackend()
        adapter = ConfigStoreAdapter(backend)
        settings = {"comment_text": False}

        adapter.save_settings(settings)

        self.assertEqual(
            backend.calls,
            [("save_settings", "template_designer", settings)],
        )

    def test_namespace_can_be_overridden_for_adapter_reuse(self):
        backend = ConfigBackend()
        adapter = ConfigStoreAdapter(backend, namespace="custom")
        adapter.load_settings({})

        self.assertEqual(backend.calls[0][1], "custom")


if __name__ == "__main__":
    unittest.main()
