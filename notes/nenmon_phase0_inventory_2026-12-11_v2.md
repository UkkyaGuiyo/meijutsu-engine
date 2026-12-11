# 年月日紋譜 Phase 0 棚卸し記録 ― 現行仕様の実測

- 作成日：2026-12-11（v2：2026-12-11 限定再検証による修正版。原本 v1 は変更していない）
- v2 の修正内容：§6 の属性対応表のうち13件が実データと食い違っていたため、実測に基づいて訂正した。§10.2 のゴールデンケース記録は再実行で全7件・全項目の一致を確認し、修正は不要だった。詳細は本書末尾の「15. v2 修正履歴」と調査報告書 `nenmon_phase0_reverification_2026-12-11.md` を参照。
- 位置づけ：サイト強化の Phase 0（現行仕様の凍結・棚卸し）。本書は現行の実物を実測した記録であり、将来の設計は `nenmon_formal_design_v1.md`（正式設計書）に分離する。
- 測定方法：現行ファイルの直接読み取り、埋め込みデータと正本 JSON のプログラム照合、現行サイトの JavaScript を Node.js（v24.22.1）でそのまま実行したゴールデンケース再現、Python エンジンとの突合。確認できない項目は推測で埋めず「未確認」と明記する。

## 1. 測定対象

| 対象 | 実測値 |
|---|---|
| 本番サイト | `site/index.html`（135,191 バイト、単一ファイル）。公開版 https://nenmon.pages.dev/ と同一系統（サイト README による。公開版とのバイト単位の同一性は本棚卸しでは未確認） |
| 対象ファイルの同一性（v2 で追加） | `site/index.html` SHA-256 `1288e48ec2f913d73c0e7f5393886eab45efe970e70dd21675e2925b69aab284`／`reading/content_data.json`（79,422 バイト）SHA-256 `fc0e7b2c634ab85adf31206f795f3bdfd79b365dbb08117cccaf20a574574c9d`。本ディレクトリは git リポジトリではないためコミット SHA は存在せず、同一性はサイズと SHA-256 で固定する |
| コンテンツ正本 | `reading/content_data.json`（79,422 バイト、version 1.0.0） |
| 計算エンジン | `src/meijutsu_engine/`（Python、pyproject.toml の version は 1.0.0） |
| テスト | `tests/` に test_*.py が 61 件 |
| 設計資料 | `notes/elis_research_20_birthday_original.md`（二層構成の原設計、EVP/1-20261206 系）、`notes/elis_research_21_reading_content.md`（コンテンツ設計）、`notes/elis_research_22_age_stages.md`（年齢区分設計） |

埋め込みデータの照合（実測）：`site/index.html` 内のスクリプトに直書きされた `CONTENT`（meta／element_texts／attributes／assembly）と `AGE_STAGES` は、`reading/content_data.json` の対応部分と JSON として完全一致した。すなわち現行サイトのデータ正本は content_data.json であり、サイトはその写しを埋め込んで動作している。

## 2. 現行サイトの全体構成

ページは単一 HTML で、構成は次の通り。

1. ヒーロー：紋章 SVG（装飾的な同心円・放射線の図形で、計算結果とは連動しない静的な意匠）、リード文、要約表示（主軸3／意味属性16（8対立軸）／鑑定書 導入＋6章＋結び／年齢区分10）。
2. 入力フォーム：生年月日のみ（生年は数値入力 1900〜2100、月・日はセレクト）。サンプルチップ3件（1990-03-24、1975-06-15、2000-02-29）。
3. 結果セクション（鑑定書）：後述の章構成で生成される読み物と「鑑定の根拠」表示。
4. 「紋譜の仕組み」説明：Three Axes／Attributes／Time & Concern／Engine の4カード。
5. フッター：自己理解のための読み物であり医療・法律・投資の判断の代わりにならない旨の注意、エンジンへの GitHub リンク。

広告枠は3か所（入力と結果の間 `before-result`、鑑定書の後 `after-result`、鑑定書の途中に JavaScript で挿入される `in-reading`）。いずれもプレースホルダで、広告コードは未投入（空の間は表示されない CSS 設計）。計算はすべてブラウザ内で完結し、入力した生年月日を外部送信しない旨が明記されている。SEO として meta description・canonical・OGP・robots.txt・sitemap.xml が設置済み（公開の図書館登録記録による）。

## 3. 二層構造の現行仕様

原設計（EVP/1-20261206 系の調査 #20）では「月日層（366日それぞれに固有の意味を持つ層）」と「出生構成層（生年月日全体から作る個人差の層）」の二層が推奨された。現行実装における実態は次の通りであり、原設計と実装の間には差異がある。

### 3.1 月日層の実態

- **366日分の固有データ（日ごとの意味テキスト）は現行実装に存在しない。** content_data.json にもサイト埋め込みデータにも、月日をキーとするテーブルはない。
- 現行で月日が担う役割は次の2点に限られる。
  1. 太陽サインの判定材料：月日（と年）から出生日正午の太陽黄経を求め、12サインへ振り分ける（§4.2）。
  2. 導入文での基調づけ：鑑定書の導入（Introduction）で、太陽サインの季節的位置づけを「月日が示す全体の基調」として提示する。文型はサインごとに固定された季節文（例：牡羊座は「春の始まりの領域」）であり、366日単位の変化はない。
- したがって現行の「二層」は、データ構造としては「月日に由来する太陽サイン」と「生年を含む三要素の合成」の二層として実現されている、と記録する。

### 3.2 出生構成層の実態

- 主軸は3つ（数秘ライフパス／西洋太陽サイン／四柱十二運）。各主軸が1つの「要素」を選び、要素に紐づく意味属性（§5）の集合が人物像の材料になる。
- 補助軸（候補：宿曜の本命宿／九星の本命星）は原設計・データ定義（assembly.roles.auxiliary）にあるが、**現行サイトには未実装**であり、最終選定も未決定（site/README.md の「未確定」節に明記）。
- 年齢コンテキスト層（§7）は出生構成層とは別の層として実装されている。

## 4. 計算仕様（現行サイトの JavaScript 実測）

入力は生年月日（年・月・日）のみ。出生時刻・出生地は扱わない。

### 4.1 数秘ライフパス

- 方式：月・日・年を個別に還元してから合わせる「個別還元方式」（エンジンの初期値と同一系統）。
- 還元：数字根を求めるが、11 と 22 はマスター数として保持する（33 は対象外）。還元の途中経過（steps）を保持し、「鑑定の根拠」に表示する。
- 結果は 1〜9、11、22 の11通り。要素テキストは11件すべて用意されている。

### 4.2 太陽サイン（西洋占星術）

- 太陽黄経は Meeus の低精度式で計算する（エンジン `solar_terms.py` の移植）。評価点は**出生日正午（日本時間）**＝ 03:00 UTC のユリウス日。
- サインは黄経を30°ごとに区切って決める（牡羊座開始）。境界（節入り）も同じく正午判定のため、境界前後の生まれでは出生時刻によってサインが変わり得る旨が、結果画面に注意書きとして表示される。
- サイトは太陽サインのみを扱い、月サイン・上昇宮・ハウス等は扱わない。

### 4.3 四柱十二運

- 日柱：ユリウス日数から干支を一意に算出する（dayIdx = (jdn + 49) mod 60）。エンジンと同一方式。
- 月支：節を黄経315°（立春・寅）から30°ごとの区切りとし、出生日正午の太陽黄経から月支を求める（月支 = (2 + k) mod 12）。
- 十二運：日干の長生地支の対応表（エンジン `constants.py` の移植）を使い、陽干は順行・陰干は逆行で月支との位置関係から運星を決める。
- 表記上の注意：エンジン表記の「臨官」は、コンテンツ側では「建禄」（kenroku）として扱われている（サイト内コメントに明記）。要素テキストのキーは kenroku。

### 4.4 年齢と年齢区分

- 満年齢で判定し、誕生日当日から新しい区分になる。日付判定は Asia/Tokyo に統一。2月29日生まれは非閏年では3月1日を年齢更新日とする。
- 「いま」の供給点は実装上1か所（tokyoNow）だけで、満年齢・年齢区分・作成日時にのみ使う。運勢周期の計算には使わない（サイト内コメントに明記）。

## 5. 16の意味属性

属性は8つの対立軸×2極＝16件。各属性は name_ja／axis／axis_code／pole（A/B）／opposite／strength（強みの文）／concern（課題の文）／remedy（対処の文）を持つ。属性コード自体は画面に表示しない（原則）。

| 軸（axis_code） | 極A | 極B |
|---|---|---|
| 主体性（agency） | LEAD 主導 | COOP 協調 |
| 思考方向（thinking） | EXPLORE 探究 | PRACTICAL 実務 |
| 情報表現（expression） | EXPRESS 表現 | OBSERVE 観察 |
| リスク姿勢（risk） | CAUTIOUS 慎重 | BOLD 大胆 |
| 行動速度（tempo） | SUSTAIN 持続 | BURST 瞬発 |
| 行動設計（design） | PLAN 計画 | RESPOND 即応 |
| 意識方向（awareness） | REFLECT 内省 | SOCIAL 社交 |
| 変化姿勢（change） | STABLE 安定 | CHANGE 変革 |

## 6. 三軸と属性の対応表（要素→属性、全35件）

正本は content_data.json の element_texts。各要素は見出し（headline）・本文（text）・属性リストを持つ。要素テキスト35件のうち6件（life_path.1、life_path.7、sun_sign.aries、sun_sign.virgo、twelve_stage.kenroku、twelve_stage.zetsu）は E.L.I.S. の完成文を原文収録（source: elis_original）、残りは同文体での新規執筆（source: original）と meta に記録されている。

### 6.1 ライフパス（11件）

| 値 | 属性 |
|---|---|
| 1 | LEAD, BOLD, BURST, CHANGE |
| 2 | COOP, OBSERVE, REFLECT, SOCIAL |
| 3 | EXPRESS, SOCIAL, BURST, CHANGE |
| 4 | PLAN, CAUTIOUS, SUSTAIN, STABLE |
| 5 | CHANGE, BOLD, RESPOND, EXPLORE |
| 6 | COOP, PRACTICAL, SUSTAIN, STABLE |
| 7 | EXPLORE, REFLECT, OBSERVE, CAUTIOUS |
| 8 | LEAD, PRACTICAL, PLAN, BOLD |
| 9 | COOP, EXPLORE, REFLECT, CHANGE |
| 11 | EXPLORE, EXPRESS, REFLECT, SOCIAL |
| 22 | PLAN, PRACTICAL, SUSTAIN, LEAD |

### 6.2 太陽サイン（12件）

| サイン | 属性 |
|---|---|
| 牡羊座 aries | LEAD, BOLD, BURST |
| 牡牛座 taurus | STABLE, SUSTAIN, CAUTIOUS |
| 双子座 gemini | EXPLORE, EXPRESS, RESPOND |
| 蟹座 cancer | COOP, REFLECT, STABLE |
| 獅子座 leo | LEAD, EXPRESS, BOLD |
| 乙女座 virgo | OBSERVE, PLAN, CAUTIOUS |
| 天秤座 libra | COOP, SOCIAL, PLAN |
| 蠍座 scorpio | REFLECT, EXPLORE, SUSTAIN |
| 射手座 sagittarius | EXPLORE, BOLD, CHANGE |
| 山羊座 capricorn | PLAN, PRACTICAL, SUSTAIN |
| 水瓶座 aquarius | CHANGE, EXPLORE, LEAD |
| 魚座 pisces | REFLECT, COOP, OBSERVE |

### 6.3 十二運（12件）

| 運星 | 属性 |
|---|---|
| 長生 chosei | EXPLORE, SUSTAIN, CHANGE |
| 沐浴 mokuyoku | RESPOND, CHANGE, EXPRESS |
| 冠帯 kantai | EXPRESS, SOCIAL, LEAD |
| 建禄 kenroku（臨官） | SUSTAIN, PRACTICAL, STABLE |
| 帝旺 teio | LEAD, BOLD, BURST |
| 衰 sui | CAUTIOUS, OBSERVE, PLAN |
| 病 byo | REFLECT, OBSERVE, CAUTIOUS |
| 死 shi | REFLECT, STABLE, PLAN |
| 墓 bo | SUSTAIN, REFLECT, PRACTICAL |
| 絶 zetsu | CHANGE, RESPOND, BURST |
| 胎 tai | EXPLORE, OBSERVE, CHANGE |
| 養 yo | COOP, SUSTAIN, STABLE |

## 7. 統合規則 ― データ定義と実装

統合規則の正本データは content_data.json の assembly、実装はサイトの JavaScript（aggregate／detectConflicts／resolveConflict／buildReading）。両者の間に差異があるため、分けて記録する。

### 7.1 役割（assembly.roles）

- life_path ＝「何を求めるか」（目的・動機）
- sun_sign ＝「どう働きかけるか」
- twelve_stage ＝「どう進めるか」
- 補助軸は主軸を上書きせず補足・調整のみ、最大2軸（現行未実装、§3.2）。

### 7.2 集計（assembly.aggregation）

- 単純加算ではなく、属性ごとに {count, sources}（出現件数と出現元の役割）を保持し、根拠を追跡可能にする。
- 属性が無いことを、反対属性の存在として扱わない。
- 補助軸の属性は主軸の集計に加算せず別枠に保持する（現行は補助軸なし）。
- 実装の並び替え（sortAttrs）は決定的：件数降順 → 役割優先順位（life_path=0、sun_sign=1、twelve_stage=2）の最小値 → 属性コード順。先頭が「核」になる。

### 7.3 強化（類型A）

- 同一属性が2件以上現れたら「強化」。3件一致でも強調は最大2件分相当まで。強化属性は第1章の核の候補になる。

### 7.4 競合の検出

- 同じ axis_code で pole の異なる属性が両方1件以上現れたら、その軸は「競合あり」。実装では軸コード順に整列して処理する。

### 7.5 解決の優先順位 ― データ定義

assembly.resolution_priority の定義順は次の通り。

1. 類型D 段階分離
2. 類型C 条件転換
3. 類型F 優先順位（life_path > sun_sign > twelve_stage。優先されなかった属性は削除せず、従属節として残す）
4. 類型E 補償（弱点を他方の強みが補う関係が事前に定義されている場合のみ）
5. 類型G 未定義（いずれも適用できなければ生成しない。両論併記で逃げず、UNDEFINED として記録し決定的に「未定義」と返す）

### 7.6 解決の実装 ― データ定義との差異（実測）

サイト JavaScript の resolveConflict の実装順は **D 段階分離 → C 条件転換 → F 優先順位 → 解けなければ null（その競合については文を生成しない）** であり、次がデータ定義と異なる。

- **類型E（補償）はサイト JavaScript に実装されていない。** assembly には定義があるが、実装側に対応する処理はない。
- 類型C（条件転換）が発動するのは3軸のみ：tempo（行動速度）・awareness（意識方向）・expression（情報表現）。文型は「普段は◯◯を軸に動きますが、{条件}では△△が優先され…」。なお条件文のデータ（CONDITION_TEXT）は8軸分すべて定義されているが、実装で使われるのは上記3軸分のみである。
- 類型D（段階分離）の発動条件は実装で具体化されている：判断側の属性が {CAUTIOUS, OBSERVE, PLAN, REFLECT, EXPLORE} に属し十二運由来でなく、実行側の属性が {BOLD, BURST, RESPOND, CHANGE, LEAD, EXPRESS} に属し十二運のみに由来するとき。
- 類型F（優先順位）：役割優先順位の最小値が小さい側が勝ち、同点なら件数が多い側。勝者の strength を本文に使い、敗者は「消えるのではなく…支える位置に残ります」の形で従属的に残す。どちらも決まらなければ null。
- 第1章に挿入される競合解決文は**最大2件まで**（実装で conflicts の先頭2件に制限）。3件以上の競合がある場合、残りは第1章に現れない（ゴールデンケース G5 は競合4軸の例）。

### 7.7 第1章（人物像）の生成順

assembly.chapter1_persona と実装は一致する。要素テキストの単純連結は禁止され、次の順で組み立てる。

1. 核：最強化属性（同数なら役割優先順位の出現元で決める）の strength。
2. 補完（類型B）：三要素の headline を「動機 → 働きかけ → 進め方」の役割順に接続する。
3. 競合処理：§7.6 の解決文（最大2件）。
4. 弱点：核の concern。
5. 結び：核の remedy の方向。

### 7.8 悩みと対処の選定（現行の実装）

- 選定規則（assembly.selection_rules）：Score(a) ＝ 属性 a を含む主軸の数（0〜3、同一軸内の複数回は数えない、補助軸は加算しない）。スコア3＝最優勢、2＝優勢。対立軸の両極がともに2以上なら競合として処理する。同点の非対立属性は共存する。最高スコアが1なら「明確な優勢なし」として悩みを無理に選ばない。
- 実装の詳細：優勢属性（count 2以上）がある場合、年齢区分ごとの関連属性リスト（STAGE_RELEVANCE、S0〜S9 分が実装内にある）への一致順 → 件数 → 役割優先順位 → コード順で順位付けし、先頭の1つを選ぶ。競合の両極がともに2以上なら、悩みの章は競合として分岐した文になる。
- 悩みと対処は**必ず同じ属性のペア**（その属性の concern と remedy）を使う。他属性の remedy を混ぜない。
- 優勢なしの場合：特定の属性を選ばず、現在の年齢区分の concern_theme を穏やかに示すフォールバック文になる（ゴールデンケース G5）。
- 0〜17歳（S0〜S2）では「悩み」と呼ばず「今の時期に大切なこと」「向き合いやすい課題」と表示する（章題も連動して変わる）。

### 7.9 禁止事項（assembly.prohibited、6件）

1. LLM による自由生成。
2. 属性の追加・統合規則の変更を生成側で行うこと。
3. 根拠のない過去の出来事の創作。
4. 計算されていない運勢（大運・流年・トランジット等）の追加。
5. 未定義の組み合わせの勝手な解釈と、両論併記による回避。
6. 根拠のない保証。

## 8. 年齢コンテキスト層の仕様

正本は content_data.json の age_stages（原設計は notes/elis_research_22_age_stages.md）。情報の3層分離（A 生来の人物特性＝固定／B 年齢コンテキスト／C 運勢周期＝別の計算）のうち B のみを扱う。年齢は「人生の場面」を決め、属性は「その場面でどう振る舞うか」を決める。年齢区分の変化は運勢周期の変化を意味しない。主軸の役割は年齢で不変（年代文脈で読み替える）。

### 8.1 10区分

| ID | 名称 | 年齢 |
|---|---|---|
| S0 | 基礎形成期 | 0〜5 |
| S1 | 学習・仲間期 | 6〜11 |
| S2 | 自己形成期 | 12〜17 |
| S3 | 自立移行期 | 18〜24 |
| S4 | 生活基盤形成期 | 25〜39 |
| S5 | 役割拡張・再点検期 | 40〜54 |
| S6 | 転換準備期 | 55〜64 |
| S7 | 活動再編期 | 65〜74 |
| S8 | 生活再構成期 | 75〜89 |
| S9 | 長期継続期 | 90〜上限なし |

各区分に scene（場面）／themes／challenge／concern_theme がある。各区分には文型（stage_narratives：past_frame／current_frame／next_frame 等、{attr_phrase} と {stage_name} のプレースホルダ付き）があり、16属性それぞれに年齢層版の direction／concern_text／remedy_text（attribute_concerns）がある。属性の短い特性フレーズ（ATTR_PHRASE、「〜進む」形）はサイト実装内にある。

### 8.2 過去の圧縮規則

- 完了した区分が4つ以下なら全区分を個別に表示する。
- 5つ以上なら、最初の区分と直近3区分を個別表示し、中間を一つの短い総括へ圧縮する。
- 現在区分が S0（完了区分なし）なら過去の章そのものを作らない。

### 8.3 注意文

年齢区分は場面の目安であり実際の経験を言い当てるものではなく、具体的な出来事を予言しない旨の注意文（271字）が age_stages.disclaimer に収録されている。

## 9. 章構成と文量

鑑定書の章構成（実装）：

| 部 | 内容 | 備考 |
|---|---|---|
| Introduction | あなたを形作るもの | 月日層の基調（太陽サインの季節的位置づけ）＋三要素と現在区分の提示 |
| Chapter 1 | あなたは、どんな人なのか | 人物像（§7.7） |
| Chapter 2 | あなたの過去 ― これまでの年代 | S0 では作らない。圧縮規則 §8.2 |
| Chapter 3 | あなたの現在 ― {区分名} | 区分の scene／challenge と current_frame |
| Chapter 4 | あなたの未来 ― 次の年代へ | S9 では「あなたの未来 ― これからも続くテーマ」になる |
| Chapter 5 | あなたが向き合うべき悩み | 未成年では「今の時期に大切なこと」 |
| Chapter 6 | その悩みを乗り越える方法 | 未成年では「その課題への向き合い方」 |
| Closing | あなたへの最後の言葉 | |

データ定義上の文量の目安：導入 150〜250字、第1章 400〜600字、過去 300〜450字、現在 350〜500字、未来 300〜450字、悩み・対処 各300〜450字、結び 100〜150字、全体 2,200〜3,300字。時間軸の章は、三軸が固定情報であり運勢周期の計算がない段階では過去・現在・未来を事実として描かず、「生来の特性から見た傾向」として書く（保証表現は使わない）。

結果画面には本文のほかに「鑑定の根拠」があり、三要素の計算結果と属性集計（強化属性と出現元）を表示する。属性コード自体は表示しない。

## 10. ゴールデンケース（現行出力の再現記録）

### 10.1 再現条件

- 実行物：現行 `site/index.html` のスクリプトそのもの（DOM 依存部のみスタブに置換し、計算・生成関数は無変更）。
- 実行環境：Node.js v24.22.1。
- 年齢・年齢区分は実行日に依存するため、基準日を **2026-12-11（Asia/Tokyo）** に固定して記録する。同じ入力・同じ基準日では出力は決定的に再現する。
- 突合：日柱・月支・十二運は Python エンジン（build_chart／constants.twelve_stage）、ライフパスは Python エンジン（numerology.chart.life_path）と全7件で一致した。なお Python 側の十二運表記は「臨官」で、サイト側の要素キーは「建禄」である（§4.3）。
- 再検証（v2）：2026-12-11 の限定再検証で、現行スクリプトの無変更再実行と全7件・全項目（計算結果・属性集計と出現元・核・強化・競合と解決類型・悩みの属性・章構成・全文文字数・第1章冒頭文）が一致することを確認した。再現可能な基準成果物は `notes/phase0-baseline/`（manifest.json／reproduce_baseline.mjs／fixtures／expected）に固定した。「いま」の供給値は 2026-12-11T12:00:00+09:00 に固定する（基準日は従来どおり 2026-12-11、Asia/Tokyo）。

### 10.2 ケース一覧

**G1：1990-03-24（サイトのサンプルチップ）**
- 基準日年齢 36歳、S4 生活基盤形成期。
- ライフパス 1（合計 10 → 1）。太陽黄経 3.2201°、牡羊座。日柱 戊子、月支 卯、十二運 沐浴。
- 属性集計：LEAD 2（life_path, sun_sign）／BOLD 2（同）／BURST 2（同）／CHANGE 2（life_path, twelve_stage）／RESPOND 1／EXPRESS 1。
- 核：BOLD。強化：BOLD・BURST・CHANGE・LEAD。競合：なし。悩みの属性：BOLD。
- 全文量 2,896字。第1章冒頭：「この人の中心にあるのは、大胆の力です。結果が読めない場面でも決断を避けず、機会を逃さない速さで踏み出すことができる。」

**G2：1975-06-15（サイトのサンプルチップ、競合あり）**
- 基準日年齢 51歳、S5 役割拡張・再点検期。
- ライフパス 7（合計 34 → 7）。太陽黄経 83.4167°、双子座。日柱 壬辰、月支 午、十二運 胎。
- 属性集計：EXPLORE 3（全主軸）／OBSERVE 2（life_path, twelve_stage）／REFLECT 1／CAUTIOUS 1／RESPOND 1／EXPRESS 1／CHANGE 1。
- 核：EXPLORE。強化：EXPLORE・OBSERVE。競合：expression 軸（EXPRESS × OBSERVE）1件。悩みの属性：EXPLORE。
- 全文量 3,050字。

**G3：2000-02-29（サイトのサンプルチップ、閏日生まれ）**
- 基準日年齢 26歳、S4 生活基盤形成期。
- ライフパス 6（合計 15 → 6）。太陽黄経 339.8433°、魚座。日柱 丁巳、月支 寅、十二運 死。
- 属性集計：COOP 2（life_path, sun_sign）／STABLE 2（life_path, twelve_stage）／REFLECT 2（sun_sign, twelve_stage）／PRACTICAL 1／SUSTAIN 1／OBSERVE 1／PLAN 1。
- 核：COOP。強化：COOP・STABLE・REFLECT。競合：なし。悩みの属性：COOP。
- 全文量 2,898字。

**G4：2015-08-10（未成年・章題切替の例）**
- 基準日年齢 11歳、S1 学習・仲間期。
- ライフパス 8（合計 17 → 8）。太陽黄経 137.2048°、獅子座。日柱 戊午、月支 申、十二運 病。
- 属性集計：LEAD 2（life_path, sun_sign）／BOLD 2（同）／PRACTICAL 1／PLAN 1／EXPRESS 1／REFLECT 1／OBSERVE 1／CAUTIOUS 1。
- 核：BOLD。強化：BOLD・LEAD。競合：expression 軸（EXPRESS × OBSERVE）、risk 軸（CAUTIOUS × BOLD）の2件。悩みの属性：BOLD。
- 第5章・第6章の章題は未成年表示（「今の時期に大切なこと」「その課題への向き合い方」）になる。全文量 2,777字。

**G5：1950-01-04（マスター数・優勢なし・フォールバックの例）**
- 基準日年齢 76歳、S8 生活再構成期。
- ライフパス 11（マスター数、合計 11 で保持）。太陽黄経 283.1987°、山羊座。日柱 己亥、月支 子、十二運 絶。
- 属性集計：10属性すべて count 1（EXPLORE／EXPRESS／REFLECT／SOCIAL／PLAN／PRACTICAL／SUSTAIN／CHANGE／RESPOND／BURST）。最高スコア 1 のため「明確な優勢なし」。
- 核：EXPLORE（並び替え規則による先頭）。強化：なし。競合：4軸（awareness／design／tempo／thinking）。第1章に現れる解決文は最大2件の制限を受ける。
- 悩み：特定属性を選ばず、現在区分の concern_theme によるフォールバック文（concern 属性なし）。全文量 3,088字。

**G6：2023-04-18（S0・過去の章なしの例）**
- 基準日年齢 3歳、S0 基礎形成期。
- ライフパス 2（合計 20 → 2）。太陽黄経 27.8441°、牡羊座。日柱 丙午、月支 辰、十二運 冠帯。
- 属性集計：SOCIAL 2／LEAD 2／COOP 1／OBSERVE 1／REFLECT 1／BOLD 1／BURST 1／EXPRESS 1。
- 核：SOCIAL。強化：SOCIAL・LEAD。競合：3軸（agency／awareness／expression）。悩みの属性：SOCIAL。
- 章構成は過去の章を持たない7部構成になる。全文量 2,427字。

**G7：1930-06-20（S9・未来の章の特別形の例）**
- 基準日年齢 96歳、S9 長期継続期。
- ライフパス 3（合計 12 → 3）。太陽黄経 88.0690°、双子座。日柱 辛丑、月支 午、十二運 病。
- 属性集計：EXPRESS 2／SOCIAL 1／BURST 1／CHANGE 1／EXPLORE 1／RESPOND 1／REFLECT 1／OBSERVE 1／CAUTIOUS 1。
- 核：EXPRESS。強化：EXPRESS のみ。競合：2軸（awareness／expression）。悩みの属性：EXPRESS。
- 第4章の章題は「あなたの未来 ― これからも続くテーマ」になる。全文量 3,153字。

## 11. 計算エンジンの対応範囲

エンジン（`src/meijutsu_engine/`）は「計算と解釈の分離」を原則とし、命盤・分類・周期などの計算結果だけを返し、解釈文は生成しない。入力が欠けた場合は推測で埋めず、確定／条件付き／判定不能を区別して返す。流派差は設定プロファイルで切り替える。

### 11.1 命術モジュール一覧（実測）

四柱推命は専用ディレクトリを持たず、パッケージ直下のモジュールで実装されている。

| # | 命術 | モジュール | 構成（.py 件数） | report.py | 状態 |
|---|---|---|---|---|---|
| 1 | 四柱推命 | （ルート直下） | chart／constants／config／cycles／derived／report／shensha／solar_terms／theory | あり | 実装済み。年月日時柱・十神・蔵干・神煞・大運等 |
| 2 | 紫微斗数 | ziwei | 7（analysis／lunar／timeline 含む） | あり | 実装済み |
| 3 | 算命学 | sanmei | 6（phases／timeline 含む） | あり | 実装済み |
| 4 | 西洋占星術 | western | 7（dignities／ephemeris／timeline 含む） | あり | 実装済み |
| 5 | インド占星術 | vedic | 11（dasha／drishti／karaka／states／varga／yogas 等） | あり | 実装済み |
| 6 | 宿曜占星術 | sukuyo | 6（lunisolar／relations 含む） | あり | 実装済み |
| 7 | 九星気学 | kyusei | 7（calendar／directions／keisha 含む） | あり | 実装済み |
| 8 | 数秘術 | numerology | 7（core／cycles／names 含む） | あり | 実装済み |
| 9 | 七政四余 | shichisei | 6（analysis／ephemeris 含む） | あり | 実装済み |
| 10 | 星平会海 | seihei | 4 | あり | 実装済み（七政＋四柱の複合） |
| 11 | 河洛命理 | karaku | 5（timeline 含む） | あり | 実装済み |
| 12 | 奇門遁甲 | qimen | 5（calendar 含む） | あり | 実装済み（三式の一つ） |
| 13 | 六壬 | liuren | 5（calendar 含む） | あり | 実装済み（三式の一つ） |
| 14 | 太乙神数 | taiyi | 3（chart／constants のみ） | **なし** | **枠組みのみ**。盤の生成は未確定（STATUS_UNRESOLVED）を返す設計で、正本データ不足の理由が UNRESOLVED_ITEMS に列挙されている |
| 15 | 演禽命理 | enkin | 4 | あり | 実装済み（ただし三元の暦年割当て等に未確定部分を含む。調査 #13） |
| 16 | 六星占術 | rokusei | 4 | あり | 計算規則のみ実装（現代分類術、§12.3） |
| 17 | 動物占い | doubutsu | 4 | あり | 計算規則のみ実装（現代分類術、§12.3） |
| 18 | 0学占い | zerogaku | 4 | あり | 計算規則のみ実装（現代分類術、§12.3）。交叉数表は全データ未公開のため、正本（表方式）と仮説式を分離して実装 |
| 19 | 天星術 | tensei | 4 | あり | 計算規則のみ実装（現代分類術、§12.3）。天星リズム（運気周期）は個人別計算規則が未確認のため対象外 |

補助レイヤー（命術ではない。E.L.I.S. 裁定 #18、2026-12-06）：

| モジュール | 構成 | 状態 |
|---|---|---|
| auxiliary | blood／catalog／composite／constants／history／report の6件 | 誕生日カタログの枠組み（出典別カタログ）、血液型の分類記録、古川竹二の団体気質指数（歴史的再現）を実装。血液型と性格の関連は大規模調査で支持されていない旨がコード・レポートに明記されている |

天文計算基盤（astronomy/）：自作の天体位置計算（ephemeris。データセット planets_v1〜v4・v6 と検証 JSON を同梱）、座標系変換（frames：アヤナームシャ・章動・黄道傾斜・歳差・恒星時）、ハウス（houses）、月のイベント（lunar/events）、時刻系（time：ΔT・地球回転・時刻尺度）。任意依存として sxtwl（節気・農暦の高精度化）と pyswisseph（天体計算）があり、無い場合はフォールバックまたは明示エラーとなり、結果にその旨が記録される。

現行サイトが使うのは上記のうち数秘（ライフパス）・西洋（太陽サインのみ）・四柱（十二運のみ）の3つの部分集合だけであり、エンジンの計算範囲の大部分はサイト未接続である。

## 12. 出典・ライセンス・公開条件の現状

### 12.1 コードとデータのライセンス

- エンジン本体のコードは MIT License（リポジトリ直下の LICENSE、Copyright (c) 2026）。
- Swiss Ephemeris のデータファイル（ephe/*.se1）はライセンス対象のため GitHub リポジトリには含まれない。公開時のライセンス確定（Swiss Ephemeris の AGPL か Professional か）は**本人の判断事項で未確定**（スキル記録）。この制約を避けるため、天体位置計算は自作エンジン（公開された軌道理論に基づく自前実装、検証期間中のみ既存ライブラリを照合相手として使用）へ移行済みであり、自作側のデータセット（planets_v1〜v6）がリポジトリに同梱されている。
- 各命術モジュールの未確定事項は、各モジュールの UNRESOLVED_ITEMS と README の残件に明記する運用である。数値のない表（紫微の廟旺利陥など）を推測で作らない方針が徹底されている。

### 12.2 命術ごとの典拠の性格（調査記録 notes/elis_research_01〜17 による）

- 伝統命術（四柱・紫微・算命・西洋・インド・宿曜・九星・七政四余・星平会海・河洛・三式・演禽）の典拠は古典・伝統的文献が中心である。四柱は淵海子平・子平真詮・三命通會等、紫微は紫微斗数全書・紫微斗数全集等、河洛は『河洛理数』（宋代成立は文献学的に未確定、現存最古級は1632年序刊）、星平会海は明代『星平会海』、演禽は『演禽通纂』（四庫全書収録）が主な典拠として調査されている。数秘術は西洋数秘術の伝統的還元規則に基づく。
- ただし、各命術について「サイトで公開してよい範囲（計算結果の表示・解釈文の掲載・商用利用）」を権利面から個別に確認した記録は、本棚卸しの範囲では**未確認**である。エンジン側の実装は計算結果のみを返す設計であり、古典由来の解釈文の大量収録は現行サイトの3軸分（content_data.json）を除いて行われていない。

### 12.3 現代分類術4種（六星占術・動物占い・0学占い・天星術）の現行方針

- 4種とも現代の著作物・体系化された分類術である（六星占術は細木数子氏の体系、天星術は星ひとみ氏の体系、0学は御射山宇彦氏が1940年に確立したと公式が説明する体系、動物占いは四柱推命を土台にした現代の分類）。
- 現行方針：**扱うのは計算規則（事実としての手順）のみで、解釈文・固有表現は収録しない。** エンジンの各モジュールもこの方針で実装されている。
- 「計算のみなら無条件で公開・商用利用できる」とは判断されていない。商標・名称・データ表の権利・取得方法の確認は未実施であり、サイトでの公開は行われていない（現行サイトの三軸に4種は含まれない）。

### 12.4 現行サイトの公開条件

- 現行サイトで公開されている解釈文は content_data.json の要素テキスト35件と年齢層データのみで、その文責・出典区分（elis_original 6件／original）は §6 の通り記録されている。
- サイトには「自己理解のための読み物であり、計算精度と人物像の科学的妥当性は別の話である」趣旨の注意と、医療・法律・投資判断の代わりにならない旨がフッターに明記されている。

## 13. 未確認事項の一覧（本棚卸しで確定できなかった範囲）

1. 公開版（https://nenmon.pages.dev/）と `site/index.html` のバイト単位の同一性（系統は同一と README にあるが、ハッシュ照合は未実施）。
2. 各命術の公開適格性（計算結果の表示・解釈・商用利用の可否）の権利面からの個別確認。現代分類術4種の商標・名称・データ表の権利確認を含む。
3. 太乙神数の盤生成に必要な正本データ（モジュールの UNRESOLVED_ITEMS に理由が列挙されている。棚卸し側での追加調査は行っていない）。
4. 演禽の三元の暦年割当て、0学の年運・月運・日運の基準（7星分）など、各モジュールに残る未確定の計算規則の確定可否。
5. 補助軸（宿曜本命宿／九星本命星）の採用可否と最終選定（未決定のまま）。
6. エンジン全体のテスト総数（README の「テスト」節が正本とされるが、本棚卸しでは件数の再集計を行っていない。テストファイルは61件を確認）。
7. Swiss Ephemeris のライセンス選択（AGPL／Professional）は本人の判断事項として未確定。ただし自作天文エンジンへの移行により、現行サイトの計算（Meeus 低精度式）はこの制約を受けない。
8. 類型E（補償）の「事前に定義された補償関係」のデータが content_data.json のどこにも定義されていないこと（assembly の文面は条件のみで、対応表は未確認＝存在を確認できなかった）。

## 14. 異常・差異の記録

本棚卸しの過程で確認した、仕様と実装・資料間の差異を集約する（いずれも現行の動作そのものは決定的に再現できており、サイトの不具合を意味しない）。

- 差異1：月日層 ― 原設計の「366日固有の意味」は現行未実装。月日は太陽サイン判定と導入文の基調として機能するのみ（§3.1）。
- 差異2：類型E（補償）― データ定義にあり、サイト実装にない（§7.6）。
- 差異3：条件転換の条件文データは8軸分あるが、実装で使うのは3軸分のみ（§7.6）。
- 差異4：補助軸 ― データ定義（assembly.roles.auxiliary）にあり、サイト実装にない。採用自体が未決定（§3.2）。
- 差異5：十二運の表記 ― エンジン「臨官」とコンテンツ「建禄」の読み替えが存在する（§4.3）。サイト内コメントで明示されており、意図的な読み替えと判断できる。
- 差異6：広告枠 ― site/README.md は「3か所」と記載し、実物も3か所（うち1か所は JavaScript による動的挿入）で一致した。差異なし（確認済みとして記録する）。

## 15. v2 修正履歴（2026-12-11 限定再検証）

EVP/1-20261211-454 の R454-1 への対応。再検証の方法と証拠の全体は調査報告書 `nenmon_phase0_reverification_2026-12-11.md` にある。

### 15.1 §6 属性対応表の訂正（13件）

v1 の §6 は content_data.json の実データと13件食い違っていた（原因分類：対応表の抽出誤り）。以下、旧→正（正は content_data.json の attributes 配列の格納順）。

- ライフパス 4：PRACTICAL, SUSTAIN, STABLE, PLAN → PLAN, CAUTIOUS, SUSTAIN, STABLE
- ライフパス 9：EXPRESS, EXPLORE, SOCIAL, CHANGE → COOP, EXPLORE, REFLECT, CHANGE
- ライフパス 22：LEAD, PLAN, SUSTAIN, BOLD → PLAN, PRACTICAL, SUSTAIN, LEAD
- 牡牛座：PRACTICAL, SUSTAIN, STABLE, CAUTIOUS → STABLE, SUSTAIN, CAUTIOUS
- 蟹座：COOP, REFLECT, OBSERVE → COOP, REFLECT, STABLE
- 乙女座：PRACTICAL, PLAN, CAUTIOUS, OBSERVE → OBSERVE, PLAN, CAUTIOUS
- 水瓶座：EXPLORE, CHANGE, RESPOND → CHANGE, EXPLORE, LEAD
- 長生：LEAD, EXPRESS, BURST → EXPLORE, SUSTAIN, CHANGE
- 沐浴：EXPRESS, OBSERVE, CHANGE → RESPOND, CHANGE, EXPRESS
- 建禄：LEAD, PLAN, BOLD → SUSTAIN, PRACTICAL, STABLE
- 衰：CAUTIOUS, OBSERVE, PRACTICAL → CAUTIOUS, OBSERVE, PLAN
- 墓：STABLE, PLAN, SUSTAIN → SUSTAIN, REFLECT, PRACTICAL
- 胎：OBSERVE, REFLECT, CHANGE → EXPLORE, OBSERVE, CHANGE

このうち G1・G2 の不整合に波及したのは沐浴と胎の2件である。他の11件はゴールデンケース7件の使用要素に含まれないため、ケース照合には現れなかった。

### 15.2 修正しなかった部分

- §10.2 のゴールデンケース記録：再実行と全7件・全項目が一致したため、値は一切変更していない。
- §6 の残り22件：実データと一致していたため変更していない。
- §1 に、対象ファイルの SHA-256 と「git リポジトリではない」旨を追記した（値の変更ではない）。
- §10.1 に、基準成果物の固定先と「いま」の供給値の固定方法を追記した。
