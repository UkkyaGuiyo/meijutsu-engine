# 変更差分の一覧 ― 修正前アーカイブ → 修正後候補版

- 作成日：2026-12-11
- 比較の基準：
  - 修正前：EVP-460 の監査対象として保存した候補版のファイル集合91件（旧提出物マニフェスト対象90件＋旧マニフェスト自身）。実体は `phase1/records/phase1_audit_evidence_pre460fix_2026-12-11.zip` に保存され、サイズ・SHA-256 は旧マニフェスト記載値と全件一致を確認済み。
  - 修正後：本再提出の提出物マニフェスト対象123ファイル（`notes/phase1-resubmission/submission_manifest.json`）。
- 変更種別はファイル単位（追加・変更・削除）。サイズはバイト単位で、変更前 → 変更後の順に記載する。
- 集計：変更 8件、追加 32件、削除 0件、無変更 83件。

## 変更（8件）

| パス | サイズ（変更前 → 変更後） |
|---|---|
| `phase1/data/resources/en.json` | 48,761 → 73,074 |
| `phase1/data/resources/ui.json` | 7,064 → 7,389 |
| `phase1/dist/assets/app.mjs` | 10,447 → 11,940 |
| `phase1/dist/assets/data.mjs` | 239,725 → 263,903 |
| `phase1/dist/assets/src/monpu/basic.mjs` | 17,851 → 18,799 |
| `phase1/src/monpu/basic.mjs` | 18,078 → 19,026 |
| `phase1/src/ui/app.mjs` | 10,447 → 11,940 |
| `phase1/tests/harness.mjs` | 1,128 → 1,144 |

変更の内容は R460-2（要素テキスト35件の英語全文の追加、根拠カード表示の新設）と R460-3（不成立時の個別結果の表示）への対応であり、詳細は `notes/nenmon_phase1_fix460_results.md` にある。`dist/` 側はビルドで再生成した結果である。

## 追加（32件）

| パス | サイズ（変更後） |
|---|---|
| `notes/elis_verdict_460_phase1_revise.md` | 28,905 |
| `notes/nenmon_phase1_browser_verification_results.md` | 9,677 |
| `notes/nenmon_phase1_fix460_results.md` | 14,914 |
| `notes/nenmon_phase1_stage4_results_correction.md` | 2,723 |
| `notes/phase1-resubmission/README.md` | 3,655 |
| `notes/phase1-resubmission/change_diff_list.md` | 本書（サイズは提出物マニフェストに記載） |
| `notes/phase1-resubmission/english_review_sheet.md` | 106,926 |
| `notes/phase1-resubmission/r460_correspondence_table.md` | 7,035 |
| `notes/phase1-resubmission/test_results.md` | 2,412 |
| `phase1/records/audit_evidence_archive_record.json` | 1,090 |
| `phase1/records/glossary_evidence.md` | 17,387 |
| `phase1/records/phase1_audit_evidence_pre460fix_2026-12-11.zip` | 367,117 |
| `phase1/records/r4604_browser/browser_results.json` | 11,536 |
| `phase1/records/r4604_browser/invalid_en.png` | 94,769 |
| `phase1/records/r4604_browser/invalid_ja.png` | 110,803 |
| `phase1/records/r4604_browser/network_invalid_en.json` | 9,210 |
| `phase1/records/r4604_browser/network_invalid_ja.json` | 9,204 |
| `phase1/records/r4604_browser/network_nojs_en.json` | 3,087 |
| `phase1/records/r4604_browser/network_nojs_ja.json` | 3,075 |
| `phase1/records/r4604_browser/network_normal_en.json` | 9,042 |
| `phase1/records/r4604_browser/network_normal_ja.json` | 9,036 |
| `phase1/records/r4604_browser/network_not_established_en.json` | 9,051 |
| `phase1/records/r4604_browser/network_not_established_ja.json` | 9,045 |
| `phase1/records/r4604_browser/nojs_after_submit_en.png` | 94,221 |
| `phase1/records/r4604_browser/nojs_after_submit_ja.png` | 114,255 |
| `phase1/records/r4604_browser/nojs_source_en.html` | 3,535 |
| `phase1/records/r4604_browser/nojs_source_ja.html` | 3,603 |
| `phase1/records/r4604_browser/normal_en.png` | 1,051,669 |
| `phase1/records/r4604_browser/normal_ja.png` | 1,235,609 |
| `phase1/records/r4604_browser/not_established_en.png` | 137,680 |
| `phase1/records/r4604_browser/not_established_ja.png` | 154,996 |
| `phase1/tests/fix460.mjs` | 19,652 |

追加の内訳：監査対応の実施記録・訂正記録・裁定記録 4件、再提出文書 5件（本書を含む）、修正前候補版の保存アーカイブとその保存記録 2件、U-06 の証拠記録 1件、実ブラウザ試験の証拠 20件、R460 対応の検証試験 1件。

## 削除（0件）

- 削除されたファイルはない。

## 無変更（83件）

- 修正前の集合のうち83件は、サイズ・SHA-256 ともに無変更である（凍結正本に関わるファイル、登録簿、データ契約、計算・文章計画・言語層の各ソース、正本データ、基準照合の記録等）。
- 提出済みの監査提出物（`notes/phase1-audit-package/`）は全て無変更であり、本再提出のマニフェスト対象にも同じ内容で含まれている。
