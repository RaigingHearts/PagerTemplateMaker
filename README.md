# PagerTemplateMaker (移行スナップショット)

このディレクトリは、独立リポジトリ `PagerTemplateMaker` の初期化用スナップショットです。

## 移行元

- Repository: `RaigingHearts/Youtube_Comments_Pager`
- Reference commit: `cd0dc71fb85d0e9fc8653f8633351d7c97489a55`
- Source path: `pager_template_maker/`
- Migration type: file snapshot (source commit history is not imported)

## Contents

- `main.py`: 現行メーカー実装のスナップショット
- `config.json`: プレビュー表示設定
- `default/`: 通常プレビュー用の同梱ダミーデータとテンプレート
- `dev/`: 開発者向けのダミーケース
- `docs/reference/images/`: UI検討・実稼働画面の参考画像
- `tests/`: プレビューサンプルの整合性テスト

## Migration notes

このスナップショットは独立移行の足場であり、単独リポジトリとしての動作確認済みリリースではありません。

- `main.py` のHTML/CSS保存処理には、旧Pagerとの自動コピー処理が残っています。独立したMakerの保存・手動受け渡し仕様に切り替える必要があります。
- `requirements.txt` はMakerが直接importするパッケージを記載しています。Windows 7 / Python 3.8.10での依存バージョン確定は別途検証します。
- 実データは含めません。開発者用の実データケースは個別に手動配置し、Git管理対象外とします。
- リリース配布用ではなく、開発者個人の作業用リポジトリとして扱います。

## Initial source files

各ファイルの移行元は上記参照コミットに固定されています。今後の独立開発では、このスナップショットを初期状態としてMaker側で変更します。


## テンプレートセットの保存と受け渡し

GUIの「セット保存」から名前を指定すると、Makerルートの
`custom_template_output/<名前>_commentspager_template/` に保存します。
セットには `template.html` と `static/css/style.css` を含めます。
既存セットと同名の場合は、確認後に置き換えます。保存処理は一時フォルダで
セットを組み立ててから配置し、失敗時には既存セットを復元します。

別のテンプレートセットを編集する場合は「セット読込」でセットのフォルダを
選択します。読み込んだセットの `static/` 以下にある追加ファイルは階層を
維持して次回保存へ引き継ぎ、CSSエディターの内容を
`static/css/style.css` に反映します。

Pagerへ渡すときは、生成されたセットフォルダを手動でPagerの
`templates/` 直下へコピーしてください。MakerはPagerのインストール先を
探索したり、直接更新したりしません。


### 表示項目の確定

標準HTMLテンプレートでは、表示項目ごとに次のHTMLコメントマーカーでブロックを囲みます。

- `<!-- ITEM_KEY_START -->`
- `<!-- ITEM_KEY_END -->`

Makerの表示項目チェックがONの場合はマーカーだけを除去し、OFFの場合はブロック全体を除去します。この処理はプレビューと「セット保存」の両方で共通です。保存される `template.html` は表示項目の選択を反映した完成HTMLとなり、Pager側で表示項目を再選択する機能は必要ありません。

テンプレートを独自編集する場合も、切り替えたい範囲を同じ項目キーのSTART/ENDマーカーで囲んでください。マーカーのないHTMLはそのまま残ります。
