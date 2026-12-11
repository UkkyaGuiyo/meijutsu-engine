# 変更差分の一覧 ― EVP-463 提出版 → 新候補版

- 作成日：2026-12-11
- 比較の基準：
  - 変更前：EVP-463 で提出した候補版のファイル集合162件（提出物マニフェスト `notes/phase1-resubmission3/submission_manifest.json` の対象）。彼女の独立検証でアーカイブ照合 163/163 件が確認された版であり、候補版 ZIP の SHA-256 は `2489c8a85304d38128fc0c2acf5709847b67f49642e1db7ede059a35d67bbf19`。
  - 変更後：本再提出の提出物マニフェスト対象170ファイル（`notes/phase1-resubmission4/submission_manifest.json`）。
- 変更種別はファイル単位（追加・変更・削除）。判定はサイズと SHA-256 の比較による。サイズはバイト単位で、変更前 → 変更後の順に記載する。
- 集計：変更 7件、追加 8件、削除 0件、無変更 155件。

## 変更（7件）

| パス | サイズ（変更前 → 変更後） |
|---|---|
| `phase1/src/monpu/basic.mjs` | 25,937 → 30,226 |
| `phase1/src/permission/contamination.mjs` | 11,342 → 13,305 |
| `phase1/src/permission/index.mjs` | 24,694 → 28,767 |
| `phase1/dist/assets/src/monpu/basic.mjs` | 25,937 → 30,226 |
| `phase1/dist/assets/src/permission/contamination.mjs` | 11,342 → 13,305 |
| `phase1/dist/assets/src/permission/index.mjs` | 24,370 → 28,443 |
| `phase1/tests/harness.mjs` | 1,176 → 1,192 |

変更の内容は R463-1・R463-2 への対応であり、詳細は `notes/nenmon_phase1_fix463_results.md` にある。`dist/` 側はビルドで再生成した結果である（ビルドの再実行でバイト単位の無変更を確認済みで、再現性がある）。既存ファイルの変更は上記のソース3件・その配布写し3件・試験ハーネス1件のみであり、凍結正本・ゴールデンケースの期待値は変更していない。なお `phase1/records/build_contamination_check.json` はビルド再生成の対象だが、内容（検査対象24ファイル・検出0件）が同一のため無変更に分類される。

## 追加（8件）

| パス | サイズ（変更後） |
|---|---|
| `notes/elis_verdict_463_phase1_revise4.md` | 6,751 |
| `notes/nenmon_english_review_target_version_note.md` | 2,553 |
| `notes/nenmon_phase1_fix463_results.md` | 6,454 |
| `notes/phase1-resubmission4/README.md` | （サイズは提出物マニフェストに記載） |
| `notes/phase1-resubmission4/change_diff_list.md` | 本書（サイズは提出物マニフェストに記載） |
| `notes/phase1-resubmission4/r463_correspondence_table.md` | （サイズは提出物マニフェストに記載） |
| `notes/phase1-resubmission4/test_results.md` | （サイズは提出物マニフェストに記載） |
| `phase1/tests/fix463.mjs` | 13,607 |

追加の内訳：R463 修正の実施記録・裁定記録・英語レビュー対象版の同一性対応記録（3件）、新規試験（1件）、本再提出の文書（4件）。

## 削除（0件）

- 削除されたファイルはない。
