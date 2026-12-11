# Phase 1 統合実施記録（第1〜第4段階）

各段階の実施記録の正本は `notes/nenmon_phase1_stage1_results.md`〜
`nenmon_phase1_stage4_results.md` であり、本書はその統合要約である。

## 第1段階（P1-01〜P1-03）検証環境と基盤

- 検証環境ツリー `phase1/`（data／src／build／dist／tests／records）を新設し、
  公開中の成果物と分離した。凍結対象25ファイルを `phase1/records/frozen_hashes.json`
  に固定した。
- 6データ契約（BirthInput／CalculationResult／InterpretationEvidence／IntegrationResult／
  NarrativePlan／LocalizedReport）を `phase1/src/contracts/` に実装した。方式A の相互条件、
  template_args への自然言語混入の機械的拒否、未知メジャー版の拒否を含む。
- 登録簿 `phase1/data/registry.json` に紋譜命術を第20命術として登録した
  （SYNTHESIS／ORIGINAL、規則セット monpu.basic.v1 active、monpu.extended.v1 予約）。
  SystemId はエンジンの実在モジュール名を優先し、設計側の例示との相違は1件のみ
  （western_astrology ではなく western）を付番記録に残した。
- 試験：smoke 53件合格。

## 第2段階（P1-04〜P1-06）正本データ・計算・基本式

- 正本データを整備した（コンテンツはバイト単位で一致）。サイト実装内にのみ存在した
  定義（STAGE_RELEVANCE 等）を `phase1/data/content/site_definitions.json` へ正本化した
  （U2-08 の閉鎖証拠）。属性写像の規則116件を付番し、目録と登録簿へ登録した。
  翻訳対象685件を一覧化した。
- 計算アダプターが7要素を CalculationResult で生成する。代表値の要素は
  CONDITIONAL／REPRESENTATIVE とし、欠落入力では全要素 NONE で推測補完しない。
- 基本式（M01〜M12）を移行し、IntegrationResult として固有結果を生成する。
  不成立時は方式A で部分生成しない。
- ゴールデンケース7件は計算値・属性集計・並び順・核・第2位・強化・競合・解決文・
  悩み選定・年齢文脈が全件一致した。
- 試験：stage2_content 14件・stage2_calc 81件・stage2_monpu 136件合格。

## 第3段階（P1-07〜P1-09）許可・文章計画・日本語言語層

- 許可判定の本体を実装した（実効許可は全条件の AND、理由コードつき）。混入検査器
  `phase1/src/permission/contamination.mjs` を実装し、Phase 1 成果物への検査で混入0件。
  ビルド工程への組み込みは第4段階の残件とした。
- 文章計画（NarrativePlan）を分離し、自然言語を含まない形にした。
- 日本語言語層 `phase1/src/report/ja.mjs` を実装した。ゴールデンケース7件の日本語本文は
  基準成果物の reading.txt と7件全件で完全一致（差分0件）。
- 試験：stage3_permission 32件・stage3_narrative 50件・stage3_report_ja 50件合格。
- 未検証のまま残る分岐：類型G の解決文と悩みの競合駆動分岐はゴールデンケースに
  現れないため本文照合では未検証（規則の移植と材料の照合は済み）。

## 第4段階（P1-10〜P1-12）英語・結果画面・試験と提出物

- P1-10：英語の言語資源 `phase1/data/resources/en.json`、用語辞書
  `phase1/data/resources/glossary.json`、UI テキスト正本 `ui.json`、英語言語層
  `phase1/src/report/en.mjs` を整備した。英語名称は仮称のまま明示した。
  同じ文章計画から日英両方の鑑定書が生成できる。
- P1-11：検証環境の結果画面を構築した（日本語は既存 URL 互換、英語は /en/、
  hreflang 相互参照、5層構成）。混入検査をビルド工程へ組み込み、残件を閉鎖した。
  本番への反映は行っていない。
- P1-12：回帰試験の正式版（162件）と日英一致試験（56件）を自動化し、全試験を
  ハーネスに統合した。規則と実装の対応表を作成し、本提出物を整備した。
- 詳細は第4段階の実施記録（stage4_results）を参照。

## 全体を通じた原則の遵守

- 凍結正本（公開中サイト・基準成果物・設計文書）は一切変更していない。
- 外部依存・第三者スクリプトは導入していない。実行環境は Node v24.22.1。
- 確定できない事項は未確定のまま記録し、推測で埋めていない
  （英語名称・意味領域 ID・人間レビュー等）。
