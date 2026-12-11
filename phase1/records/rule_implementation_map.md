# 規則と実装の対応表（Phase 1）

基本式の規則 M01〜M12（正本：`notes/nenmon_monpu_basic_spec_v1.md`）と、Phase 1 の実装
（モジュール・関数）・規則セットの版・依存元の対応一覧。Phase 1 完了条件2「規則仕様」の証拠。

規則セット：`monpu.basic.v1`（登録簿 `phase1/data/registry.json`、状態 active、版 1.0）。
解釈規則の写像は `phase1/data/content/interpretation_rules.json`（116件、規則 ID MONPU-INT-001〜116）に
登録され、登録簿の規則セット `monpu.basic.v1` の `interpretation_rule_ids` から参照される。

| 規則 | 内容 | 実装（モジュール / 関数） | 依存元 |
|---|---|---|---|
| M01 | 入力の受付（基本式の入力条件） | `src/contracts/birth_input.mjs`（validateBirthInput）／ `src/monpu/basic.mjs`（computeMonpuBasic） | BirthInput 契約 |
| M02 | 対象命術の固定（由来3命術・主軸3要素） | `src/monpu/basic.mjs`（AXIS_FEATURES、SELECTED_SYSTEMS の検証） | 登録簿（紋譜命術の規則セット） |
| M03 | 計算状態の集約（要素単位） | `src/monpu/basic.mjs`（computeMonpuBasic の集約部） | CalculationResult 契約 |
| M04 | 属性変換（要素→意味属性） | `src/calc/index.mjs`（elementAttributes）／ 写像の正本は解釈規則116件 | 正本コンテンツデータ |
| M05 | 属性集計と強化（emphasis_cap） | `src/monpu/basic.mjs`（tallyAttributes、EMPHASIS_CAP=3） | 正誤表の確定（cap はデータ定義側にのみ存在し、件数3以上の文章分岐は悩みの章に実装） |
| M06 | 競合検出（対立軸の両極） | `src/monpu/basic.mjs`（detectConflicts、単一要素内の競合を含む） | 正本コンテンツデータ（属性の軸所属） |
| M07 | 解決類型（A〜G の判定と解決文） | `src/monpu/basic.mjs`（resolveConflict、文の生成は `src/report/ja.mjs`／`src/report/en.mjs`） | 改訂補遺 v2 の実測確定事項 |
| M08 | 核の決定（出現件数→役割順位） | `src/monpu/basic.mjs`（core 選定部、強化属性0件でも決まる） | 改訂補遺 v2 の実測確定事項 |
| M09 | 悩みの選定（STAGE_RELEVANCE 優先） | `src/monpu/basic.mjs`（selectConcern）／ 掲載順の正本は `data/content/site_definitions.json` | 正本化したサイト内定義（U2-08 閉鎖証拠） |
| M10 | 年齢文脈の付与 | `src/monpu/age_context.mjs`（ageStageFor、narrativeFrameFor、concernFor） | 正本コンテンツデータ（年齢区分） |
| M11 | 固有結果の確定（方式A：不成立時は部分生成なし） | `src/monpu/basic.mjs`（established 判定）／ `src/contracts/integration_result.mjs` | 正誤表 R458-2（方式A で確定） |
| M12 | 根拠の保持（採用根拠と依存関係） | `src/monpu/basic.mjs`（根拠の生成）／ `src/contracts/interpretation_evidence.mjs` | InterpretationEvidence 契約 |

## 規則セットと版

| 規則セット ID | 版 | 状態 | 備考 |
|---|---|---|---|
| monpu.basic.v1 | 1.0 | active | 基本式。主軸3要素・16属性・8対立軸 |
| monpu.extended.v1 | — | reserved | 詳細式（Phase 3B で定義） |

## 検証

- 回帰試験 `tests/regression.mjs`：ゴールデンケース7件で M01〜M12 の到達結果
  （計算・集計・核・競合・悩み・年齢・根拠・日本語本文）を全項目照合し、全件一致。
- 写像規則116件の目録照合は `tests/stage2_content.mjs`、基本式の規則照合は
  `tests/stage2_monpu.mjs` が担う。
