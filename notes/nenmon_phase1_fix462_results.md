# Phase 1 実装修正の実施記録（EVP-462 残存事項 R462-1〜R462-3）

- 実施日：2026-12-11
- 対象裁定：EVP-462（再々提出への裁定、VERDICT: REVISE）の技術項目 R462-1・R462-2・R462-3
- 実施範囲：技術側の修正のみ。英語の人間レビュー（R460-6 の残部）は所有者の領域であり、実施していない。
- 変更していないもの：凍結正本（`site/index.html`、`reading/content_data.json`、`notes/phase0-baseline/`）、設計文書、提出済みの監査提出物（`notes/phase1-audit-package/`、`notes/phase1-resubmission/`、`notes/phase1-resubmission2/`）。
- 検証の進め方：彼女の独立負例を再現する試験（`phase1/tests/fix462.mjs`、25 件）を先に作成し、修正前の実装で 13 件が失敗すること（負例の再現）を確認したうえで修正を行い、修正後は全件合格とした。

## R462-1 許可制御の実行経路の一貫性 ― 実施済み

許可判定器（`phase1/src/permission/index.mjs`）を全実行経路が一貫して利用する形にし、個別の条件式の追加ではなく接口そのものを改めた。

- **明示許可による上書きの廃止**（`phase1/src/monpu/basic.mjs`）：従来は `options.featurePermissions ?? deriveFeaturePermissions(...)` としており、明示的な許可が与えられると実効許可の導出結果が置き換わっていた。改訂後は、常時 Pmonpu の導出結果を実効許可とし、`options.featurePermissions` は追加の許可指定として「実効許可を狭めることだけができる」扱いにした。真理表どおりの挙動を試験で確認した：実効許可 true＋指定なし→許可／true＋true→許可／true＋false→拒否／true＋指定あり・対象キーなし→拒否（fail-closed）／false＋true→拒否（彼女の負例：上限 PRIVATE_ONLY の西洋占星術へ太陽の明示許可 true を与えても不成立）／false＋その他→拒否。
- **Pmonpu の成立判定への適用**：基本式の成立判定に、紋譜命術自身の許可（Pself）を含む Pmonpu 全体（`evaluateMonpuBasicPermissions`）を用いるよう変更した。要素の実効許可 Pe は統合参加と個別解釈の公開の双方を含む（従来の成立判定は統合参加のみを見ていたが、個別解釈の公開条件は統合参加条件に含まれるため、正本登録簿での成立・不成立の判定結果は変わらない）。紋譜命術自身の上限を PRIVATE_ONLY にした登録簿では、Pself を理由（`effective_level_not_integration_allowed`）に不成立になることを確認した。
- **提示判定の登録簿の一致**：`computeMonpuBasic` は実行に用いた登録簿を戻り値（`registry`）に含めて返し、`buildNarrativePlan`（`phase1/src/narrative/index.mjs`）は既定の登録簿ではなく、その登録簿で提示許可を判定するよう変更した。正本で成立した結果へ上限を下げた登録簿を結び付けると文章計画が生成されないことを確認した（従来は既定の登録簿を参照し生成されていた）。
- **使用規則と検査規則の一致**：基本式が実際に使用する写像規則（規則目録 `interpretation_rules.json` の、当該要素・要素キーに対応する規則）が登録簿に実在しなければ、その要素を理由 `rule_not_registered` として不成立にする検査を成立判定に追加した。彼女の負例（使用規則を登録簿から削除しても成立した）は解消した。あわせて文章計画側でも、実際に使用した根拠の写像規則 ID を提示許可の検査対象（追加規則）に含め、使用する規則集合と検査対象集合を一致させた。

## R462-2 継承の固定と混入検査の段階適用 ― 実施済み

- **継承範囲の固定**（新規 `phase1/src/permission/inherited_attribute_map_rules.mjs`）：属性写像規則の継承対象を、凍結正本から確認済みの 116 件に固定した明示一覧で管理する。一覧の各項目は規則 ID・版（規則目録の版 `1.0`）・内容（登録簿レコードの正規化 JSON）との対応を保持し、登録簿（`data/registry.json`）と規則目録の双方で全件一致を確認済みである。`isInheritedRule` の属性写像分岐は、従来の「接頭辞 `attribute_map.` ＋登録簿に存在」から「一覧に収録され、かつ登録簿側のレコード内容が一覧の内容と一致」へ変更した。彼女の負例（新規 ID `attribute_map.life_path.1.NEW` を登録しても継承を得ず、権利条件で拒否されること）と、同じ規則 ID でも内容が改変されれば継承を得ないことを試験で確認した。コード規則 11 件の明示一覧（`INHERITED_CODE_RULES`）は従来どおりである。
- **混入検査の段階適用**（`phase1/src/permission/contamination.mjs`）：公開段階表を配布データにも適用した。要素テキスト・解釈規則・属性の解釈文は解釈用データとして扱い、所属要素の実効公開許可が INTERPRETATION_ALLOWED 未満であれば検出する（新規の検出種別 `interpretation_data_below_level`／`interpretation_rule_below_level`。PRIVATE_ONLY の場合は従来の検出種別のまま）。属性の解釈文は、生成元の要素のうち少なくとも一つが INTERPRETATION_ALLOWED 以上であることを要する。許可の根拠の確認では、固定した属性写像の継承一覧も根拠として数える。
- **ビルド検査対象の追加**（`phase1/build/build.mjs`）：英語資源（`data/resources/en.json`）の解釈データ（要素テキスト・属性文）も混入検査の対象に追加した。彼女の負例（western の上限を CALCULATION_ONLY に変えた一時複製のビルド）は、太陽サインの解釈データを検出して失敗することを確認した（今回の固定三軸構成では動的除外ではなくビルド全体の失敗とする方式でよい、との裁定どおり）。正本のビルドは検出 0 件で成功する。

## R462-3 確定した名称・文案の実装反映 ― 実施済み

所有者の決定（2026-12-11、決定記録 `notes/nenmon_name_decision_2026-12-11.md`・`notes/nenmon_tagline_decision_2026-12-11.md`）を反映した。

- **登録簿**（`phase1/data/registry.json`）：紋譜命術の `name_ja_status`・`name_en_status` を `provisional` から `confirmed` へ変更し、各注記を決定記録への参照を含む確定の文面に改めた。
- **用語辞書**（`phase1/data/resources/glossary.json`）：Monpu の `en_status` を `confirmed` へ変更し、`basis` を決定の記録に改めた。辞書全体の状態注記からも U2-03 を未決事項として外した（他の命術の英語名の provisional 表記は U-06 の範囲として従来どおり残る）。
- **英語資源**（`phase1/data/resources/en.json`）：状態注記の「Monpu は仮称」の文面を確定の文面に改めた。
- **画面**（`phase1/data/resources/ui.json`）：日本語のブランド注記「紋譜命術（仮称）・基本式」→「紋譜命術・基本式」、英語の "Monpu (provisional name) — Basic Form" → "Monpu — Basic Form"、英語の説明文から "(provisional name)" を除いた。サイトの顔の文案（案1）を紹介文へ反映した：日本語の見出し「ひとつの誕生日。複数の命術。ひとつの紋譜。」、本文「生年月日から異なる命術の解釈を重ね、その根拠を残したまま、一つの人物像へ編み上げます。」、英語の見出し "One birthday. Many traditions. One portrait."。英語については決定文案が見出しの一文のみであるため、英語の本文（hero_body）は従来の説明文を維持した。
- **本文の完全一致への影響**：名称・文案はいずれも画面（UI 資源）と登録簿・辞書の範囲であり、鑑定書本文を生成する言語層の資源（`ja.json`・`en.json` の本文テンプレートと正本コンテンツ）には含まれない。回帰試験（ゴールデンケース 7 件の日本語本文のバイト単位照合）を含む全試験で完全一致を維持していることを確認した。日本語本文に名称表記が含まれる箇所は無い。

## 既存試験の変更

- `phase1/tests/stage4_en.mjs` の 1 件（英語名称の状態確認）：所有者の決定により名称が確定したため、期待値を「仮称として明示される」から「確定として明示される」へ更新した。確認項目の件数（41 件）と、名称の状態が明示的に記録されていることを検証する趣旨は変わらない。あわせて同ファイル冒頭の説明文も決定に合わせて改めた。
- `phase1/tests/harness.mjs` の実行対象に `fix462.mjs` を追加した。
- 凍結正本・ゴールデンケースの期待値は変更していない。

## 試験結果

- 新規試験 `phase1/tests/fix462.mjs`：25 件すべて合格（修正前は彼女の負例に相当する 13 件が失敗し、再現を確認済み）。
- 全試験（ハーネス）：既存 966 件＋新規 25 件＝991 件すべて合格。内訳：凍結照合 全件一致／smoke 53／stage2_content 14／stage2_calc 81／stage2_monpu 136／stage3_permission 32／stage3_narrative 50／stage3_report_ja 50／stage4_en 41／stage4_ui 14／regression 162（ゴールデンケース 7 件の全項目照合）／bilingual 56／fix460 230／fix461 47／fix462 25。
- ビルド：成功。混入検査は検出 0 件（`phase1/records/build_contamination_check.json`、対象 24 ファイル）。生成ページ（日英）に決定文案が反映され、仮称表記が残らないことを確認した。

## 作成・変更ファイル

新規：
- `phase1/src/permission/inherited_attribute_map_rules.mjs` ― 属性写像規則 116 件の固定継承一覧
- `phase1/tests/fix462.mjs` ― 本修正の検証試験（25 件）
- `notes/nenmon_phase1_fix462_results.md` ― 本記録

変更：
- `phase1/src/permission/index.mjs` ― 継承判定を固定一覧＋内容照合へ変更、`attributeMapRuleContent`・継承一覧の公開
- `phase1/src/permission/contamination.mjs` ― 公開段階表の配布データへの適用
- `phase1/src/monpu/basic.mjs` ― Pmonpu による成立判定、明示許可の狭小化のみ許可、使用規則の登録確認、登録簿の受け渡し
- `phase1/src/narrative/index.mjs` ― 提示判定が基本式と同じ登録簿を用いるよう変更、使用した写像規則を検査対象へ追加
- `phase1/build/build.mjs` ― 英語資源の解釈データを混入検査の対象へ追加
- `phase1/data/registry.json` ― 紋譜命術の名称状態を確定へ
- `phase1/data/resources/glossary.json` ― Monpu の状態を確定へ、辞書の状態注記を更新
- `phase1/data/resources/en.json` ― 状態注記を確定の文面へ
- `phase1/data/resources/ui.json` ― 正式名称の表記と決定文案の反映
- `phase1/tests/stage4_en.mjs` ― 名称状態の確認を確定の期待値へ更新（1 件）
- `phase1/tests/harness.mjs` ― `fix462.mjs` を実行対象へ追加
- `phase1/dist/` 一式と `phase1/records/build_contamination_check.json` ― ビルド再生成
