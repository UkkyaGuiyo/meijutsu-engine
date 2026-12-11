# 変更差分の一覧 ― EVP-464 提出版 → 新候補版

- 作成日：2026-12-11
- 比較の基準：
  - 変更前：EVP-464 で提出した候補版のファイル集合170件（提出物マニフェスト `notes/phase1-resubmission4/submission_manifest.json` の対象）。彼女の独立検証でアーカイブ照合 171/171 件が確認された版であり、候補版 ZIP の SHA-256 は `028982f46d7c6074f78ef1f1db1216babf0390b1e011ac1a87a7d850c6c69ec0`。
  - 変更後：本再提出の提出物マニフェスト対象177ファイル（`notes/phase1-resubmission5/submission_manifest.json`）。
- 変更種別はファイル単位（追加・変更・削除）。判定はサイズと SHA-256 の比較による。サイズはバイト単位で、変更前 → 変更後の順に記載する。
- 集計：変更 8件、追加 7件、削除 0件、無変更 162件。

## 変更（8件）

| パス | サイズ（変更前 → 変更後） |
|---|---|
| `phase1/build/build.mjs` | 9,481 → 9,810 |
| `phase1/src/monpu/basic.mjs` | 30,226 → 32,545 |
| `phase1/src/permission/contamination.mjs` | 13,305 → 14,859 |
| `phase1/src/permission/index.mjs` | 28,767 → 34,189 |
| `phase1/dist/assets/src/monpu/basic.mjs` | 30,226 → 32,545 |
| `phase1/dist/assets/src/permission/contamination.mjs` | 13,305 → 14,859 |
| `phase1/dist/assets/src/permission/index.mjs` | 28,443 → 33,865 |
| `phase1/tests/harness.mjs` | 1,192 → 1,208 |

変更の内容は R464-1・R464-2 への対応であり、詳細は `notes/nenmon_phase1_fix464_results.md` にある。`dist/` 側はビルドで再生成した結果である（ビルドの再実行でバイト単位の無変更を確認済みで、再現性がある）。既存ファイルの変更は上記のソース3件・ビルド1件・その配布写し3件・試験ハーネス1件のみであり、凍結正本・ゴールデンケースの期待値は変更していない。なお `phase1/records/build_contamination_check.json` はビルド再生成の対象だが、内容（検査対象24ファイル・検出0件）が同一のため無変更に分類される。

## 追加（7件）

| パス | サイズ（変更後） |
|---|---|
| `notes/elis_verdict_464_phase1_revise5.md` | 7,079 |
| `notes/nenmon_phase1_fix464_results.md` | 7,609 |
| `notes/phase1-resubmission5/README.md` | （サイズは提出物マニフェストに記載） |
| `notes/phase1-resubmission5/change_diff_list.md` | 本書（サイズは提出物マニフェストに記載） |
| `notes/phase1-resubmission5/r464_correspondence_table.md` | （サイズは提出物マニフェストに記載） |
| `notes/phase1-resubmission5/test_results.md` | （サイズは提出物マニフェストに記載） |
| `phase1/tests/fix464.mjs` | 15,765 |

追加の内訳：R464 修正の実施記録・裁定記録（2件）、新規試験（1件）、本再提出の文書（4件）。

## 削除（0件）

- 削除されたファイルはない。
