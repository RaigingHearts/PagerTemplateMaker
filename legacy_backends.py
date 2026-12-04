"""Legacy-compatible concrete backends for the adapter contracts.

These implementations preserve PagerTemplateMaker's current local file formats.
They are a compatibility bridge, not an import or runtime dependency on the
separate common-foundation reference repository.
"""
import json
import os
import shutil
import tempfile


class StandardFileIOBackend:
    """UTF-8 and JSON operations implemented with the Python standard library."""

    def read_text(self, path):
        with open(path, "r", encoding="utf-8") as file:
            return file.read()

    def write_text(self, path, content):
        with open(path, "w", encoding="utf-8", newline="") as file:
            file.write(content)

    def read_json(self, path):
        with open(path, "r", encoding="utf-8") as file:
            return json.load(file)

    def write_json(self, path, data):
        with open(path, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=4, ensure_ascii=False)

    def write_json_atomic(self, path, data):
        """Write JSON to a sibling temporary file, then atomically replace."""
        directory = os.path.dirname(os.path.abspath(path))
        descriptor, temporary_path = tempfile.mkstemp(
            prefix=os.path.basename(path) + ".", suffix=".tmp", dir=directory
        )
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as file:
                json.dump(data, file, indent=4, ensure_ascii=False)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary_path, path)
        except Exception:
            try:
                os.close(descriptor)
            except OSError:
                pass
            try:
                os.remove(temporary_path)
            except OSError:
                pass
            raise

    def exists(self, path):
        return os.path.exists(path)

    def is_file(self, path):
        return os.path.isfile(path)

    def is_dir(self, path):
        return os.path.isdir(path)

    def list_directory(self, path):
        return os.listdir(path)

    def ensure_directory(self, path):
        os.makedirs(path, exist_ok=True)

    def lexists(self, path):
        return os.path.lexists(path)

    def is_link_or_reparse_point(self, path):
        if os.path.islink(path):
            return True
        try:
            attributes = getattr(os.lstat(path), "st_file_attributes", 0)
        except OSError:
            # Refuse writes when the path cannot be inspected safely.
            return True
        return bool(attributes & 0x400)

    def make_temp_directory(self, prefix, directory):
        return tempfile.mkdtemp(prefix=prefix, dir=directory)

    def remove_directory(self, path):
        os.rmdir(path)

    def walk_directory(self, path, topdown=True, followlinks=False):
        return os.walk(path, topdown=topdown, followlinks=followlinks)

    def copy_file(self, source, destination):
        shutil.copy2(source, destination)

    def rename(self, source, destination):
        os.rename(source, destination)

    def remove_tree(self, path):
        shutil.rmtree(path)


class LegacyConfigStoreBackend:
    """Keep the existing flat config.json format while exposing the store API."""

    def __init__(self, file_io, config_path):
        self._file_io = file_io
        self._config_path = config_path

    def load_settings(self, namespace, defaults):
        # The legacy file has no namespace wrapper. Namespace is accepted by
        # the contract but intentionally maps to the existing single config.
        if not self._file_io.exists(self._config_path):
            return defaults
        return self._file_io.read_json(self._config_path)

    def save_settings(self, namespace, settings):
        # Keep the current flat JSON schema and UTF-8/indentation behavior.
        self._file_io.write_json(self._config_path, settings)
