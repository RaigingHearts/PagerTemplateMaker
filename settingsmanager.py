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
        self.defaults_loaded = False
        self.defaults_error = None
        self._settings = {}

    @staticmethod
    def _require_mapping(value, path):
        if not isinstance(value, dict):
            raise ValueError(
                "設定ファイルのトップレベルはJSONオブジェクトである必要があります: {}".format(path)
            )
        return value

    def _load_defaults(self, fallback):
        self.defaults_loaded = False
        self.defaults_error = None
        try:
            value = self._file_io.read_json(self.defaults_path)
            defaults = dict(self._require_mapping(value, self.defaults_path))
            self.defaults_loaded = True
            return defaults
        except Exception as error:
            self.defaults_error = error
            logmessages.error(
                "既定設定を読み込めません。呼び出し元の初期値を使用します: {}".format(error),
                exc_info=True,
            )
            return dict(fallback)

    def _create_initial_user_settings(self, defaults):
        self._settings = dict(defaults)
        if not self.defaults_loaded:
            logmessages.warning(
                "既定設定が利用できないため、初回ユーザー設定の作成を保留します。"
            )
            return defaults
        try:
            self._file_io.ensure_directory(os.path.dirname(self.user_settings_path))
            self._file_io.write_json_atomic(self.user_settings_path, defaults)
        except Exception as error:
            # 初回作成時は保護すべき既存ユーザーファイルがありません。
            # save_blockedにはせず、終了時の保存処理で再試行できるようにします。
            self.last_error = error
            logmessages.error(
                "初回ユーザー設定を作成できません。終了時の保存で再試行できます: {}".format(error),
                exc_info=True,
            )
            return defaults
        logmessages.info("初回ユーザー設定を作成しました: {}".format(self.user_settings_path))
        return defaults

    def load_settings(self, namespace, fallback_defaults):
        """Merge developer defaults with saved user values.

        Only an explicit FileNotFoundError from reading the user settings file
        is treated as a first run. Other read failures block persistence so
        existing data cannot be replaced by defaults during application exit.
        """
        self.save_blocked = False
        self.last_error = None
        defaults = self._load_defaults(fallback_defaults)

        if not self.defaults_loaded:
            # Fallback values are for this GUI session only. Persisting them
            # would make them override the real defaults after config recovery.
            self.save_blocked = True
            self.last_error = self.defaults_error

        try:
            user_settings = self._require_mapping(
                self._file_io.read_json(self.user_settings_path),
                self.user_settings_path,
            )
        except FileNotFoundError:
            return self._create_initial_user_settings(defaults)
        except Exception as error:
            self.save_blocked = True
            self.last_error = error
            self._settings = dict(defaults)
            logmessages.error(
                "ユーザー設定を読み込めません。既定値で起動し、元ファイルを保全します: {}".format(error),
                exc_info=True,
            )
            return defaults

        # Keep the successfully read user data before attempting migration.
        # If the atomic write fails, this snapshot remains available and the
        # close-time save is blocked rather than replacing unknown user keys.
        self._settings = dict(user_settings)
        merged = dict(defaults)
        merged.update(user_settings)

        if self.defaults_loaded and merged != user_settings:
            try:
                self._file_io.write_json_atomic(self.user_settings_path, merged)
                logmessages.info("ユーザー設定に新しい既定値を補完しました。")
            except Exception as error:
                self.save_blocked = True
                self.last_error = error
                logmessages.error(
                    "ユーザー設定への既定値補完に失敗しました。元ファイルを保全し、自動保存を停止します: {}".format(error),
                    exc_info=True,
                )
                return merged

        # If defaults failed, return fallback values for display but retain only
        # actual user data. save_blocked prevents fallback values being persisted.
        self._settings = dict(merged) if self.defaults_loaded else dict(user_settings)
        return merged

    def save_settings(self, namespace, settings):
        """Persist current settings unless source data could not be trusted."""
        if self.save_blocked:
            raise RuntimeError(
                "設定ファイルの読み込みまたは移行に失敗したため、元データ保全のため今セッション中の自動保存を停止しています。"
            )
        self._file_io.ensure_directory(os.path.dirname(self.user_settings_path))
        updated = dict(self._settings)
        updated.update(settings)
        self._file_io.write_json_atomic(self.user_settings_path, updated)
        self._settings = updated
        self.last_error = None
