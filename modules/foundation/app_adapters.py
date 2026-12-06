"""Adapters that isolate PagerTemplateMaker from shared foundation APIs.

The backend objects passed to these adapters must implement the small contract
documented here. This module intentionally imports no shared-foundation package
and no GUI framework; the concrete backend can be supplied once its API is
confirmed.
"""


class FileIOAdapter:
    """Expose the agreed generic file-I/O contract over an injected backend.

    Backend methods:
      read_text(path) -> str
      write_text(path, content) -> None
      read_json(path) -> decoded value
      write_json(path, data) -> None
      write_json_atomic(path, data) -> None (replace only after complete write)
      exists(path) -> bool
      is_file(path) -> bool
      is_dir(path) -> bool
      list_directory(path) -> list of child names
      ensure_directory(path) -> None
      lexists(path) -> bool
      is_link_or_reparse_point(path) -> bool
      make_temp_directory(prefix, directory) -> path
      remove_directory(path) -> None
      walk_directory(path, topdown, followlinks) -> iterator
      copy_file(source, destination) -> None
      rename(source, destination) -> None
      remove_tree(path) -> None

    The final operations support staged template-bundle replacement and rollback.
    Exceptions from the backend are intentionally propagated unchanged.
    """

    def __init__(self, backend):
        self._backend = backend

    def read_text(self, path):
        return self._backend.read_text(path)

    def write_text(self, path, content):
        return self._backend.write_text(path, content)

    def read_json(self, path):
        return self._backend.read_json(path)

    def write_json(self, path, data):
        return self._backend.write_json(path, data)

    def write_json_atomic(self, path, data):
        return self._backend.write_json_atomic(path, data)

    def exists(self, path):
        return self._backend.exists(path)

    def is_file(self, path):
        return self._backend.is_file(path)

    def is_dir(self, path):
        return self._backend.is_dir(path)

    def list_directory(self, path):
        return self._backend.list_directory(path)

    def ensure_directory(self, path):
        return self._backend.ensure_directory(path)

    # Transactional bundle persistence operations. These remain explicit so
    # callers never mix an injected backend with direct filesystem mutations.
    def lexists(self, path):
        return self._backend.lexists(path)

    def is_link_or_reparse_point(self, path):
        return self._backend.is_link_or_reparse_point(path)

    def make_temp_directory(self, prefix, directory):
        return self._backend.make_temp_directory(prefix, directory)

    def remove_directory(self, path):
        return self._backend.remove_directory(path)

    def walk_directory(self, path, topdown=True, followlinks=False):
        return self._backend.walk_directory(path, topdown, followlinks)

    def copy_file(self, source, destination):
        return self._backend.copy_file(source, destination)

    def rename(self, source, destination):
        return self._backend.rename(source, destination)

    def remove_tree(self, path):
        return self._backend.remove_tree(path)


class ConfigStoreAdapter:
    """Expose settings persistence through an injected configuration backend.

    Backend methods:
      load_settings(namespace, defaults) -> settings mapping
      save_settings(namespace, settings) -> None

    The namespace is explicit so the common store can keep Maker settings
    separate from settings belonging to other applications.
    """

    def __init__(self, backend, namespace="template_designer"):
        self._backend = backend
        self._namespace = namespace

    def load_settings(self, defaults):
        return self._backend.load_settings(self._namespace, defaults)

    def save_settings(self, settings):
        return self._backend.save_settings(self._namespace, settings)
