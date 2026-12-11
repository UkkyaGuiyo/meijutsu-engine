# 英語レビューシート対象版の同一性対応記録

- 作成日：2026-12-11
- 目的：英語レビューシート新規版（`notes/nenmon_english_review_sheet_v2.md`）が対象とした英語リソース版と、名称確定後の現行版との同一性対応を記録する。レビューシート自体は提出済みのため書き換えず、本記録で対応を示す。

## 対象の2版

| 版 | ファイル | サイズ | SHA-256 |
|---|---|---|---|
| レビューシート記載版 | `phase1/data/resources/en.json`（シート作成時点） | 73,074 バイト | `5f355ac02d3a0b0ea2ea39dce9dfa6edf415921ad8e101e317922ec721d42e37` |
| 現行版 | `phase1/data/resources/en.json`（名称確定の反映後） | 73,099 バイト | `dfd619bd56ce12d1711f85ad710ce9599919190196f0296dbb4047a562fc49e6` |

- レビューシート記載版の実物は、第2回提出物のアーカイブ `notes/phase1-resubmission2/phase1_audit_evidence_final_2026-12-11.zip` 内の `phase1-audit-evidence/phase1/data/resources/en.json` として保存されており、取り出して照合した結果、サイズ・SHA-256 ともシートの記載値と一致した。
- 現行版の SHA-256 は、第3回提出物のアーカイブ（`notes/phase1-resubmission3/`）に収録された版とも一致する。

## 比較方法と結果

両版を JSON として読み込み、全キー・全値を再帰的に構造比較した。

- **差異は1件のみ**：`meta.status` の文面。
  - 記載版：「…The English name 'Monpu' remains provisional under U2-03.」（名称は仮のまま、という注記）
  - 現行版：「…The English name 'Monpu' was confirmed by the owner on 2026-12-11 (U2-03 decided).」（名称が 2026-12-11 に所有者によって確定した、という注記）
- **本文・テンプレートの変更は0件**：上記以外の全項目（レビュー対象の文字列363件を含む本文・テンプレート・用語の全て）は完全に一致した。
- 両版とも `text_resource_version` は 1.0.0、`template_version` は 1.0.0 で変わらず、`meta.human_review_status` は両版とも `PENDING_HUMAN_REVIEW` のままである。

## 結論

レビューシート v2 の審査対象の内容は、名称確定に伴う `meta.status` の注記の更新を除き、現行の `en.json` と同一である。したがって、提出済みのレビューシートは現行版に対するレビュー記録としてそのまま有効であり、シートの書き換えは不要である。
