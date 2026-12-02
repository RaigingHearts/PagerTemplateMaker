"""Load the bundled sample RAW files and build the normal preview context.

This service is GUI-independent. The normal preview deliberately reads only the
three bundled dummy files; developer RAW discovery is handled separately.
"""
import json
import os

from preview_data import build_preview_context
from app_logging import LoggerAdapter, StandardLoggerBackend


DEFAULT_RAW_FILES = {
    "video": "dummy-video-info.json",
    "comments": "dummy-comments.json",
    "channel": "dummy-channel-info.json",
}


class BundledPreviewService:
    """Prepare the standard preview from the bundled default data files."""

    def __init__(self, file_io, default_dir, logger=None):
        self._file_io = file_io
        self._default_dir = default_dir
        self.logger = logger or LoggerAdapter(StandardLoggerBackend())

    def _load_json_data(self, filepath):
        """Preserve the GUI's previous missing/invalid JSON fallback behavior."""
        try:
            return self._file_io.read_json(filepath)
        except FileNotFoundError:
            return None
        except json.JSONDecodeError:
            self.logger.error("エラー: JSON形式が不正です - {}".format(filepath))
            return None

    def load_default_context(self):
        """Read bundled dummy files and return the shared preview context."""
        source_paths = {
            key: os.path.join(self._default_dir, filename)
            for key, filename in DEFAULT_RAW_FILES.items()
        }
        video_data = self._load_json_data(source_paths["video"])
        comments_raw_data = self._load_json_data(source_paths["comments"])
        channel_data = self._load_json_data(source_paths["channel"])

        return build_preview_context(
            video_data,
            comments_raw_data,
            channel_data,
            source_paths=source_paths,
        )
