# 実データRAWプレビュー

## 目的

`dev/real-data/` に手動配置したYouTube RAWデータを読み込み、Makerの既存テンプレートとJinja2プレビューで表示を検証する。通常プレビューと開発用RAWケースの検出・選択には混在させない。

実データは読み取り専用で扱う。MakerはRAW JSON、既存の `index.html`、`static/` 以下の比較資料を編集・削除しない。

## 配置契約

```text
dev/
  real-data/
    <dataset-directory>/
      video_info_raw_<video-id>.json
      channel_info_raw_<channel-id>.json
      comments_raw_<video-id>.json
      comment_replies_raw_<video-id>.json
      index.html                 # 比較資料。読み込み対象外
      static/css/style.css       # 比較資料。読み込み対象外
```

- `video_info_raw_*.json`：動画APIレスポンス形式。`items[0].id` が動画ID。
- `channel_info_raw_*.json`：チャンネルAPIレスポンス形式。`items[0].id` がチャンネルID。
- `comments_raw_*.json`：ページオブジェクトの配列。各ページの `items` にコメントスレッドを格納。
- `comment_replies_raw_*.json`：`parent_id` と `raw_responses` を持つグループ配列。各レスポンスの `items` に返信を格納。

各プレフィックスに一致するJSONはデータセット直下に1ファイルだけ配置する。データセットフォルダーは `dev/real-data/` の直下に置く。再帰探索はしない。

## 検証・変換

1. 4ファイルを `FileIOAdapter` 経由で読み込む。
2. 動画・チャンネルのIDと関連、コメント全ページの動画ID・チャンネルIDを検証する。
3. コメントスレッドの `id` を親ID索引として使う。
4. 返信グループの `parent_id` と返信の `snippet.parentId` を検証し、親スレッドの `replies.comments` に結合する。
5. 重複ID、未知の親ID、不正なページやレスポンス構造は読み込みエラーとして報告する。
6. 既存の `build_preview_context()` とテンプレート描画経路を使う。

既存の開発用ケースが使う埋め込み返信形式も維持する。

## GUI操作

1. 「実データプレビュー」の「データ再検出」で一覧を更新する。
2. データセットを選び「実データ読込」を押す。
3. 読込中は開発用ケース選択を無効にする。
4. 「実データプレビュー終了」で直前の通常/開発用プレビューへ戻る。

HTML/CSS編集内容、表示項目チェック状態、テンプレートセットの参照状態は変更しない。実データ選択は永続化しない。

## ローカル手動確認

Windows 7 / Python 3.8.10 のローカル実データセットで確認する。

- [ ] 4ファイルが検出される。
- [ ] コメント3ページ（100、100、41件）がすべてプレビューに反映される。
- [ ] 返信11グループ・18件が親コメントに結合される。
- [ ] RAW/比較用ファイルが変更されない。
- [ ] プレビュー終了後、直前のプレビューに戻る。
- [ ] HTML/CSS、表示項目、テンプレート参照状態が保持される。

件数は2026-11-30取得データでの照合値であり、将来のデータセットに固定する条件ではない。
