# Phase 1 実装修正の実施記録（EVP-461 残存事項 R461-1〜R461-5、R460-6 技術側準備）

- 実施日：2026-12-11
- 対象裁定：EVP-461（再提出への裁定、VERDICT: REVISE）の §4〜§8・§12
- 実施範囲：技術側の修正のみ。人間レビューそのものと文案の確定は所有者の領域であり、実施していない。
- 変更していないもの：凍結正本（`site/index.html`、`reading/content_data.json`、`notes/phase0-baseline/`）、設計文書、提出済みの監査提出物（`notes/phase1-audit-package/`、`notes/phase1-resubmission/`）。

## R461-1 実効許可の実行経路への適用と由来検証（BLOCKER）― 実施済み

- 基本式（`phase1/src/monpu/basic.mjs`）の成立判定は、既定で許可判定の実効許可の導出結果（`deriveFeaturePermissions`）を用いるよう変更した。従来の「登録簿 features の初期値から作る既定許可」は廃止した。
- 接口（`options.featurePermissions`）で明示された場合も含め、明示的に `true` でない要素は許可されていないものとして扱う（fail-closed）。彼女の負例（許可情報が空 `{}`）では全軸 `permission_denied` で不成立になることを試験で確認した。
- 由来検証を新設した：主軸ごとに計算結果を（命術 ID, 要素 ID）の組で照合し、由来命術の不一致は `provenance_mismatch`、重複は `duplicate_calculation_result`、契約不適合は `invalid_calculation_result` として不成立理由に記録し、材料にしない。許可判定の条件5（入力状態）にも由来命術の一致を追加した。彼女の負例（ライフパスの計算結果を `source_system_id=rokusei`・値 9 に偽装）では不成立となり、核が決まらず、文章計画も生成されないことを確認した。
- 不成立時の表示材料は `individual_results` として再構成した：主軸ごとに計算結果の公開可否（`present_calculation`）と個別解釈の公開可否（`present_interpretation`）を別々に判定する（裁定 §4.4 の段階表どおり。PRIVATE_ONLY＝双方不可／CALCULATION_ONLY＝計算結果のみ可／INTERPRETATION_ALLOWED＝双方可・統合不可／INTEGRATION_ALLOWED＝全て可、を合成登録簿による試験で確認）。`permitted_individual_results` は `present_calculation` が真の計算結果の一覧として互換のために残した。
- 統合許可が欠けた場合は方式A（`completion_status = not_established`／`basis_certainty = null`、部分的な基本式を生成しない）を維持した。
- 結果画面（`app.mjs`）の不成立表示は `individual_results` に基づくよう変更した：計算結果の公開が許可された要素だけを表示し、個別解釈の公開が許可された要素にのみ見出しと要素テキストを添える。
- 既存試験 `fix460` のうち旧セマンティクス（統合許可の否定＝表示材料からの除外）を固定していた 4 件の確認は、本裁定の段階表に合わせて更新した（期待値の変更はこの 4 件のみで、凍結正本・ゴールデンケースの期待値は変更していない）。

## R461-2 継承許可の限定とビルド混入検査（BLOCKER）― 実施済み

- 継承範囲を明示的な許可一覧 `INHERITED_CODE_RULES`（規則 ID・規則セット `monpu.basic.v1`・版 `1` の 11 件：競合解決 3 件＋文章生成 8 件）で管理するよう変更し、接頭辞による自動継承を廃止した。属性写像規則の継承は、登録簿に実在する規則である場合に限る。彼女の負例（未登録規則 `monpu.basic.narrative.nonexistent_new_rule`）は `rule_not_registered` で拒否されることを確認した。
- 混入検査（`contamination.mjs`）の対象を広げた：解釈規則について、要素の公開可否に加え、規則自身の公開許可（PRIVATE_ONLY を検出）、所属命術の公開上限（PRIVATE_ONLY を検出）、許可の根拠（登録簿にも継承の明示一覧にも無い規則を検出）を検査する。属性の解釈文（`attributes`）についても、公開可能な要素の写像規則によって生成される属性でなければ検出する。
- ビルド（`build.mjs`）は、コンテンツ本体に加えて規則目録と配布用登録簿の規則一式も検査対象とした。
- 彼女の負例（§5.2）を試験化した：規則 `attribute_map.life_path.1.LEAD` を PRIVATE_ONLY に変えた一時複製（規則目録側・登録簿側の 2 系統）でビルドが混入を検出して失敗し、検査記録に当該規則が記録されることを確認した。正本のビルドは検出 0 件で成功する。

## R461-3 出生情報の非送信（BLOCKER）― 実装済み（ブラウザ再検証が残る）

- ページ生成（`page.mjs`）を変更した：入力欄と送信ボタンは初期状態で `disabled` とし、入力欄から標準フォーム送信用の `name` 属性を除いた。
- 結果画面（`app.mjs`）は、送信イベントの登録が完了した後にだけ入力欄とボタンを有効化する。
- Node 側の確認（生成 HTML の構造：日英とも入力欄・ボタンが無効で `name` が無いこと、有効化が登録後に行われること、初期化完了後に有効化されること）は新規試験に含めた。
- **未確定事項：JavaScript 無効時・初期化失敗時に実際に通信が発生しないことの確認は、実ブラウザ試験（後続の別係）が必要である。** 本係では実装と構造確認までを行った。

## R461-4 データ契約の負例拒否（MAJOR）― 実施済み

- `BirthInput` の検証で暦上の実在日を検証するよう変更した（2023-02-30、1900-02-29、2023-04-31 を拒否。2000-02-29 は受理）。
- タイムゾーンは Phase 1 の確定値 `Asia/Tokyo` に限定した（基本契約自体は限定せず、Phase 1 の範囲検証で限定する。`America/New_York` は拒否）。
- 言語層の入口で計画全体の型付き参照の解決を検証するモジュール（`src/report/plan_references.mjs`）を新設し、日英双方の生成関数に組み込んだ。未解決の参照（`language_resource`／`integration_result`／`calculation_result`／`interpretation_evidence`）が 1 件でもあれば鑑定書を生成しない。彼女の負例（未解決の `language_resource` 参照の追加）で日英とも生成が拒否されることを確認した。
- `result_id` は基準日時（基準日）を含む形式 `monpu.basic:<生年月日>@<基準日>` に変更し、同じ生年月日でも基準日が異なれば別の結果として区別できるようにした。識別子の有効範囲は `phase1/records/result_id_scope.md` に明記した（保存機能の実装はしていない）。

## R461-5 計算根拠表示と静的紋章（MAJOR）― 実施済み

- 結果画面の第 5 層に「計算の根拠（出所）」を追加した：ライフパスの還元途中経過（月・日・年のステップ列と合計の還元列）、太陽黄経（近似式の説明と小数 2 桁の実測値）、日柱（I_day の式と値）、月支の判定、日干 × 月支による十二運の判定、文章の組み立て規則の説明。いずれも `CalculationResult` に保持済みの材料（トレース・値）から組み立てており、新規の占術計算は追加していない。
- 根拠カードにも計算根拠を添えた：太陽サインには太陽黄経（小数 1 桁）、十二運には日柱の併記と「日干 × 月支」、ライフパスがマスター数（11・22）の場合はその旨。
- 静的紋章は凍結サイトの既存 SVG（`viewBox="0 0 200 200"`、二重円・放射目盛り・回転した正方形・中央の「紋」）を移植して維持し、置き換えられていた簡易図形は除去した。
- 表示文言は UI テキスト（`ui.json`）に日英で追加した（ラベル・根拠文あわせて日英各 10 件）。この文言は結果画面の表示文であり、鑑定書本文ではない（レビュー対象との関係はレビューシート v2 の対応表に明記）。
- 現行互換の試験（本文の完全一致を含む回帰試験・日英一致試験）は全て合格し続けている。

## 英語レビューシートの補完（R460-6 の技術側準備）― 実施済み

- 新規版 `notes/nenmon_english_review_sheet_v2.md` を作成した（提出済みの旧シートは書き換えていない）。
- 英語資源の文字列項目の全件 363 件を対象とした。旧シートの 273 件（A〜G）に、未掲載だった 90 件を追加した：H. 属性別の課題・対処文 48 件、I. 年齢区分別の文章型 30 件、J. 十二運の名称 12 件。全件の分類と日本語原文の対応付けは機械的に検証し、未分類・原文欠落が無いことを確認した。
- 対応表を新設し、UI テキスト・用語辞書は鑑定書本文に含まれず本シートの対象外であること、生成された鑑定書（日英）の通読確認がレビュー範囲に含まれることを明記した。
- 判定欄は空欄のままである。人間レビューの実施は所有者の領域であり、本シートはその準備である。

## 試験結果

- 凍結照合（`npm run check:frozen`）：作業前・作業後とも全件一致。
- 全試験（`npm run test:harness`）：既存 12 スイート 919 件は全て合格を維持。新規スイート `tests/fix461.mjs`（47 件）を追加し、全 966 件が合格した。
- ビルド（`node build/build.mjs`）：成功。混入検査は検出 0 件（`phase1/records/build_contamination_check.json`）。

## 作成・変更ファイル

新規：
- `phase1/src/report/plan_references.mjs`
- `phase1/tests/fix461.mjs`
- `phase1/records/result_id_scope.md`
- `notes/nenmon_english_review_sheet_v2.md`
- 本記録 `notes/nenmon_phase1_fix461_results.md`

変更：
- `phase1/src/permission/index.mjs`（継承の明示一覧化、条件 5 への由来命術の一致の追加）
- `phase1/src/permission/contamination.mjs`（混入検査の対象拡大）
- `phase1/src/monpu/basic.mjs`（実効許可の導出の適用、由来検証、表示材料の分離、result_id への基準日の追加）
- `phase1/src/contracts/birth_input.mjs`（実在日の検証、タイムゾーンの Phase 1 限定）
- `phase1/src/report/ja.mjs`／`phase1/src/report/en.mjs`（入口での参照解決検証の組み込み）
- `phase1/src/ui/page.mjs`（フォームの初期無効化と name の除去）
- `phase1/src/ui/app.mjs`（初期化後の有効化、根拠表示、紋章の移植、不成立表示の判定変更）
- `phase1/data/resources/ui.json`（根拠表示のラベル・文言の日英追加）
- `phase1/build/build.mjs`（不要になった基本式の置換の撤去、検査対象ペイロードの拡大）
- `phase1/tests/fix460.mjs`（R461-1 の段階表に合わせた 4 件の確認の更新）
- `phase1/tests/harness.mjs`（fix461 の組み込み）
- `phase1/dist/` 一式と `phase1/records/build_contamination_check.json`（ビルドによる再生成）

## 未確定のまま残した事項

- R461-3 の実ブラウザ再検証（JavaScript 無効時・初期化失敗時に出生情報が通信されないことの確認）は後続の別係の担当として残る。
- 英語の人間レビュー（R460-6 本体）は未実施。レビューシート v2 はその技術側準備である。
- 名称（紋譜命術／Monpu）の重複・商標・先行使用の確認記録、U-13（サイトの顔となるメッセージの文案）、U-16（公開版とローカル正本のバイト同一性）は本係の範囲外であり、従来どおり未確定のままである。
- 本番公開は別ゲートであり、本修正は公開を承認するものではない。
