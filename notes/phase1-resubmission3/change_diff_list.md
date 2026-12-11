# 変更差分の一覧 ― EVP-462 提出版 → 新候補版

- 作成日：2026-12-11
- 比較の基準：
  - 変更前：EVP-462 で提出した候補版のファイル集合151件（提出物マニフェスト `notes/phase1-resubmission2/submission_manifest.json` の対象）。彼女の独立検証でアーカイブ照合 152/152 件が確認された版であり、候補版 ZIP の SHA-256 は `6c51a75ed12f3f8cdbd28bdaf43af299754da657eb5d78d8b163a93f04b51343`。
  - 変更後：本再提出の提出物マニフェスト対象162ファイル（`notes/phase1-resubmission3/submission_manifest.json`）。
- 変更種別はファイル単位（追加・変更・削除）。判定はサイズと SHA-256 の比較による。サイズはバイト単位で、変更前 → 変更後の順に記載する。
- 集計：変更 19件、追加 11件、削除 0件、無変更 132件。

## 変更（19件）

| パス | サイズ（変更前 → 変更後） |
|---|---|
| `phase1/build/build.mjs` | 9,249 → 9,481 |
| `phase1/data/registry.json` | 44,811 → 45,031 |
| `phase1/data/resources/en.json` | 73,074 → 73,099 |
| `phase1/data/resources/glossary.json` | 31,182 → 31,332 |
| `phase1/data/resources/ui.json` | 10,394 → 10,437 |
| `phase1/dist/assets/data.mjs` | 266,748 → 267,014 |
| `phase1/dist/assets/src/monpu/basic.mjs` | 23,002 → 25,937 |
| `phase1/dist/assets/src/narrative/index.mjs` | 9,828 → 10,369 |
| `phase1/dist/assets/src/permission/contamination.mjs` | 8,219 → 11,342 |
| `phase1/dist/assets/src/permission/index.mjs` | 22,751 → 24,370 |
| `phase1/dist/en/index.html` | 3,552 → 3,516 |
| `phase1/dist/index.html` | 3,620 → 3,527 |
| `phase1/records/build_contamination_check.json` | 1,096 → 1,159 |
| `phase1/src/monpu/basic.mjs` | 23,002 → 25,937 |
| `phase1/src/narrative/index.mjs` | 9,828 → 10,369 |
| `phase1/src/permission/contamination.mjs` | 8,219 → 11,342 |
| `phase1/src/permission/index.mjs` | 23,075 → 24,694 |
| `phase1/tests/harness.mjs` | 1,160 → 1,176 |
| `phase1/tests/stage4_en.mjs` | 4,735 → 4,756 |

変更の内容は R462-1〜R462-3 への対応であり、詳細は `notes/nenmon_phase1_fix462_results.md` にある。`dist/` 側と `phase1/records/build_contamination_check.json` はビルドで再生成した結果である。既存試験の変更は `phase1/tests/stage4_en.mjs` の1件（名称状態の確認を、所有者の決定による確定の期待値へ更新。件数と趣旨は不変）と、`phase1/tests/harness.mjs`（`fix462` を実行対象へ追加）のみで、凍結正本・ゴールデンケースの期待値は変更していない。

## 追加（11件）

| パス | サイズ（変更後） |
|---|---|
| `notes/elis_verdict_462_phase1_revise3.md` | 7,120 |
| `notes/nenmon_phase1_fix462_results.md` | 11,565 |
| `notes/nenmon_tagline_candidates_2026-12-11.md` | 3,466 |
| `notes/nenmon_tagline_decision_2026-12-11.md` | 921 |
| `notes/phase1-resubmission3/README.md` | 4,708 |
| `notes/phase1-resubmission3/change_diff_list.md` | 本書（サイズは提出物マニフェストに記載） |
| `notes/phase1-resubmission3/r462_correspondence_table.md` | 10,454 |
| `notes/phase1-resubmission3/test_results.md` | 3,786 |
| `phase1/dist/assets/src/permission/inherited_attribute_map_rules.mjs` | 40,326 |
| `phase1/src/permission/inherited_attribute_map_rules.mjs` | 40,326 |
| `phase1/tests/fix462.mjs` | 15,309 |

追加の内訳：R462 修正の実施記録・裁定記録・文案の決定記録と候補の記録（4件）、新規ソースと試験（3件）、本再提出の文書（4件のうち本書を含む）。

## 削除（0件）

- 削除されたファイルはない。
