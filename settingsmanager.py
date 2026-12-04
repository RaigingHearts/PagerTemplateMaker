"""Developer defaults and per-user settings management.

config.json is developer-managed and read-only at runtime. User changes are
stored in <APPNAME>_appdata/settings.json.
"""
import json
import os

import logmessages


class SettingsManager:
    """Load, merge, and safely persist application settings."""

    def __init__(self, file_io, defaults_path, user_settings_path):
        self._file_io = file_io
        self.defaults_path = defaults_path
        self.user_settings_path = user_settings_path
        self.save_blocked = False
        self.last_error = None
        self._settings = {}

    @staticmethod
    def _require_mapping(value, path):
        if not isinstance(value, dict):
            raise ValueError("設定ファイルのトップレベルはJSONオブジェクトである必要があります: {}".format(path))
        return value

    def _load_defaults(self, fallback):
        try:
            value = self._file_io.read_json(self.defaults_path)
            return dict(self._require_mapping(value, self.defaults_path))
        except Exception as error:
            logmessages.error(
                "既定設定を読み込めません。呼び出し元の初期値を使用します: {}".format(error),
                exc_info=True,
            )
            return dict(fallback)

    def load_settings(self, namespace, fallback_defaults):
        """Merge developer defaults with saved user values.

        A malformed user file is preserved untouched and disables automatic
        persistence for this session, preventing closeEvent from overwriting it.
        """
        self.save_blocked = False
        self.last_error = None
        defaults = self._load_defaults(fallback_defaults)

        if not self._file_io.exists(self.user_settings_path):
            self._file_io.ensure_directory(os.path.dirname(self.user_settings_path))
            self._file_io.write_json_atomic(self.user_settings_path, defaults)
            self._settings = dict(defaults)
            logmessages.info("初回ユーザー設定を作成しました: {}".format(self.user_settings_path))
            return defaults

        try:
            user_settings = self._require_mapping(
                self._file_io.read_json(self.user_settings_path),
                self.user_settings_path,
            )
        except (ValueError, json.JSONDecodeError, OSError) as error:
            self.save_blocked = True
            self.last_error = error
            self._settings = dict(defaults)
            logmessages.error(
                "ユーザー設定を読み込めません。既定値で起動し、破損ファイルは保全します: {}".format(error),
                exc_info=True,
            )
            return defaults

        merged = dict(defaults)
        merged.update(user_settings)
        if merged != user_settings:
            # Add newly introduced defaults without discarding existing user keys.
            self._file_io.write_json_atomic(self.user_settings_path, merged)
            logmessages.info("ユーザー設定に新しい既定値を補完しました。")
        self._settings = dict(merged)
        return merged

    def save_settings(self, namespace, settings):
        """Persist current settings unless a corrupt source file was detected."""
        if self.save_blocked:
            raise RuntimeError(
                "読み込みに失敗したユーザー設定を保全するため、今セッション中の自動保存を停止しています。"
            )
        self._file_io.ensure_directory(os.path.dirname(self.user_settings_path))
        updated = dict(self._settings)
        updated.update(settings)
        self._file_io.write_json_atomic(self.user_settings_path, updated)
        self._settings = updated
