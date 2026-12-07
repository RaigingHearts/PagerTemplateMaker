import os
import tempfile
import unittest
from types import SimpleNamespace

from modules.templates import template_bundle
from modules.templates.template_bundle import TEMPLATE_SUFFIX, build_bundle_name, load_template_bundle, save_template_bundle


class TemplateBundleNameTests(unittest.TestCase):
    def test_appends_suffix_once(self):
        self.assertEqual(build_bundle_name("MyDesign"), "MyDesign" + TEMPLATE_SUFFIX)
        self.assertEqual(build_bundle_name("MyDesign" + TEMPLATE_SUFFIX), "MyDesign" + TEMPLATE_SUFFIX)

    def test_removes_repeated_suffixes_before_appending_once(self):
        repeated = "MyDesign" + TEMPLATE_SUFFIX + TEMPLATE_SUFFIX
        self.assertEqual(build_bundle_name(repeated), "MyDesign" + TEMPLATE_SUFFIX)

    def test_rejects_invalid_windows_path_characters(self):
        for name in ("bad/name", "bad\\name", "bad:name", "bad*name"):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    build_bundle_name(name)

    def test_rejects_reserved_names_and_empty_names(self):
        for name in ("", "   ", "CON", "..", "trailing."):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    build_bundle_name(name)


class TemplateBundlePersistenceTests(unittest.TestCase):
    def test_saves_html_css_and_preserves_static_hierarchy(self):
        with tempfile.TemporaryDirectory() as root:
            source_static = os.path.join(root, "source", "static")
            os.makedirs(os.path.join(source_static, "images"))
            with open(os.path.join(source_static, "images", "logo.svg"), "w", encoding="utf-8") as stream:
                stream.write("<svg/>")
            output_root = os.path.join(root, "output")
            saved = save_template_bundle(output_root, "Design", "<h1>hello</h1>", "body { color: red; }", static_source=source_static)
            with open(os.path.join(saved, "template.html"), "r", encoding="utf-8") as stream:
                self.assertEqual(stream.read(), "<h1>hello</h1>")
            with open(os.path.join(saved, "static", "css", "style.css"), "r", encoding="utf-8") as stream:
                self.assertEqual(stream.read(), "body { color: red; }")
            self.assertTrue(os.path.isfile(os.path.join(saved, "static", "images", "logo.svg")))

    def test_save_uses_injected_file_io_for_transactional_operations(self):
        from modules.foundation.app_adapters import FileIOAdapter
        from modules.foundation.legacy_backends import StandardFileIOBackend

        class RecordingBackend(StandardFileIOBackend):
            def __init__(self):
                self.calls = []

            def write_text(self, path, content):
                self.calls.append("write_text")
                return super().write_text(path, content)

            def make_temp_directory(self, prefix, directory):
                self.calls.append("make_temp_directory")
                return super().make_temp_directory(prefix, directory)

            def rename(self, source, destination):
                self.calls.append("rename")
                return super().rename(source, destination)

            def copy_file(self, source, destination):
                self.calls.append("copy_file")
                return super().copy_file(source, destination)

        with tempfile.TemporaryDirectory() as root:
            source_static = os.path.join(root, "source", "static")
            os.makedirs(os.path.join(source_static, "images"))
            with open(os.path.join(source_static, "images", "logo.svg"), "w", encoding="utf-8") as stream:
                stream.write("<svg/>")
            output_root = os.path.join(root, "output")
            backend = RecordingBackend()

            class FalseyFileIOAdapter(FileIOAdapter):
                def __bool__(self):
                    return False

            adapter = FalseyFileIOAdapter(backend)

            save_template_bundle(
                output_root, "Design", "<p>html</p>", "p {}",
                static_source=source_static, file_io=adapter,
            )

        self.assertIn("write_text", backend.calls)
        self.assertIn("make_temp_directory", backend.calls)
        self.assertIn("copy_file", backend.calls)
        self.assertIn("rename", backend.calls)

    def test_loads_saved_bundle_for_editor_reuse(self):
        with tempfile.TemporaryDirectory() as root:
            saved = save_template_bundle(root, "Design", "<p>html</p>", "p {}")
            html, css, static = load_template_bundle(saved)
            self.assertEqual(html, "<p>html</p>")
            self.assertEqual(css, "p {}")
            self.assertTrue(os.path.isdir(static))

    def test_refuses_output_root_reparse_point(self):
        with tempfile.TemporaryDirectory() as root:
            output_root = os.path.join(root, "output")
            os.mkdir(output_root)
            original_detector = template_bundle._is_link_or_reparse_point
            try:
                template_bundle._is_link_or_reparse_point = lambda path, file_io=None: path == output_root
                with self.assertRaises(ValueError):
                    save_template_bundle(output_root, "Design", "<p>html</p>", "")
            finally:
                template_bundle._is_link_or_reparse_point = original_detector

    def test_refuses_output_root_that_is_a_file(self):
        with tempfile.TemporaryDirectory() as root:
            output_root = os.path.join(root, "output")
            with open(output_root, "w", encoding="utf-8") as stream:
                stream.write("not a directory")
            with self.assertRaises(ValueError):
                save_template_bundle(output_root, "Design", "<p>html</p>", "")

    def test_restores_original_bundle_when_stage_rename_fails(self):
        with tempfile.TemporaryDirectory() as root:
            saved = save_template_bundle(root, "Design", "original", "original-css")
            original_rename = template_bundle.os.rename
            calls = {"count": 0}

            def fail_stage_rename(source, destination):
                calls["count"] += 1
                if calls["count"] == 2:
                    raise OSError("simulated stage placement failure")
                return original_rename(source, destination)

            template_bundle.os.rename = fail_stage_rename
            try:
                with self.assertRaises(OSError):
                    save_template_bundle(
                        root, "Design", "replacement", "replacement-css",
                        overwrite=True,
                    )
            finally:
                template_bundle.os.rename = original_rename

            with open(os.path.join(saved, "template.html"), "r", encoding="utf-8") as stream:
                self.assertEqual(stream.read(), "original")
            with open(os.path.join(saved, "static", "css", "style.css"), "r", encoding="utf-8") as stream:
                self.assertEqual(stream.read(), "original-css")

    def test_existing_bundle_is_preserved_without_overwrite_permission(self):
        with tempfile.TemporaryDirectory() as root:
            saved = save_template_bundle(root, "Design", "original", "original-css")
            with self.assertRaises(FileExistsError):
                save_template_bundle(root, "Design", "replacement", "replacement-css")
            with open(os.path.join(saved, "template.html"), "r", encoding="utf-8") as stream:
                self.assertEqual(stream.read(), "original")

    def test_overwrite_replaces_bundle_contents(self):
        with tempfile.TemporaryDirectory() as root:
            saved = save_template_bundle(root, "Design", "original", "old")
            save_template_bundle(root, "Design", "replacement", "new", overwrite=True)
            with open(os.path.join(saved, "template.html"), "r", encoding="utf-8") as stream:
                self.assertEqual(stream.read(), "replacement")
            with open(os.path.join(saved, "static", "css", "style.css"), "r", encoding="utf-8") as stream:
                self.assertEqual(stream.read(), "new")

    def test_detects_windows_reparse_point_attribute(self):
        original_lstat = template_bundle.os.lstat
        original_islink = template_bundle.os.path.islink
        try:
            template_bundle.os.path.islink = lambda path: False
            template_bundle.os.lstat = lambda path: SimpleNamespace(st_file_attributes=template_bundle.FILE_ATTRIBUTE_REPARSE_POINT)
            self.assertTrue(template_bundle._is_link_or_reparse_point("mock-path"))
        finally:
            template_bundle.os.lstat = original_lstat
            template_bundle.os.path.islink = original_islink

    def test_refuses_reparse_point_static_source(self):
        with tempfile.TemporaryDirectory() as root:
            source_static = os.path.join(root, "static")
            os.mkdir(source_static)
            original_detector = template_bundle._is_link_or_reparse_point
            try:
                template_bundle._is_link_or_reparse_point = lambda path, file_io=None: path == source_static
                with self.assertRaises(ValueError):
                    save_template_bundle(root, "Design", "<p>html</p>", "", static_source=source_static)
            finally:
                template_bundle._is_link_or_reparse_point = original_detector

    def test_refuses_reparse_point_inside_static_tree(self):
        with tempfile.TemporaryDirectory() as root:
            source_static = os.path.join(root, "static")
            nested = os.path.join(source_static, "external")
            os.makedirs(nested)
            original_detector = template_bundle._is_link_or_reparse_point
            try:
                template_bundle._is_link_or_reparse_point = lambda path, file_io=None: path == nested
                with self.assertRaises(ValueError):
                    save_template_bundle(root, "Design", "<p>html</p>", "", static_source=source_static)
            finally:
                template_bundle._is_link_or_reparse_point = original_detector


if __name__ == "__main__":
    unittest.main()
