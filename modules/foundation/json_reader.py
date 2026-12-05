"""Generic JSON file reading for PagerTemplateMaker.

This module exposes a small compatibility API over the Maker file-I/O adapter.
Application-specific structure validation belongs to the caller.
"""
from modules.foundation.app_adapters import FileIOAdapter
from modules.foundation.legacy_backends import StandardFileIOBackend


def read_json_file(path, file_io=None):
    """Read and decode UTF-8 JSON, returning the decoded value unchanged.

    FileNotFoundError, JSONDecodeError, UnicodeDecodeError, and other OSError
    exceptions intentionally propagate from the underlying file-I/O backend.
    """
    io = (
        file_io
        if file_io is not None
        else FileIOAdapter(StandardFileIOBackend())
    )
    return io.read_json(path)
