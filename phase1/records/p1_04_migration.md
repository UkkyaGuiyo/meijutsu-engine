# 移行記録（P1-04）：正本データの整備

- 実施日：2026-12-11
- 対象パッケージ：実装計画書 §3 P1-04（正本データの整備）
- 移行ツール：`phase1/build/migrate_content.mjs`（生成／`--check` 照合）、`phase1/build/inventory_i18n.mjs`（翻訳対象の棚卸し）

## 1. コンテンツデータの移行

| 項目 | 内容 |
|---|---|
| 移行元（凍結正本） | `reading/content_data.json`（79,422 B、SHA-256 `fc0e7b2c634ab85adf31206f795f3bdfd79b365dbb08117cccaf20a574574c9d`） |
| 移行先 | `phase1/data/content/content_data.json` |
| 移行方法 | バイト単位の複製（計画書 §2.3 の「凍結した正本からの複製と移行記録」） |
| 照合結果 | 移行前後でサイズ・SHA-256 が一致。`node build/migrate_content.mjs --check` で再照合可能 |

あわせて、サイト埋め込みデータと正本 JSON の関係を再確認した。サイト側では CONTENT と AGE_STAGES が別変数であり、埋め込み CONTENT は content_data.json から age_stages を除いた部分と深い等価性で一致し、埋め込み AGE_STAGES は age_stages と一致する（移行スクリプトが毎回検証する）。

## 2. 実装内定義の正本化（U2-08）

サイト実装内にのみ存在した定義を、`phase1/data/content/site_definitions.json` へ正本化した。抽出は移行スクリプトが凍結正本を無変更で評価して機械的に行い、`--check` で再抽出との一致を照合できる。

| 定義 | 内容 | 典拠 |
|---|---|---|
| `stage_relevance` | 年齢区分 S0〜S9 ごとの関連属性リスト（M11.2 の選定順位） | 実装内定義 STAGE_RELEVANCE（U2-08 の対象） |
| `attr_phrase` | 核の属性の短い句 16件（M08） | 実装内定義 ATTR_PHRASE（U2-08 の対象） |
| `role_order`／`role_label` | 役割優先順位（M04）と役割名 | 実装内定義 ROLE_ORDER／ROLE_LABEL |
| `judge_set`／`exec_set` | 類型D の判断段階・実行段階の属性集合（M07.1） | 実装内定義 JUDGE_SET／EXEC_SET（実装では `{コード: 1}` の写像。正本ではコードの配列として保持） |
| `condition_axes`／`condition_text` | 類型C の対象軸（3軸）と条件文（8軸分、M07.2） | 実装内定義 CONDITION_AXES／CONDITION_TEXT |
| `calculation_constants` | 天干・地支・長生の地支 index・十二運キー・サインキー・サイン名・マスター数・曜日（M02） | 実装内定数群 |

U2-08 が名指しする STAGE_RELEVANCE・ATTR_PHRASE に加え、同種の実装内定義（競合解決の判定集合・計算定数）を併せて正本化した。値はいずれも変更していない。

## 3. 解釈規則の付番と登録（改訂補遺 改訂3 §3.6）

- 要素→属性の写像規則を、「1つの計算要素が1つの意味属性を出力する写像の1件」を1単位として付番した。規則 ID の形式は `attribute_map.<source_feature_id>.<element_key>.<attribute_id>`。
- 全35要素について、属性の掲載順（正本 JSON の配列順）を維持して **116件**（ライフパス 11要素×4 = 44、太陽サイン 12要素×3 = 36、十二運 12要素×3 = 36）を `phase1/data/content/interpretation_rules.json` に機械生成した。
- 同じ116件を登録簿 `phase1/data/registry.json` の `interpretation_rules` へ反映し、registry_version を 1.1 とした。**第1段階の成果物である登録簿を変更した理由**：登録簿自身の注記（interpretation_rules_note）が「解釈規則の個別レコードと RuleId の付番は P1-04・P1-06 の作業範囲」と定めており、本反映はその指定どおりの実施である。反映後も第1段階の smoke（53件）は全件合格する。
- 登録した規則は、改訂補遺 改訂1 §1.3 の継承範囲（現行データの要素→属性の写像）のみであり、全件に公開許可 INTEGRATION_ALLOWED・統合許可 allowed を記録した。

## 4. 翻訳対象の棚卸し（設計書 v2 §10.2）

`phase1/build/inventory_i18n.mjs` で列挙し、`phase1/data/resources/translation_inventory.json` に ID 対応つきの一覧として確定した。**実数は全 685 件**。

| 分類 | 件数 | 内訳・備考 |
|---|---|---|
| element_text | 82 | 要素テキスト35件の見出し・本文（70）＋十二運の名称12 |
| attribute | 80 | 16属性 ×（名称・軸名・強み・課題・対処） |
| attribute_concern | 49 | 属性単位の課題表 16属性 ×（方向・課題文・対処文）＝ 48 ＋ 注記1。設計書 v2 §10.2 の「年齢区分×属性 480項目規模」は論理規模であり、実データは属性単位の表である（正誤表 §3）ため、実在する項目のみを数えた |
| age_stage | 72 | 10区分 ×（名称・場面・課題・悩み候補テーマ）＝ 40 ＋ テーマ列 32 |
| stage_narrative | 32 | 枠文 10区分×3種 ＝ 30 ＋ プレースホルダ説明 2 |
| age_stage_meta | 25 | 注記・境界規則・選定規則・過去圧縮規則・注意文（disclaimer を含む） |
| assembly | 64 | 組み立て規則の説明文・テンプレート・禁止事項等 |
| attr_phrase | 16 | 核の短い句 |
| condition_text | 8 | 条件転換の条件文（8軸分。実装で使われるのは3軸分） |
| sign_name | 12 | 太陽サイン名 |
| role_label | 3 | 役割名 |
| site_definition | 29 | 天干10・地支12・曜日7 |
| meta | 3 | データの表題・注記等 |
| code_text | 159 | 凍結正本のスクリプト（データ定義を除く）に埋め込まれた日本語文字列リテラル。章題（M12）・文章テンプレート断片・根拠表示文・エラーメッセージ等。連結断片単位で数え、同文は1件、データ側と同一文は重複として除いた |
| ui_text | 51 | マークアップのテキスト行（ページ表題・説明文・フォームラベル・注意文等）。同条件で列挙 |
| 合計 | **685** | |

列挙の方法と除外（規則目録の管理文、site_definitions の管理文は翻訳対象に含めない）は、一覧ファイル自身の method／exclusions に記録した。再列挙との照合は `node build/inventory_i18n.mjs --check` で行える。

## 5. 完了条件との照合

| 条件（計画書 §3 P1-04） | 判定 | 根拠 |
|---|---|---|
| 移行前後で全データ（35要素の属性写像を含む）が機械照合で一致すること | 完了 | content_data.json はバイト単位で一致（§1）。属性写像は規則目録116件として機械生成し、正本 JSON の配列から再生成して照合する（migrate --check） |
| 属性の掲載順は正本 JSON の配列順を維持すること | 完了 | 規則目録は element_texts の attributes 配列順のまま生成した |
| STAGE_RELEVANCE・ATTR_PHRASE の正本の所在が一か所に定まり、移行記録があること | 完了 | `data/content/site_definitions.json` に一元化し、本記録が移行記録である（U2-08 の閉鎖証拠） |
| 翻訳対象の全数が一覧として確定していること（章題・注意文・UI 文を含む） | 完了 | 全685件を ID 対応つきで確定（§4）。章題は code_text、注意文は age_stage_meta／ui_text、UI 文は ui_text に含まれる |
