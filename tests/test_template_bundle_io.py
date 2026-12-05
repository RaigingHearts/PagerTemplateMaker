import os
import tempfile
import unittest
from unittest import mock

from modules.templates import template_bundle
from modules.foundation.app_adapters import FileIOAdapter
from modules.foundation.legacy_backends import StandardFileIOBackend
from modules.templates.template_bundle import load_template_bundle


class RecordingFileIOBackend(StandardFileIOBackend):
    def __init__(self):
        self.calls = []

    def is_dir(self, path):
        self.calls.append(("is_dir", path))
        return super().is_dir(path)

    def is_file(self, path):
        self.calls.append(("is_file", path))
        return super().is_file(path)

    def read_text(self, path):
        self.calls.append(("read_text", path))
        return super().read_text(path)


class FalseyFileIOAdapter(FileIOAdapter):
    def __bool__(self):
        return False


class TemplateBundleFileIOTests(unittest.TestCase):
    def test_load_uses_injected_file_io_for_checks_and_text_reads(self):
        with tempfile.TemporaryDirectory() as root:
            bundle = os.path.join(root, "Design_commentspager_template")
            css_dir = os.path.join(bundle, "static", "css")
            os.makedirs(css_dir)
            html_path = os.path.join(bundle, "template.html")
            css_path = os.path.join(css_dir, "style.css")
            with open(html_path, "w", encoding="utf-8", newline="") as stream:
                stream.write("<p>HTML</p>")
            with open(css_path, "w", encoding="utf-8", newline="") as stream:
                stream.write("p {}")

            backend = RecordingFileIOBackend()
            file_io = FileIOAdapter(backend)

            html, css, static = load_template_bundle(bundle, file_io=file_io)

            self.assertEqual(html, "<p>HTML</p>")
            self.assertEqual(css, "p {}")
            self.assertEqual(static, os.path.join(bundle, "static"))
            self.assertIn(("is_dir", bundle), backend.calls)
            self.assertIn(("is_file", html_path), backend.calls)
            self.assertIn(("read_text", html_path), backend.calls)
            self.assertIn(("is_file", css_path), backend.calls)
            self.assertIn(("read_text", css_path), backend.calls)
            self.assertIn(("is_dir", os.path.join(bundle, "static")), backend.calls)

    def test_load_uses_falsey_injected_file_io_adapter(self):
        with tempfile.TemporaryDirectory() as bundle:
            html_path = os.path.join(bundle, "template.html")
            with open(html_path, "w", encoding="utf-8") as stream:
                stream.write("<p>HTML</p>")

            backend = RecordingFileIOBackend()
            file_io = FalseyFileIOAdapter(backend)

            self.assertFalse(bool(file_io))
            html, css, static = load_template_bundle(bundle, file_io=file_io)

            self.assertEqual(html, "<p>HTML</p>")
            self.assertEqual(css, "")
            self.assertIsNone(static)
            self.assertIn(("read_text", html_path), backend.calls)

    def test_load_without_injected_adapter_uses_default_file_io_backend(self):
        with tempfile.TemporaryDirectory() as bundle:
            html_path = os.path.join(bundle, "template.html")
            with open(html_path, "w", encoding="utf-8") as stream:
                stream.write("<p>HTML</p>")

            backend = RecordingFileIOBackend()
            with mock.patch.object(template_bundle, "StandardFileIOBackend", return_value=backend):
                html, css, static = load_template_bundle(bundle)

            self.assertEqual(html, "<p>HTML</p>")
            self.assertEqual(css, "")
            self.assertIsNone(static)
            self.assertIn(("read_text", html_path), backend.calls)

    def test_load_keeps_missing_css_optional_with_injected_file_io(self):
        with tempfile.TemporaryDirectory() as bundle:
            html_path = os.path.join(bundle, "template.html")
            with open(html_path, "w", encoding="utf-8") as stream:
                stream.write("<p>HTML</p>")

            file_io = FileIOAdapter(RecordingFileIOBackend())
            html, css, static = load_template_bundle(bundle, file_io=file_io)

            self.assertEqual(html, "<p>HTML</p>")
            self.assertEqual(css, "")
            self.assertIsNone(static)


if __name__ == "__main__":
    unittest.main()
