"""Maker-specific developer RAW discovery and preview orchestration.

This service contains no GUI dependencies. It uses an injected generic file-I/O
adapter for RAW reads and delegates display-context construction to the same
pure function used by the bundled default preview.
"""
from dev_case_detector import detect_dev_cases
from preview_data import load_preview_case


class DeveloperPreviewService:
    """Discover validated developer cases and prepare their preview contexts."""

    def __init__(self, file_io):
        self._file_io = file_io

    def discover_cases(self, dev_root):
        """Return detector diagnostics and contexts for valid case payloads."""
        result = detect_dev_cases(
            dev_root,
            json_loader=self._file_io.read_json,
            include_data=True,
            file_io=self._file_io,
        )
        contexts = {}
        context_errors = []

        for case_path in result["valid_cases"]:
            case_name = case_path.name
            try:
                contexts[case_name] = load_preview_case(
                    result["case_data"][case_name]
                )
            except (KeyError, TypeError, ValueError) as error:
                context_errors.append({
                    "name": case_name,
                    "path": case_path,
                    "errors": [
                        "preview context could not be built: {}".format(error)
                    ],
                })

        if context_errors:
            result["invalid_cases"].extend(context_errors)
            invalid_names = {item["name"] for item in context_errors}
            result["valid_cases"] = [
                path for path in result["valid_cases"]
                if path.name not in invalid_names
            ]
            for name in invalid_names:
                result["case_data"].pop(name, None)
                contexts.pop(name, None)

        result["preview_contexts"] = contexts
        return result
