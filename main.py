# pager-template-maker/main.py # コピーペースト作業での識別用、除去しないように。
import json  # 設定保存・読み込み用
import os
import re
import sys
from urllib.parse import urljoin
import copy

from modules.foundation import appconfig
from modules.foundation import loggerconfig
from modules.foundation import logmessages
from modules.foundation import settingsmanager

from modules.templates.template_bundle import build_bundle_name, load_template_bundle, save_template_bundle
from modules.templates.template_markers import apply_display_item_markers

from jinja2 import (Environment, FileSystemLoader,  # Templateをインポート
                    Template)

from modules.preview.html_sanitizer import sanitize_preview_context
from PyQt5.QtCore import Qt, QTimer, QUrl
from PyQt5.QtWebEngineWidgets import QWebEngineView
from PyQt5.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog, QGroupBox,
                             QHBoxLayout, QInputDialog, QMainWindow, QMessageBox, QPushButton,
                             QSizePolicy, QTextEdit, QVBoxLayout, QWidget)

from modules.preview.preview_data import build_preview_context, load_preview_case
from modules.preview.dev_case_detector import detect_dev_cases
from modules.preview.real_data_preview import discover_real_data_sets, load_real_data_preview
from modules.foundation.app_adapters import FileIOAdapter, ConfigStoreAdapter
from modules.foundation.legacy_backends import StandardFileIOBackend


def preview_root_for_css(static_source):
    if static_source:
        return os.path.dirname(static_source)
    return os.path.dirname(os.path.abspath(__file__))


def _rewrite_css_asset_urls(css_content, css_base_url):
    """Resolve relative CSS url() and quoted @import paths against style.css."""
    def resolve_reference(reference):
        value = reference.strip()
        if (not value or value.startswith(("#", "/", "//"))
                or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", value)):
            return reference
        return urljoin(css_base_url, value)

    def replace_url(match):
        quote = match.group("quote") or ""
        reference = match.group("reference")
        return "url({0}{1}{0})".format(
            quote, resolve_reference(reference)
        )

    rewritten = re.sub(
        r"url\(\s*(?P<quote>['\"]?)(?P<reference>.*?)(?P=quote)\s*\)",
        replace_url,
        css_content,
        flags=re.IGNORECASE,
    )

    def replace_import(match):
        return "{0}{1}{2}{1}".format(
            match.group(1), match.group(2),
            resolve_reference(match.group(3)),
        )

    return re.sub(
        r"(@import\s+)(['\"])([^'\"]+)(['\"])",
        replace_import,
        rewritten,
        flags=re.IGNORECASE,
    )



class TemplateDesignerApp(QMainWindow):
    def __init__(self, file_io=None, config_store=None, settings_manager_instance=None):
        super().__init__()
        self.file_io = (
            file_io
            if file_io is not None
            else FileIOAdapter(StandardFileIOBackend())
        )
        config_filepath = os.path.join(appconfig.BASE_DIRPATH, 'config.json')
        self.settings_manager = settings_manager_instance
        if config_store is None:
            self.settings_manager = (
                self.settings_manager
                if self.settings_manager is not None
                else settingsmanager.SettingsManager(
                    self.file_io,
                    config_filepath,
                    os.path.join(appconfig.APPDATA_DIRPATH, 'settings.json'),
                )
            )
            self.config_store = ConfigStoreAdapter(self.settings_manager)
        else:
            # Retain the injection seam used by focused GUI tests and integrations.
            self.config_store = config_store
        self.setWindowTitle("コメントテンプレートデザイナ")
        self.setGeometry(100, 100, 1200, 800) # ウィンドウサイズを設定

        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)

        # メインレイアウトを分割し、エディタ、要素設定、プレビューを並列に配置
        self.main_layout = QHBoxLayout(self.central_widget)

        # --- 左側のエディタ部分 ---
        self.editor_container = QWidget()
        self.editor_layout = QVBoxLayout(self.editor_container)
        self.main_layout.addWidget(self.editor_container, 2) # 2の比率で幅を確保

        # HTMLエディタ
        self.html_editor = QTextEdit()
        self.html_editor.setPlaceholderText("ここにHTMLテンプレートを記述してください...")
        self.editor_layout.addWidget(self.html_editor)
        self.html_editor.textChanged.connect(self.update_preview)

        # CSSエディタ
        self.css_editor = QTextEdit()
        self.css_editor.setPlaceholderText("ここにCSSスタイルを記述してください...")
        self.editor_layout.addWidget(self.css_editor)
        self.css_editor.textChanged.connect(self.update_preview)

        # ファイル操作ボタン
        self.button_layout = QHBoxLayout()
        self.load_html_button = QPushButton("HTML読込")
        self.load_html_button.clicked.connect(self.load_html)
        self.button_layout.addWidget(self.load_html_button)

        self.load_css_button = QPushButton("CSS読込")
        self.load_css_button.clicked.connect(self.load_css)
        self.button_layout.addWidget(self.load_css_button)

        self.load_bundle_button = QPushButton("セット読込")
        self.load_bundle_button.clicked.connect(self.load_template_bundle_dialog)
        self.button_layout.addWidget(self.load_bundle_button)

        self.save_bundle_button = QPushButton("セット保存")
        self.save_bundle_button.clicked.connect(self.save_template_bundle_dialog)
        self.button_layout.addWidget(self.save_bundle_button)

        self.editor_layout.addLayout(self.button_layout)

        # --- 中央の要素設定部分 ---
        self.settings_container = QWidget()
        self.settings_layout = QVBoxLayout(self.settings_container)
        self.main_layout.addWidget(self.settings_container, 1) # 1の比率で幅を確保

        # 動画情報表示項目グループ
        self.video_settings_group = QGroupBox("動画情報表示項目")
        self.video_settings_layout = QVBoxLayout()
        self.video_settings_group.setLayout(self.video_settings_layout)
        self.settings_layout.addWidget(self.video_settings_group)

        self.checkbox_channel_icon = QCheckBox("チャンネルアイコン") # 新しいチェックボックス
        self.checkbox_video_title = QCheckBox("動画タイトル")
        self.checkbox_video_description = QCheckBox("動画説明")
        self.checkbox_video_thumbnail = QCheckBox("サムネイル")
        self.checkbox_video_meta = QCheckBox("動画メタ情報 (公開日時/チャンネル)")

        self.video_settings_layout.addWidget(self.checkbox_channel_icon) # レイアウトに追加
        self.video_settings_layout.addWidget(self.checkbox_video_title)
        self.video_settings_layout.addWidget(self.checkbox_video_description)
        self.video_settings_layout.addWidget(self.checkbox_video_thumbnail)
        self.video_settings_layout.addWidget(self.checkbox_video_meta)

        self.checkbox_channel_icon.stateChanged.connect(self.update_preview) # シグナル接続
        self.checkbox_video_title.stateChanged.connect(self.update_preview)
        self.checkbox_video_description.stateChanged.connect(self.update_preview)
        self.checkbox_video_thumbnail.stateChanged.connect(self.update_preview)
        self.checkbox_video_meta.stateChanged.connect(self.update_preview)

        # コメント表示項目グループ
        self.comment_settings_group = QGroupBox("コメント表示項目")
        self.comment_settings_layout = QVBoxLayout()
        self.comment_settings_group.setLayout(self.comment_settings_layout)
        self.settings_layout.addWidget(self.comment_settings_group)

        self.checkbox_comment_author = QCheckBox("投稿者名")
        self.checkbox_comment_text = QCheckBox("コメント本文")
        self.checkbox_comment_meta = QCheckBox("投稿メタ情報 (日時/いいね)") # 投稿日時といいね数をまとめる

        self.comment_settings_layout.addWidget(self.checkbox_comment_author)
        self.comment_settings_layout.addWidget(self.checkbox_comment_text)
        self.comment_settings_layout.addWidget(self.checkbox_comment_meta)

        self.checkbox_comment_author.stateChanged.connect(self.update_preview)
        self.checkbox_comment_text.stateChanged.connect(self.update_preview)
        self.checkbox_comment_meta.stateChanged.connect(self.update_preview)

        # 返信コメント表示項目グループ
        self.reply_settings_group = QGroupBox("返信コメント表示項目")
        self.reply_settings_layout = QVBoxLayout()
        self.reply_settings_group.setLayout(self.reply_settings_layout)
        self.settings_layout.addWidget(self.reply_settings_group)

        self.checkbox_reply_author = QCheckBox("返信投稿者名")
        self.checkbox_reply_text = QCheckBox("返信コメント本文")
        self.checkbox_reply_meta = QCheckBox("返信投稿メタ情報 (日時/いいね)") # 投稿日時といいね数をまとめる

        self.reply_settings_layout.addWidget(self.checkbox_reply_author)
        self.reply_settings_layout.addWidget(self.checkbox_reply_text)
        self.reply_settings_layout.addWidget(self.checkbox_reply_meta)

        self.checkbox_reply_author.stateChanged.connect(self.update_preview)
        self.checkbox_reply_text.stateChanged.connect(self.update_preview)
        self.checkbox_reply_meta.stateChanged.connect(self.update_preview)

        # 開発用RAWプレビューケース選択（通常プレビューとは独立した一時状態）
        self.dev_case_group = QGroupBox("開発用プレビューケース")
        self.dev_case_layout = QVBoxLayout()
        self.dev_case_group.setLayout(self.dev_case_layout)
        self.dev_case_selector = QComboBox()
        self.dev_case_selector.addItem("通常プレビュー", None)
        self.dev_case_selector.currentIndexChanged.connect(self.update_preview)
        self.dev_case_layout.addWidget(self.dev_case_selector)

        self.dev_case_buttons_layout = QHBoxLayout()
        self.refresh_dev_cases_button = QPushButton("ケース再検出")
        self.refresh_dev_cases_button.clicked.connect(self.refresh_dev_cases)
        self.dev_case_buttons_layout.addWidget(self.refresh_dev_cases_button)
        self.show_dev_case_results_button = QPushButton("検出結果")
        self.show_dev_case_results_button.clicked.connect(self.show_dev_case_results)
        self.dev_case_buttons_layout.addWidget(self.show_dev_case_results_button)
        self.dev_case_layout.addLayout(self.dev_case_buttons_layout)
        self.settings_layout.addWidget(self.dev_case_group)

        # 実データプレビュー（開発用RAWケース選択とは独立した一時状態）
        self.real_data_group = QGroupBox("実データプレビュー")
        self.real_data_layout = QVBoxLayout()
        self.real_data_group.setLayout(self.real_data_layout)
        self.real_data_diagnostic_checkbox = QCheckBox("詳細ログを出力")
        self.real_data_diagnostic_checkbox.setToolTip(
            "実データプレビューの読み込み・検証・返信結合の処理経過をコンソールとログファイルに出力します。"
        )
        self.real_data_layout.addWidget(self.real_data_diagnostic_checkbox)
        self.real_data_selector = QComboBox()
        self.real_data_selector.addItem("データセットを選択", None)
        self.real_data_layout.addWidget(self.real_data_selector)
        self.real_data_buttons_layout = QHBoxLayout()
        self.refresh_real_data_button = QPushButton("データ再検出")
        self.refresh_real_data_button.clicked.connect(self.refresh_real_data_sets)
        self.real_data_buttons_layout.addWidget(self.refresh_real_data_button)
        self.load_real_data_button = QPushButton("実データ読込")
        self.load_real_data_button.clicked.connect(self.load_real_data_preview)
        self.real_data_buttons_layout.addWidget(self.load_real_data_button)
        self.end_real_data_button = QPushButton("実データプレビュー終了")
        self.end_real_data_button.clicked.connect(self.end_real_data_preview)
        self.real_data_buttons_layout.addWidget(self.end_real_data_button)
        self.real_data_layout.addLayout(self.real_data_buttons_layout)
        self.show_real_data_results_button = QPushButton("検出結果")
        self.show_real_data_results_button.clicked.connect(self.show_real_data_results)
        self.real_data_layout.addWidget(self.show_real_data_results_button)
        self.settings_layout.addWidget(self.real_data_group)

        self.settings_layout.addStretch(1) # 残りのスペースを埋める

        # --- 右側のプレビュー部分 ---
        self.web_view = QWebEngineView()
        self.main_layout.addWidget(self.web_view, 4) # 4の比率で幅を確保 (エディタの2倍の幅)
        self.web_view.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        # プレビュー更新用のタイマー
        self.preview_timer = QTimer(self)
        self.preview_timer.setInterval(300) # 0.3秒後に更新 (少し短縮)
        self.preview_timer.setSingleShot(True)
        self.preview_timer.timeout.connect(self._do_update_preview)

        self.current_static_source = None
        self.current_css_path = None
        self.dev_case_result = {"valid_cases": [], "invalid_cases": [], "errors": [], "case_data": {}}
        self.dev_case_root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dev")
        self.real_data_root = os.path.join(self.dev_case_root, "real-data")
        self.real_data_result = {"datasets": [], "errors": []}
        self.real_data_preview_data = None
        self.last_successful_real_data_path = None

        # 開発用ケースと実データセットは別々に検出する。
        self.refresh_dev_cases()
        self.refresh_real_data_sets()

        # 初期コンテンツの読み込み
        self.load_initial_content()
        self.load_settings() # 設定を読み込み、チェックボックスの状態を復元

    # --- メソッド定義をここに移動 ---
    def update_preview(self):
        """テキストエディタまたはチェックボックスの変更があったときにプレビュー更新タイマーをリセット/開始"""
        self.preview_timer.stop()
        self.preview_timer.start()

    def load_json_data(self, filepath):
        """
        指定されたJSONファイルからデータを読み込みます。
        """
        try:
            return self.file_io.read_json(filepath)
        except FileNotFoundError:
            # Preserve the existing preview behavior for missing optional data.
            return None
        except json.JSONDecodeError:
            logmessages.error("エラー: JSON形式が不正です - {}".format(filepath))
            return None

    def _get_dummy_data(self):
        """Load only bundled default RAW files and build the preview context."""
        base_dir = os.path.dirname(os.path.abspath(__file__))
        dummy_dir = os.path.join(base_dir, 'default')

        video_path = os.path.join(dummy_dir, 'dummy-video-info.json')
        comments_path = os.path.join(dummy_dir, 'dummy-comments.json')
        channel_path = os.path.join(dummy_dir, 'dummy-channel-info.json')

        # Normal preview remains pinned to the bundled sample files.
        video_data = self.load_json_data(video_path)
        comments_raw_data = self.load_json_data(comments_path)
        channel_data = self.load_json_data(channel_path)

        return sanitize_preview_context(build_preview_context(
            video_data,
            comments_raw_data,
            channel_data,
            source_paths={
                'video': video_path,
                'comments': comments_path,
                'channel': channel_path,
            },
        ))

    def refresh_dev_cases(self):
        """再検出して有効ケースだけを選択肢へ反映する。"""
        previous_case = self.dev_case_selector.currentData()
        result = detect_dev_cases(
            self.dev_case_root, include_data=True, file_io=self.file_io
        )
        self.dev_case_result = result
        logmessages.info(
            "[DEV-CASE] event=detect_complete valid={} invalid={} errors={}".format(
                len(result["valid_cases"]), len(result["invalid_cases"]),
                len(result["errors"]),
            )
        )

        self.dev_case_selector.blockSignals(True)
        self.dev_case_selector.clear()
        self.dev_case_selector.addItem("通常プレビュー", None)
        for case_path in result["valid_cases"]:
            self.dev_case_selector.addItem(case_path.name, case_path.name)

        restored_index = self.dev_case_selector.findData(previous_case)
        self.dev_case_selector.setCurrentIndex(
            restored_index if restored_index >= 0 else 0
        )
        self.dev_case_selector.blockSignals(False)
        logmessages.info(
            "[DEV-CASE] event=selection_restored selected={}".format(
                "normal" if self.dev_case_selector.currentData() is None
                else "case"
            )
        )
        self.update_preview()

    def refresh_real_data_sets(self):
        """実データルート直下のデータセットフォルダーを再検出する。"""
        previous_path = self.real_data_selector.currentData()
        result = discover_real_data_sets(
            self.real_data_root, self.file_io,
            diagnostic=self.real_data_diagnostic_checkbox.isChecked(),
        )
        self.real_data_result = result
        available_paths = {dataset["path"] for dataset in result["datasets"]}
        loaded_path_was_removed = (
            self.last_successful_real_data_path is not None
            and self.last_successful_real_data_path not in available_paths
        )
        if loaded_path_was_removed:
            # Do not keep displaying a dataset that no longer exists in the
            # refreshed discovery result. Return to the normal/dev preview.
            self.real_data_preview_data = None
            self.last_successful_real_data_path = None
            self.dev_case_group.setEnabled(True)
            previous_path = None

        self.real_data_selector.blockSignals(True)
        self.real_data_selector.clear()
        self.real_data_selector.addItem("データセットを選択", None)
        for dataset in result["datasets"]:
            self.real_data_selector.addItem(dataset["name"], dataset["path"])
        restored_index = self.real_data_selector.findData(previous_path)
        self.real_data_selector.setCurrentIndex(restored_index if restored_index >= 0 else 0)
        self.real_data_selector.blockSignals(False)
        self.update_preview()

    def show_real_data_results(self):
        """実データセットの検出結果とルート診断を表示する。"""
        result = self.real_data_result
        names = [item["name"] for item in result["datasets"]]
        lines = ["検出データセット: {}".format("、".join(names) if names else "なし")]
        if result["errors"]:
            lines.append("")
            lines.append("検出エラー:")
            lines.extend("- {}".format(error) for error in result["errors"])
        elif not names:
            lines.append("")
            lines.append("dev/real-data/ 直下にデータセットフォルダーがありません。")
        QMessageBox.information(self, "実データセットの検出結果", "\n".join(lines))

    def load_real_data_preview(self):
        """選択された実データセットを読み取り専用で読み込み、プレビューする。"""
        dataset_path = self.real_data_selector.currentData()
        if not dataset_path:
            QMessageBox.warning(self, "実データプレビュー", "先に実データセットを選択してください。")
            return
        try:
            context = load_real_data_preview(
                dataset_path, self.file_io,
                diagnostic=self.real_data_diagnostic_checkbox.isChecked(),
            )
        except (OSError, ValueError) as error:
            logmessages.error(
                "[REAL-DATA] event=load_failed reason=io_or_validation_error"
            )
            QMessageBox.warning(self, "実データ読み込みエラー", str(error))
            previous_index = self.real_data_selector.findData(
                self.last_successful_real_data_path
            )
            if previous_index >= 0:
                self.real_data_selector.setCurrentIndex(previous_index)
            else:
                self.real_data_selector.setCurrentIndex(0)
                self.real_data_preview_data = None
                self.last_successful_real_data_path = None
                self.dev_case_group.setEnabled(True)
                self.update_preview()
            return
        self.real_data_preview_data = context
        self.last_successful_real_data_path = dataset_path
        logmessages.info(
            "[REAL-DATA] event=load_complete comments={}".format(
                len(context.get("comments", []))
            )
        )
        self.dev_case_group.setEnabled(False)
        self.update_preview()

    def end_real_data_preview(self):
        """実データプレビューを終了し、直前の通常/開発用プレビューへ戻す。"""
        self.real_data_preview_data = None
        self.last_successful_real_data_path = None
        logmessages.info("[REAL-DATA] event=preview_ended")
        self.dev_case_group.setEnabled(True)
        self.update_preview()

    def show_dev_case_results(self):
        """有効・無効ケースと検出エラーを診断ダイアログに表示する。"""
        result = self.dev_case_result
        lines = []
        valid_names = [path.name for path in result["valid_cases"]]
        lines.append("有効ケース: {}".format(
            "、".join(valid_names) if valid_names else "なし"
        ))
        if result["invalid_cases"]:
            lines.append("")
            lines.append("無効ケース:")
            for case in result["invalid_cases"]:
                lines.append("- {}: {}".format(
                    case["name"], " / ".join(case["errors"])
                ))
        if result["errors"]:
            lines.append("")
            lines.append("検出エラー:")
            lines.extend("- {}".format(error) for error in result["errors"])
        if not result["invalid_cases"] and not result["errors"]:
            lines.append("")
            lines.append("無効ケース・検出エラーはありません。")
        QMessageBox.information(
            self, "開発用プレビューケースの検出結果", "\n".join(lines)
        )

    def _get_preview_data(self):
        """実データ、選択中開発ケース、または固定デフォルトのデータを返す。"""
        if self.real_data_preview_data is not None:
            return sanitize_preview_context(copy.deepcopy(self.real_data_preview_data))
        case_name = self.dev_case_selector.currentData()
        if case_name is None:
            return self._get_dummy_data()
        case_data = self.dev_case_result.get("case_data", {}).get(case_name)
        if case_data is None:
            # 再検出との競合や不整合時は通常プレビューへ安全にフォールバック。
            return self._get_dummy_data()
        # build_preview_context は一部フィールドを正規化するため、検出結果を複製して渡す。
        return sanitize_preview_context(load_preview_case(copy.deepcopy(case_data)))

    def _apply_toggle_markers(self, html_string):
        """チェックボックスの状態に応じて項目別HTMLブロックを確定する。"""
        elements_to_toggle = {
            'CHANNEL_ICON': self.checkbox_channel_icon.isChecked(),
            'VIDEO_TITLE': self.checkbox_video_title.isChecked(),
            'VIDEO_DESCRIPTION': self.checkbox_video_description.isChecked(),
            'VIDEO_THUMBNAIL': self.checkbox_video_thumbnail.isChecked(),
            'VIDEO_META': self.checkbox_video_meta.isChecked(),
            'COMMENT_AUTHOR': self.checkbox_comment_author.isChecked(),
            'COMMENT_TEXT': self.checkbox_comment_text.isChecked(),
            'COMMENT_META': self.checkbox_comment_meta.isChecked(),
            'REPLY_AUTHOR': self.checkbox_reply_author.isChecked(),
            'REPLY_TEXT': self.checkbox_reply_text.isChecked(),
            'REPLY_META': self.checkbox_reply_meta.isChecked(),
        }
        return apply_display_item_markers(html_string, elements_to_toggle)

    def _do_update_preview(self):
        """実際のプレビュー更新処理（UI更新のみ）"""
        source = (
            "real-data" if self.real_data_preview_data is not None
            else "dev-case" if self.dev_case_selector.currentData() is not None
            else "normal"
        )
        logmessages.info("[PREVIEW] event=start source={}".format(source))
        html_content = self.html_editor.toPlainText()
        css_content = self.css_editor.toPlainText()

        # プレビュー用にJinja2テンプレートをダミーデータでレンダリング
        env = Environment(
            loader=FileSystemLoader(os.path.dirname(os.path.abspath(__file__))),
            autoescape=True,
        )  # テンプレートへ渡すデータ値は既定でHTMLエスケープする
        template = env.from_string(html_content) # エディタのテキストを直接テンプレートとして扱う

        # static_url関数をJinja2環境に追加
        def static_url(path: str) -> str:
            # プレビューではCSSを直接埋め込むため、この関数はダミーで良い
            return f"static/{path}"
        env.globals['static_url'] = static_url

        dummy_data = self._get_preview_data()
        rendered_html_for_preview = template.render(
            video=dummy_data['video'],
            comments=dummy_data['comments']
        )

        # レンダリングされたHTMLにトグルマーカーの処理を適用
        final_html_for_preview = self._apply_toggle_markers(rendered_html_for_preview)

        # CSSをインライン化すると相対URLの基準がCSSファイルからHTMLへ
        # 変わるため、CSSファイルを基準に絶対file URLへ解決しておく。
        css_base_path = self.current_css_path or os.path.join(
            preview_root_for_css(self.current_static_source),
            "static", "css", "style.css",
        )
        css_base_url = QUrl.fromLocalFile(os.path.abspath(css_base_path)).toString()
        preview_css = _rewrite_css_asset_urls(css_content, css_base_url)

        # Jinja2展開後のstatic_url参照を処理する。
        final_html_for_preview = re.sub(
            r"<link[^>]*static/css/style[.]css[^>]*>",
            lambda match: '<style>' + preview_css + '</style>',
            final_html_for_preview,
            count=1,
        )

        # script srcは空に置換せず残す。bundleのbase URLから実ファイルを読み込む。

        # フッター部分を削除（コピーライトが不要なため）
        footer_start = "<footer>"
        footer_end = "</footer>"
        if footer_start in final_html_for_preview and footer_end in final_html_for_preview:
            start_idx = final_html_for_preview.find(footer_start)
            end_idx = final_html_for_preview.find(footer_end, start_idx) + len(footer_end)
            final_html_for_preview = final_html_for_preview[:start_idx] + final_html_for_preview[end_idx:]

        preview_root = (
            os.path.dirname(self.current_static_source)
            if self.current_static_source
            else os.path.dirname(os.path.abspath(__file__))
        )
        base_url = QUrl.fromLocalFile(os.path.abspath(preview_root) + os.sep)
        self.web_view.setHtml(final_html_for_preview, base_url)
        logmessages.info("[PREVIEW] event=render_submitted source={}".format(source))

    def load_initial_content(self):
        """
        初回起動時にデフォルトのテンプレートファイルを読み込みます。
        """
        # pager-template-maker/default/ からファイルを読み込む
        base_dir = os.path.dirname(os.path.abspath(__file__))
        default_html_path = os.path.join(base_dir, 'default', 'pager-template.html')
        default_css_path = os.path.join(base_dir, 'default', 'style.css')

        # HTMLテンプレートの初期読み込み
        if self.file_io.exists(default_html_path):
            self.html_editor.setPlainText(self.file_io.read_text(default_html_path))
        else:
            logmessages.warning("デフォルトHTMLテンプレートが見つかりません: {}".format(default_html_path))

        # CSSファイルの初期読み込み
        if self.file_io.exists(default_css_path):
            self.current_css_path = default_css_path
            self.css_editor.setPlainText(self.file_io.read_text(default_css_path))
        else:
            logmessages.warning("デフォルトCSSファイルが見つかりません: {}".format(default_css_path))

        self._do_update_preview() # 初期読み込み後にプレビューを更新

    def get_settings(self):
        """現在のチェックボックスの状態を辞書として取得"""
        settings = {
            'channel_icon': self.checkbox_channel_icon.isChecked(), # 新しい設定項目
            'video_title': self.checkbox_video_title.isChecked(),
            'video_description': self.checkbox_video_description.isChecked(),
            'video_thumbnail': self.checkbox_video_thumbnail.isChecked(),
            'video_meta': self.checkbox_video_meta.isChecked(),
            'comment_author': self.checkbox_comment_author.isChecked(),
            'comment_text': self.checkbox_comment_text.isChecked(),
            'comment_meta': self.checkbox_comment_meta.isChecked(),
            'reply_author': self.checkbox_reply_author.isChecked(),
            'reply_text': self.checkbox_reply_text.isChecked(),
            'reply_meta': self.checkbox_reply_meta.isChecked(),
        }
        return settings

    def set_settings(self, settings):
        """辞書からチェックボックスの状態を設定"""
        # 初期状態ですべてONにするため、デフォルト値をTrueに設定
        self.checkbox_channel_icon.setChecked(settings.get('channel_icon', True)) # 新しい設定項目
        self.checkbox_video_title.setChecked(settings.get('video_title', True))
        self.checkbox_video_description.setChecked(settings.get('video_description', True))
        self.checkbox_video_thumbnail.setChecked(settings.get('video_thumbnail', True))
        self.checkbox_video_meta.setChecked(settings.get('video_meta', True))
        self.checkbox_comment_author.setChecked(settings.get('comment_author', True))
        self.checkbox_comment_text.setChecked(settings.get('comment_text', True))
        self.checkbox_comment_meta.setChecked(settings.get('comment_meta', True))
        self.checkbox_reply_author.setChecked(settings.get('reply_author', True))
        self.checkbox_reply_text.setChecked(settings.get('reply_text', True))
        self.checkbox_reply_meta.setChecked(settings.get('reply_meta', True))

    def load_settings(self):
        """既定値とappdata内のユーザー設定を統合して読み込む"""
        try:
            fallback_defaults = {key: True for key in self.get_settings()}
            settings = self.config_store.load_settings(fallback_defaults)
            self.set_settings(settings)
            if self.settings_manager is None or not self.settings_manager.last_error:
                logmessages.info("[SETTINGS] event=load_complete")
            if self.settings_manager is not None and self.settings_manager.last_error:
                if self.settings_manager.save_blocked:
                    warning_text = (
                        "設定の読み込みまたは移行に問題があったため、安全な値で起動しました。\n"
                        "元のファイルは保全し、このセッションでは自動保存を停止します。\n{}"
                    ).format(self.settings_manager.last_error)
                else:
                    warning_text = (
                        "初回ユーザー設定ファイルを作成できませんでした。\n"
                        "このセッションの終了時に保存を再試行します。\n{}"
                    ).format(self.settings_manager.last_error)
                QMessageBox.warning(self, "設定読み込みエラー", warning_text)
        except json.JSONDecodeError:
            logmessages.error("[SETTINGS] event=load_failed error=JSONDecodeError")
            QMessageBox.warning(self, "設定読み込みエラー", "設定ファイルのJSON形式が不正です。")
        except Exception as e:
            logmessages.error("[SETTINGS] event=load_failed error={}".format(type(e).__name__))
            QMessageBox.warning(self, "設定読み込みエラー", str(e))

    def save_settings(self):
        """現在のチェックボックス状態をappdata内のユーザー設定へ保存する"""
        settings = self.get_settings()
        try:
            self.config_store.save_settings(settings)
            logmessages.info("[SETTINGS] event=save_complete")
            return True
        except Exception as e:
            logmessages.error("[SETTINGS] event=save_failed error={}".format(type(e).__name__))
            QMessageBox.warning(self, "設定保存エラー", str(e))
            return False

    def _ask_close_after_settings_save_failure(self):
        """通常の設定保存失敗時に、再試行・破棄・終了取消を選択させる。"""
        dialog = QMessageBox(self)
        dialog.setIcon(QMessageBox.Warning)
        dialog.setWindowTitle("設定保存エラー")
        dialog.setText(
            "表示項目の設定を保存できませんでした。\n"
            "保存を再試行するか、変更を保存せずに終了するか、終了を取り消してください。"
        )
        retry_button = dialog.addButton("再試行", QMessageBox.AcceptRole)
        discard_button = dialog.addButton(
            "保存せずに終了", QMessageBox.DestructiveRole
        )
        dialog.addButton("終了をキャンセル", QMessageBox.RejectRole)
        dialog.setDefaultButton(retry_button)
        dialog.exec_()

        if dialog.clickedButton() is retry_button:
            return "retry"
        if dialog.clickedButton() is discard_button:
            return "discard"
        return "cancel"

    def closeEvent(self, event):
        """設定保存に失敗した場合、通常エラーでは終了方法を選択させる。"""
        # 読み込み・移行失敗時は元ファイル保護が優先。起動時に警告済みのため、
        # 壊れた/読めない元データへの保存再試行は行わず終了を許可する。
        if self.settings_manager is not None and self.settings_manager.save_blocked:
            event.accept()
            return

        while True:
            if self.save_settings():
                event.accept()
                return

            # 保存処理中に保護状態へ移行した場合も、元ファイルを守って終了する。
            if self.settings_manager is not None and self.settings_manager.save_blocked:
                event.accept()
                return

            action = self._ask_close_after_settings_save_failure()
            if action == "retry":
                continue
            if action == "discard":
                event.accept()
                return
            event.ignore()
            return

    def load_html(self):
        """HTMLファイルを読み込みエディタに表示"""
        initial_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'default')
        filepath, _ = QFileDialog.getOpenFileName(self, "HTMLファイルを読み込む", initial_dir, "HTML Files (*.html);;All Files (*)")
        if filepath:
            self.html_editor.setPlainText(self.file_io.read_text(filepath))
            self.current_static_source = None
            self.current_css_path = None
            self._do_update_preview()

    def load_css(self):
        """CSSファイルを読み込みエディタに表示"""
        initial_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'default')
        filepath, _ = QFileDialog.getOpenFileName(self, "CSSファイルを読み込む", initial_dir, "CSS Files (*.css);;All Files (*)")
        if filepath:
            self.css_editor.setPlainText(self.file_io.read_text(filepath))
            self.current_css_path = filepath
            self._do_update_preview()

    def load_template_bundle_dialog(self):
        """既存テンプレートセットのHTML/CSSとstatic資産を読み込む。"""
        initial_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'custom_template_output')
        if not self.file_io.is_dir(initial_dir):
            initial_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'default')
        bundle_path = QFileDialog.getExistingDirectory(self, "テンプレートセットを選択", initial_dir)
        if not bundle_path:
            logmessages.info("[BUNDLE] event=load_cancelled")
            return
        try:
            html_content, css_content, static_source = load_template_bundle(
                bundle_path, file_io=self.file_io
            )
        except (OSError, ValueError) as error:
            logmessages.error(
                "[BUNDLE] event=load_failed reason=io_or_validation_error"
            )
            QMessageBox.warning(self, "読み込みエラー", str(error))
            return
        self.html_editor.setPlainText(html_content)
        self.css_editor.setPlainText(css_content)
        self.current_static_source = static_source
        self.current_css_path = (
            os.path.join(static_source, "css", "style.css")
            if static_source else None
        )
        self._do_update_preview()
        logmessages.info("[BUNDLE] event=load_complete")

    def save_template_bundle_dialog(self):
        """現在の編集内容を独立したテンプレートセットとして保存する。"""
        base_dir = os.path.dirname(os.path.abspath(__file__))
        output_root = os.path.join(base_dir, 'custom_template_output')
        base_name, accepted = QInputDialog.getText(self, "テンプレートセット保存", "テンプレート名:")
        if not accepted:
            logmessages.info("[BUNDLE] event=save_cancelled")
            return
        try:
            bundle_name = build_bundle_name(base_name)
        except ValueError as error:
            QMessageBox.warning(self, "名前が不正です", str(error))
            return
        target = os.path.join(output_root, bundle_name)
        overwrite = False
        if self.file_io.exists(target):
            answer = QMessageBox.question(
                self, "上書き確認", "同名のテンプレートセットが存在します。置き換えますか？",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No
            )
            if answer != QMessageBox.Yes:
                logmessages.info("[BUNDLE] event=overwrite_cancelled")
                return
            overwrite = True
        try:
            saved_path = save_template_bundle(
                output_root, base_name,
                self._apply_toggle_markers(self.html_editor.toPlainText()),
                self.css_editor.toPlainText(),
                static_source=self.current_static_source,
                overwrite=overwrite,
                file_io=self.file_io,
            )
        except (OSError, ValueError) as error:
            logmessages.error(
                "[BUNDLE] event=save_failed reason=io_or_validation_error"
            )
            QMessageBox.critical(self, "保存エラー", str(error))
            return
        self.save_settings()
        logmessages.info("[BUNDLE] event=save_complete")
        QMessageBox.information(self, "保存完了", "テンプレートセットを保存しました。\n{}".format(saved_path))


if __name__ == '__main__':
    # ログはQt GUI初期化前に準備し、起動時の診断情報も記録する。
    loggerconfig.initialize_logging()
    logmessages.info("PagerTemplateMaker を起動します。")

    # HiDPI スケーリングを有効にする
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_EnableHighDpiScaling)
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_UseHighDpiPixmaps)

    app = QApplication(sys.argv)
    designer = TemplateDesignerApp()
    designer.show()
    sys.exit(app.exec_())
