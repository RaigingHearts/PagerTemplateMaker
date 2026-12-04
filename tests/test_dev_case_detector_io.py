"""Integration tests for the developer detector's injected I/O boundaries."""
from pathlib import Path
import unittest

from app_adapters import FileIOAdapter
from dev_case_detector import detect_dev_cases
from json_reader import read_json_file
from legacy_backends import StandardFileIOBackend

ROOT = Path(__file__).resolve().parents[1]
DEV = ROOT / "dev"


class RecordingFileIOBackend(StandardFileIOBackend):
    def __init__(self):
        self.calls = []

    def is_dir(self, path):
        self.calls.append(("is_dir", path))
        return super().is_dir(path)

    def list_directory(self, path):
        self.calls.append(("list_directory", path))
        return super().list_directory(path)

    def is_file(self, path):
        self.calls.append(("is_file", path))
        return super().is_file(path)

    def read_json(self, path):
        self.calls.append(("read_json", path))
        return super().read_json(path)

    def is_link_or_reparse_point(self, path):
        self.calls.append(("is_link_or_reparse_point", path))
        return super().is_link_or_reparse_point(path)


class DevCaseDetectorIOTests(unittest.TestCase):
    def test_detector_uses_injected_file_io_for_filesystem_operations(self):
        backend = RecordingFileIOBackend()
        adapter = FileIOAdapter(backend)

        result = detect_dev_cases(DEV, file_io=adapter, include_data=True)

        self.assertEqual(len(result["valid_cases"]), 4)
        self.assertTrue(any(name == "list_directory" for name, _ in backend.calls))
        self.assertTrue(any(name == "is_file" for name, _ in backend.calls))
        self.assertTrue(any(name == "is_dir" for name, _ in backend.calls))
        self.assertEqual(sum(name == "read_json" for name, _ in backend.calls), 12)
        self.assertTrue(any(
            name == "is_link_or_reparse_point" for name, _ in backend.calls
        ))

    def test_detector_uses_injected_json_reader_for_all_case_files(self):
        backend = RecordingFileIOBackend()
        result = detect_dev_cases(
            DEV, file_io=FileIOAdapter(backend), include_data=True
        )

        self.assertEqual(len(result["valid_cases"]), 4)
        self.assertEqual(sum(name == "read_json" for name, _ in backend.calls), 12)

    def test_custom_json_loader_remains_supported(self):
        loaded_paths = []

        def loader(path):
            loaded_paths.append(path)
            return read_json_file(path)

        result = detect_dev_cases(DEV, json_loader=loader, include_data=True)

        self.assertEqual(len(result["valid_cases"]), 4)
        self.assertEqual(len(loaded_paths), 12)


if __name__ == "__main__":
    unittest.main()
