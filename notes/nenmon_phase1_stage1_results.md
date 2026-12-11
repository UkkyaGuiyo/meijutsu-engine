# Phase 1 実施記録：第1段階（P1-01〜P1-03）

- 実施日：2026-12-11
- 実施範囲：実装計画書 `nenmon_phase1_implementation_plan.md` §3 のパッケージ P1-01・P1-02・P1-03
- 実行環境：Node v24.22.1、外部依存なし
- 判定の総括：**P1-01・P1-02・P1-03 はいずれも完了。** 凍結正本は無変更（ハッシュ照合で確認）。未確定事項は §5 に明記した。

## 1. 作成したファイルの一覧（パスとサイズ）

全て新規作成。既存ファイルの変更は無い。

| パス | サイズ（バイト） |
|---|---|
| `phase1/README.md` | 3,037 |
| `phase1/package.json` | 366 |
| `phase1/data/registry.json` | 18,238 |
| `phase1/src/contracts/common.mjs` | 6,441 |
| `phase1/src/contracts/birth_input.mjs` | 5,725 |
| `phase1/src/contracts/calculation_result.mjs` | 6,135 |
| `phase1/src/contracts/interpretation_evidence.mjs` | 3,388 |
| `phase1/src/contracts/integration_result.mjs` | 6,837 |
| `phase1/src/contracts/narrative_plan.mjs` | 4,955 |
| `phase1/src/contracts/localized_report.mjs` | 2,664 |
| `phase1/src/contracts/index.mjs` | 1,749 |
| `phase1/tests/frozen_check.mjs` | 2,340 |
| `phase1/tests/smoke.mjs` | 10,438 |
| `phase1/tests/harness.mjs` | 827 |
| `phase1/records/frozen_hashes.json` | 4,873 |
| `phase1/records/schema_versions.json` | 668 |
| `phase1/records/p1_03_numbering.md` | 6,365 |
| `phase1/records/u16_check.md` | 1,895 |

このほか、計画書の構成案どおりの空ディレクトリ（`data/content/`、`data/resources/`、`src/calc/`、`src/monpu/`、`src/permission/`、`src/narrative/`、`src/report/`、`src/ui/`、`build/`、`dist/`、`tests/fixtures/`）に `.gitkeep`（0 バイト）を置いた。後続パッケージの成果物が入るまでの placeholder である。

## 2. P1-01 検証環境の構築と凍結正本の保全

完了条件（計画書 §3 P1-01）との照合：

| 条件 | 判定 | 根拠 |
|---|---|---|
| phase1/ ツリーが計画書の構成で構築されている | 完了 | `data/`（registry＋content＋resources）・`src/`（contracts／calc／monpu／permission／narrative／report／ui）・`build/`・`dist/`・`tests/`（＋fixtures）・`records/` を構築 |
| 凍結対象の全ファイルがハッシュで固定され、記録されている | 完了 | `records/frozen_hashes.json` に25ファイル（基準マニフェストの target_files 2件・artifacts 22件と、マニフェスト自体）を固定。固定に先立ち、基準マニフェストの記載値と実測値が全件一致することを確認した |
| 作業の前後で凍結正本のハッシュが一致する | 完了 | 作業開始時に基準マニフェストとの一致を確認し、本記録作成直前の最終照合でも全件一致（§4） |
| 空の試験ハーネスが起動する | 完了 | `tests/harness.mjs` が起動し、凍結照合と動作確認を集約実行する（回帰・日英一致の組み込みは P1-12） |
| U-16 の照合が実施され、結果が記録されている | 完了（留保つき） | `records/u16_check.md` に記録。公開版の可視テキスト（タイトル・見出し構成）はローカル正本と一致。ただし**バイト単位の同一性は未確認**（取得手段が抽出テキストのみを返すため）。移行作業自体は凍結したローカル正本から行うため妨げにならないが、公開判断の前には raw バイトでの再照合が必要 |

保全の仕組み：`tests/frozen_check.mjs` は凍結対象を読み取りのみで扱い、基準マニフェストの記載値と固定記録の双方と照合する。不一致の場合は終了コード 1 で失敗する。

## 3. P1-02 データ契約と型の基盤

6データ契約を ES Modules の検証として実装した（`src/contracts/`）。項目定義は改訂補遺 改訂2・改訂3・改訂6 と正誤表 §3 に従う。

| 条件 | 判定 | 根拠 |
|---|---|---|
| 6契約が確定した項目定義どおりに定義されている | 完了 | BirthInput（Phase 1 有効入力の判定を含む）／CalculationResult（値が確定した7要素の値型・trace の型を含む）／InterpretationEvidence／IntegrationResult（改訂3の項目）／NarrativePlan／LocalizedReport |
| 必須項目の欠落・値と値種別の矛盾・状態の相互条件違反を検証で検出できる | 完了 | smoke の異常系で確認（月の欠落、value=null かつ EXACT、NONE かつ値あり、ライフパスの値域外、依存種別 rule の混入 等） |
| 不成立時に basis_certainty が null でなければ検証で拒否される（方式A） | 完了 | IntegrationResult の相互条件として実装し、smoke で拒否を確認。成立時に basis_certainty が null の場合も拒否する |
| template_args へ自然言語の文章を直接埋め込めない形になっている | 完了 | 値は言語非依存スカラー（識別子形式の文字列・数値・真偽値）か型付き参照 `{ref_kind, ref_id, field}` のみ許可。空白・句読点を含む文字列は `natural_language_suspect` で拒否（smoke で確認） |
| スキーマ版が契約ごとに記録され、未知のメジャー版を拒否する | 完了 | `records/schema_versions.json` と `src/contracts/index.mjs` の SCHEMA_VERSIONS に記録。`"2.0"` は `unknown_major_version` で拒否（smoke で確認） |

実装上の判断（記録として残す）：

- 欠落値の扱いは設計の表記どおりとした。「必須（null 許可）」の項目はキーの存在を必須とし、null を許す。「任意」の項目はキー自体が無くてもよい。
- NarrativePlan の chapters は空配列を拒否する（章が無い文章計画は不正）。これは補遺（初版）補遺4 §4.6 の「空配列の可否は未定。推奨は拒否する」に対する本段階の判断であり、記録として明示する。
- 検証は型の検証であり、計算の正しさの検証ではない（計算は P1-04 以降）。

## 4. P1-03 登録簿の整備

`data/registry.json` に20命術を登録した。

| 条件 | 判定 | 根拠 |
|---|---|---|
| 紋譜命術が第20命術として登録され、型・起源・状態型・依存関係・規則セットが記録されている | 完了 | registration_no 20、型 SYNTHESIS、起源 ORIGINAL、計算実装状態 IMPLEMENTED、依存（由来命術3件・由来要素3件・内部依存要素4件）、規則セット `monpu.basic.v1`（active）と `monpu.extended.v1`（予約・未発動） |
| 許可条件（継承範囲の限定を含む）が登録簿に記録されている | 完了 | permission_condition に `Pmonpu = Pself ∧ ⋀[e ∈ Eused] Pe` と継承範囲（改訂1 §1.3）を明記。公開上限 INTEGRATION_ALLOWED の効力は継承範囲に限る旨を併記 |
| 紋譜命術が統合材料・カスタム候補集合から除外されている | 完了 | usable_as_integration_material = false、includable_in_custom_candidate_set = false |
| 既存19命術の登録枠が、設計で確定した初期値で用意されている | 完了 | 計算実装状態（IMPLEMENTED／PARTIAL：演禽・0学／UNIMPLEMENTED：太乙）と公開範囲の上限（候補 candidate／固定 fixed／確定 defined の区別を含む）を設計書 v2 §3.4 の初期値表どおりに登録 |
| 未確定事項は捏造されず、未確定として記録されている | 完了 | §5 を参照 |
| U2-02・U2-04・U2-06 の閉鎖証拠が作成されている | 完了 | `records/p1_03_numbering.md`（付番方針・付番一覧・彼女の例示 ID との照合・許可と依存関係の登録記録） |

登録に際しての判断（記録として残す）：

- **SystemId の付番方針**：計算エンジンの既存モジュール名を採用した。彼女の例示 ID との照合では、`numerology`・`four_pillars`・`monpu` が一致し、**`western_astrology` は採用せず、エンジンの実在モジュール名 `western` とした**（相違として付番記録に明記）。四柱推命はエンジンに専用モジュール名が無いため、彼女の例示 `four_pillars` を採用した。
- **検証状態の持ち方**：命術単位の verification_status は UNVERIFIED とし、要素単位の記録（features の3要素は VERIFIED）を正本とする旨を各エントリに注記した（設計書 v2 §3.4）。
- **要素レコード**：許可対象の3要素（life_path／sun_sign／twelve_stage）のみを登録し、列挙されていない全要素の初期値（PRIVATE_ONLY・統合禁止）を registry の default_feature_permission に明記した。
- **解釈規則の個別レコードは未登録**とした。RuleId の付番は P1-04・P1-06 の範囲であり、未登録の新しい規則は用いない原則とともに registry の interpretation_rules_note に記録した。

## 5. 動作確認の結果

`phase1/` で次を実行し、全て合格した（最終実行は本記録作成直前）。

- `npm run test:harness`：凍結正本の照合「全件一致」、smoke「53 件すべて合格」、「harness: 全ての確認が合格しました」。
- `npm run check:frozen`：凍結正本の照合「全件一致」。
- smoke の内訳：登録簿の読み込みと紋譜命術エントリの取得・型・起源・依存・循環防止・規則セット ID の確認、許可対象3要素の状態確認、星平会海の COMPOSITE 確定と他命術の型未確定の保持、太乙神数と現代分類術4種の上限確認、6契約の正常系・異常系の検証、Phase 1 入力判定（custom モード・紋譜命術自身の混入・構成命術の部分集合の拒否）。

## 6. 未確定のまま残した事項

| 事項 | 状態 | 扱い |
|---|---|---|
| U-16 公開版のバイト単位の同一性 | 未確認 | 可視テキストの一致のみ確認。公開判断の前に raw バイトで再照合（`records/u16_check.md`） |
| U2-01 紋譜命術の正式名称（日本語） | 未確定 | 「紋譜命術」は仮称のまま登録。確定は所有者の判断（Phase 1 完了前） |
| U2-03 紋譜命術の英語名称 | 未確定 | "Monpu" は仮称のまま登録（Phase 1 完了前） |
| U2-05 既存19命術の型分類 | 未確定 | 星平会海 = COMPOSITE のみ確定。他は null（未確定）のまま（Phase 2 以降） |
| 既存19命術の英語名称 | 未確定 | registry では null。確定したものとして記録していない |
| 既存命術の計算要素の個別レコード | 未登録 | 3要素以外は初期値（PRIVATE_ONLY・統合禁止）が適用される。各命術の接続時（Phase 2 以降）に登録 |
| 解釈規則の個別レコード（RuleId） | 未登録 | P1-04・P1-06 の範囲。未登録の規則は用いない原則を registry に記録済み |
| 権利確認状態（全命術） | UNVERIFIED | 設計どおり。U-02 の解消は別途（権利確認の実施）が必要 |

## 7. 第1段階の完了条件（計画書 §2）との照合

- P1-01〜P1-03 の完了条件が全て満たされている：**満たした**（U-16 は「照合の実施と結果の記録」という条件自体は満たし、バイト同一性の未確認を留保として明記した）。
- 凍結正本が無変更である：**確認済み**（最終照合で25ファイル全件一致）。
