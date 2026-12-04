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

- HTML/CSSはMaker内のテンプレートセットとして保存し、Pagerへは利用者が手動でコピーします。MakerからPagerへの自動コピーは行いません。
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

## 開発用RAWプレビューケース

GUI中央の「開発用プレビューケース」から、同梱 dev/ 直下の検証済みケースを選択できます。

- 起動時は常に「通常プレビュー」が選択され、従来どおり default/ のダミーJSONを使用します。
- 有効ケースは起動時に自動検出され、選択するとそのケースの動画・チャンネル・コメントJSON一式でプレビューします。
- 「ケース再検出」で dev/ を再走査できます。現在選択中のケースが引き続き有効なら選択を維持し、見つからなければ通常プレビューへ戻ります。
- 「検出結果」では有効ケース、無効ケースとその理由、ルート検出エラーを確認できます。無効ケースは選択候補に表示されません。
- ケース切替はHTML/CSSの編集内容、表示項目チェック、テンプレートセットやstatic資産の参照状態を変更しません。
- 選択状態は保存されず、アプリを再起動すると通常プレビューから始まります。
- dev/real-data/ は自動検出対象外です。実データをケースとして扱わないでください。

ケースは dev/<case-name>/ の直下に、次の3ファイルを一組で配置します。

- dummy-video-info.json
- dummy-channel-info.json
- dummy-comments.json

ケースのJSON形式や関連IDが不正な場合、そのケースだけが無効になります。他の有効ケースと通常プレビューは引き続き利用できます。
