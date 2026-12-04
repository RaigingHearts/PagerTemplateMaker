"""Generic JSON file reading for PagerTemplateMaker.

This module owns only UTF-8 file access and JSON decoding. Application-specific
structure validation belongs to the caller.
"""
import json


def read_json_file(path):
    """Read and decode a UTF-8 JSON file.

    Returns the decoded JSON value unchanged. FileNotFoundError, JSONDecodeError,
    UnicodeDecodeError, and other OSError exceptions intentionally propagate.
    """
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)
