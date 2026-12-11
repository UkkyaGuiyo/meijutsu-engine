# 変更差分の一覧 ― EVP-461 提出版 → 最終候補版

- 作成日：2026-12-11
- 比較の基準：
  - 変更前：EVP-461 で提出した候補版のファイル集合123件（提出物マニフェスト `notes/phase1-resubmission/submission_manifest.json` の対象）。彼女の独立検証でアーカイブ照合 124/124 件が確認された版であり、候補版は同裁定 §1.1 の SHA-256 で特定されている。
  - 変更後：本再々提出の提出物マニフェスト対象151ファイル（`notes/phase1-resubmission2/submission_manifest.json`）。
- 変更種別はファイル単位（追加・変更・削除）。判定はサイズと SHA-256 の比較による。サイズはバイト単位で、変更前 → 変更後の順に記載する。
- 集計：変更 24件、追加 28件、削除 0件、無変更 99件。

## 変更（24件）

| パス | サイズ（変更前 → 変更後） |
|---|---|
| `phase1/build/build.mjs` | 9,391 → 9,249 |
| `phase1/data/resources/ui.json` | 7,389 → 10,394 |
| `phase1/dist/assets/app.mjs` | 11,940 → 17,315 |
| `phase1/dist/assets/data.mjs` | 263,903 → 266,748 |
| `phase1/dist/assets/src/contracts/birth_input.mjs` | 5,725 → 6,901 |
| `phase1/dist/assets/src/monpu/basic.mjs` | 18,799 → 23,002 |
| `phase1/dist/assets/src/permission/contamination.mjs` | 4,932 → 8,219 |
| `phase1/dist/assets/src/permission/index.mjs` | 20,920 → 22,751 |
| `phase1/dist/assets/src/report/en.mjs` | 20,570 → 20,895 |
| `phase1/dist/assets/src/report/ja.mjs` | 19,530 → 19,956 |
| `phase1/dist/assets/src/ui/page.mjs` | 3,625 → 4,080 |
| `phase1/dist/en/index.html` | 3,534 → 3,552 |
| `phase1/dist/index.html` | 3,602 → 3,620 |
| `phase1/records/build_contamination_check.json` | 996 → 1,096 |
| `phase1/src/contracts/birth_input.mjs` | 5,725 → 6,901 |
| `phase1/src/monpu/basic.mjs` | 19,026 → 23,002 |
| `phase1/src/permission/contamination.mjs` | 4,932 → 8,219 |
| `phase1/src/permission/index.mjs` | 21,244 → 23,075 |
| `phase1/src/report/en.mjs` | 20,797 → 21,122 |
| `phase1/src/report/ja.mjs` | 19,757 → 20,183 |
| `phase1/src/ui/app.mjs` | 11,940 → 17,315 |
| `phase1/src/ui/page.mjs` | 3,625 → 4,080 |
| `phase1/tests/fix460.mjs` | 19,652 → 20,099 |
| `phase1/tests/harness.mjs` | 1,144 → 1,160 |

変更の内容は R461-1〜R461-5 への対応であり、詳細は `notes/nenmon_phase1_fix461_results.md` にある。`dist/` 側はビルドで再生成した結果である。`phase1/tests/fix460.mjs` の変更は、R461-1 の段階表（計算結果の公開と個別解釈の公開の分離）に合わせて旧セマンティクスを固定していた4件の確認を更新したもので、凍結正本・ゴールデンケースの期待値は変更していない。

## 追加（28件）

| パス | サイズ（変更後） |
|---|---|
| `notes/elis_verdict_461_phase1_revise2.md` | 35,585 |
| `notes/nenmon_english_review_sheet_v2.md` | 149,827 |
| `notes/nenmon_name_decision_2026-12-11.md` | 6,496 |
| `notes/nenmon_phase1_browser_reverification_results.md` | 9,024 |
| `notes/nenmon_phase1_fix461_results.md` | 12,160 |
| `notes/phase1-resubmission2/README.md` | 5,404 |
| `notes/phase1-resubmission2/change_diff_list.md` | 本書（サイズは提出物マニフェストに記載） |
| `notes/phase1-resubmission2/r461_correspondence_table.md` | 10,959 |
| `notes/phase1-resubmission2/test_results.md` | 3,785 |
| `phase1/dist/assets/src/report/plan_references.mjs` | 4,172 |
| `phase1/records/r4613_browser/browser_results.json` | 17,437 |
| `phase1/records/r4613_browser/initfail_en.json` | 1,616 |
| `phase1/records/r4613_browser/initfail_en.png` | 91,558 |
| `phase1/records/r4613_browser/initfail_ja.json` | 1,610 |
| `phase1/records/r4613_browser/initfail_ja.png` | 110,856 |
| `phase1/records/r4613_browser/nojs_en.json` | 1,740 |
| `phase1/records/r4613_browser/nojs_en.png` | 91,558 |
| `phase1/records/r4613_browser/nojs_ja.json` | 2,293 |
| `phase1/records/r4613_browser/nojs_ja.png` | 110,856 |
| `phase1/records/r4613_browser/nojs_source_en.html` | 793 |
| `phase1/records/r4613_browser/nojs_source_ja.html` | 849 |
| `phase1/records/r4613_browser/normal_en.json` | 7,280 |
| `phase1/records/r4613_browser/normal_en.png` | 1,035,104 |
| `phase1/records/r4613_browser/normal_ja.json` | 7,488 |
| `phase1/records/r4613_browser/normal_ja.png` | 1,152,906 |
| `phase1/records/result_id_scope.md` | 1,386 |
| `phase1/src/report/plan_references.mjs` | 4,172 |
| `phase1/tests/fix461.mjs` | 24,191 |

追加の内訳：R461 修正の実施記録・裁定記録・名称決定記録・英語レビューシート新規版（5件）、実ブラウザ再検証の証拠（16件）、新規ソースと試験（3件）、識別子の有効範囲の記録（1件）、本再々提出の文書（4件のうち本書を含む）。

## 削除（0件）

- 削除されたファイルはない。
