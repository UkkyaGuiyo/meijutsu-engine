# 年月日紋譜 Phase 0 限定再検証 ― 調査報告書

- 実施日：2026-12-11
- 位置づけ：E.L.I.S. 裁定 EVP/1-20261211-454 の R454-1（Phase 0 の基準成果物の確定）への対応。本人（所有者）の承認済み作業。
- 目的：棚卸し記録 §6 の属性対応表と §10.2 のゴールデンケース G1・G2 の属性集計の不整合について、現行コードと実データの再実行によって根本原因を確定し、再現可能な基準成果物を固定する。
- 結論を先に記す：**不整合の原因は、棚卸し記録 §6 の属性対応表の抽出誤りである（確定）。** §10.2 のゴールデンケース記録は全7件・全項目が再実行結果と一致し、誤りはなかった。現行サイトの計算規則・データ・統合規則には一切手を入れていない。

## 1. 対象ファイルの同一性

| 対象 | サイズ | SHA-256 |
|---|---|---|
| `site/index.html` | 135,191 バイト | `1288e48ec2f913d73c0e7f5393886eab45efe970e70dd21675e2925b69aab284` |
| `reading/content_data.json` | 79,422 バイト | `fc0e7b2c634ab85adf31206f795f3bdfd79b365dbb08117cccaf20a574574c9d` |
| `notes/nenmon_phase0_inventory_2026-12-11.md`（v1 原本） | 36,842 バイト | `79c9600dd55f9f05f695cce90a82a4b70b3fd64e65c5261858fc754144544a66` |

- `~/workspace/meijutsu-engine` は git リポジトリではない（`git rev-parse` が失敗することを確認）。したがってコミット SHA は存在せず、同一性はサイズと SHA-256 で固定した。
- 上記ハッシュは作業開始時と作業終了時で一致しており、本調査で実物を変更していないことの確認にもなっている（§10）。

## 2. 埋め込みデータと正本 JSON の再照合

`site/index.html` の第1スクリプトに埋め込まれた `CONTENT`（meta／element_texts／attributes／assembly）と `AGE_STAGES` をプログラムで抽出し、`reading/content_data.json` の対応部分と深い等価比較を行った。

- 結果：**完全一致**。埋め込みは正本 JSON の忠実な写しであり、「実装とデータ定義の不一致」はデータ層には存在しない。

## 3. 再実行の方法

- 現行 `site/index.html` の第1スクリプトをそのまま取り出して Node.js v24.22.1 で評価し、内部の計算・統合・文章生成関数（computeChart／buildReading／detectConflicts／resolveConflict 等）を**無変更で**呼んだ。DOM 依存部（フォーム要素）のみスタブに置換した。
- 基準日は 2026-12-11（Asia/Tokyo）に固定。サイトの唯一の現在日時供給点 `tokyoNow()` へ渡る「いま」は、Date の無引数生成と `Date.now()` を **2026-12-11T12:00:00+09:00** の固定瞬間へ差し替えて供給した（サイト側の関数は変更していない）。年齢・年齢区分はこの供給値で決まる。
- 解決類型（D 段階分離／C 条件転換／F 優先順位／G 未定義）は、`resolveConflict` が実際に返した文の形式から分類した（D＝「判断の段階では」で始まる文、C＝「普段は」で始まる文、F＝「同じ場面で」で始まる文、null＝G 未定義）。

## 4. G1 の調査（1990-03-24）

使用要素：ライフパス 1／牡羊座／沐浴。

| 項目 | §6 対応表からの期待値 | §10.2 の記録 | 再実行の実測 |
|---|---|---|---|
| OBSERVE | 1件（沐浴由来） | 0件 | **0件** |
| RESPOND | 0件 | 1件（十二運由来） | **1件（十二運由来）** |
| expression 軸の競合 | 1件（EXPRESS × OBSERVE） | なし | **なし** |
| 属性集計 | LEAD 2／BOLD 2／BURST 2／CHANGE 2／EXPRESS 1／OBSERVE 1 | LEAD 2／BOLD 2／BURST 2／CHANGE 2／RESPOND 1／EXPRESS 1 | **記録と同一** |
| 核／強化／悩み | ― | BOLD／BOLD・BURST・CHANGE・LEAD／BOLD | **記録と同一** |
| 全文文字数 | ― | 2,896字 | **2,896字** |

実データにおける沐浴の属性は **RESPOND, CHANGE, EXPRESS** であり、OBSERVE は含まれない。§6 の「沐浴＝EXPRESS, OBSERVE, CHANGE」が誤りであり、そこから導かれる期待値（OBSERVE 1件・expression 競合1件）だけが実測と食い違う。§10.2 の記録は実測と完全に一致する。

## 5. G2 の調査（1975-06-15）

使用要素：ライフパス 7／双子座／胎。

| 項目 | §6 対応表からの期待値 | §10.2 の記録 | 再実行の実測 |
|---|---|---|---|
| EXPLORE | 2件（ライフパス・太陽サイン） | 3件（全主軸） | **3件（全主軸）** |
| REFLECT | 2件（ライフパス・十二運） | 1件（ライフパス） | **1件（ライフパス）** |
| 強化属性 | 3属性（EXPLORE・OBSERVE・REFLECT） | 2属性（EXPLORE・OBSERVE） | **2属性（EXPLORE・OBSERVE）** |
| 核／競合／悩み | ― | EXPLORE／expression 軸1件／EXPLORE | **記録と同一**（競合の解決類型は C 条件転換） |
| 全文文字数 | ― | 3,050字 | **3,050字** |

実データにおける胎の属性は **EXPLORE, OBSERVE, CHANGE** であり、REFLECT は含まれない。§6 の「胎＝OBSERVE, REFLECT, CHANGE」が誤りであり、EXPLORE の件数・REFLECT の件数・強化属性の集合の差はすべてこの1件の誤りで説明できる。§10.2 の記録は実測と完全に一致する。

## 6. 全7件の照合結果

§10.2 の記録と再実行結果を、年齢・年齢区分・ライフパス・太陽黄経・太陽サイン・日柱・月支・十二運・属性集計（件数と出現元）・核・強化属性・競合（軸）・悩みの属性・全文文字数について機械照合した。さらに G1 については §10.2 が引用する第1章冒頭文と生成文の一致も確認した。

| ケース | 年齢／区分 | 核 | 競合と解決類型（再実行） | 悩み | 文字数（記録＝実測） | 判定 |
|---|---|---|---|---|---|---|
| G1 1990-03-24 | 36／S4 | BOLD | なし | BOLD | 2,896 | 一致 |
| G2 1975-06-15 | 51／S5 | EXPLORE | expression＝C 条件転換 | EXPLORE | 3,050 | 一致 |
| G3 2000-02-29 | 26／S4 | COOP | なし | COOP | 2,898 | 一致 |
| G4 2015-08-10 | 11／S1 | BOLD | expression＝C 条件転換、risk＝F 優先順位 | BOLD | 2,777 | 一致 |
| G5 1950-01-04 | 76／S8 | EXPLORE | awareness＝C 条件転換、design＝D 段階分離、tempo＝C 条件転換、thinking＝F 優先順位（第1章に現れるのは先頭2件まで） | なし（区分テーマのフォールバック） | 3,088 | 一致 |
| G6 2023-04-18 | 3／S0 | SOCIAL | agency＝F 優先順位、awareness＝C 条件転換、expression＝D 段階分離（第1章は先頭2件まで。章構成は過去の章なしの7部） | SOCIAL | 2,427 | 一致 |
| G7 1930-06-20 | 96／S9 | EXPRESS | awareness＝C 条件転換、expression＝C 条件転換 | EXPRESS | 3,153 | 一致 |

**§10.2 の記録は 7/7 件・全項目で再実行と一致した。** あわせて、§6 対応表から機械的に集計を導く方法では G1・G2 のみが実測と食い違い、他の5件は一致することも確認した。これは E.L.I.S. の独立検算（文書内整合性 5/7 件）と正確に対応する。

## 7. §6 対応表と実データの差異（全35件中の13件）

§6 の表を実データ（content_data.json の attributes 配列）と全件照合した結果、13件が食い違っていた。以下は旧（§6 v1）→正（実データ、格納順）。

- ライフパス 4：PRACTICAL, SUSTAIN, STABLE, PLAN → **PLAN, CAUTIOUS, SUSTAIN, STABLE**
- ライフパス 9：EXPRESS, EXPLORE, SOCIAL, CHANGE → **COOP, EXPLORE, REFLECT, CHANGE**
- ライフパス 22：LEAD, PLAN, SUSTAIN, BOLD → **PLAN, PRACTICAL, SUSTAIN, LEAD**
- 牡牛座：PRACTICAL, SUSTAIN, STABLE, CAUTIOUS → **STABLE, SUSTAIN, CAUTIOUS**（3件）
- 蟹座：COOP, REFLECT, OBSERVE → **COOP, REFLECT, STABLE**
- 乙女座：PRACTICAL, PLAN, CAUTIOUS, OBSERVE → **OBSERVE, PLAN, CAUTIOUS**（3件）
- 水瓶座：EXPLORE, CHANGE, RESPOND → **CHANGE, EXPLORE, LEAD**
- 長生：LEAD, EXPRESS, BURST → **EXPLORE, SUSTAIN, CHANGE**
- 沐浴：EXPRESS, OBSERVE, CHANGE → **RESPOND, CHANGE, EXPRESS**
- 建禄：LEAD, PLAN, BOLD → **SUSTAIN, PRACTICAL, STABLE**
- 衰：CAUTIOUS, OBSERVE, PRACTICAL → **CAUTIOUS, OBSERVE, PLAN**
- 墓：STABLE, PLAN, SUSTAIN → **SUSTAIN, REFLECT, PRACTICAL**
- 胎：OBSERVE, REFLECT, CHANGE → **EXPLORE, OBSERVE, CHANGE**

このうちゴールデンケース7件の使用要素に含まれるのは沐浴と胎の2件のみで、不整合が G1・G2 にだけ現れた理由はこれで説明できる。残りの11件は今回のケース照合には現れないが、対応表そのものの誤りとして棚卸し記録 v2 で訂正した。

なお、原設計資料 `notes/elis_research_21_reading_content.md` の属性割り当て表は実データと全件一致しており、§6 の誤りは原設計とも実データとも異なる値が §6 に入ったものである。§6 の誤値が生成された具体的な過程（いつの作業で、どの写しから入ったか）は、残された成果物からは特定できない（この点のみ UNKNOWN とする）。

## 8. Python エンジンとの突合

日柱・月支・十二運（`constants.twelve_stage`、サイト側「建禄」はエンジン側「臨官」と読み替え）・ライフパス（`numerology.chart.life_path`）を Python エンジンで独立に計算し、再実行結果と照合した。**全7件で一致**した。サイトの JavaScript 移植と Python エンジンの間に計算の食い違いはない。

## 9. 原因分類（確定）

- **分類：対応表の抽出誤り**（棚卸し記録 §6 が、content_data.json の実データから正しく抽出されていなかった）。
- 根拠：
  1. 埋め込みデータと正本 JSON は完全一致し、データと実装の不一致はない（§2）。
  2. §6 は35件中13件が実データと食い違う（§7）。
  3. 現行コードの無変更再実行の結果は、実データから機械的に導いた集計・競合と全7件で一致する（§6）。
  4. §10.2 の記録は再実行と全7件・全項目で一致し、文字数と引用文まで一致する。したがって「棚卸し記録（§10.2）の転記誤り」でも「前回の再現手順の問題」でもない（§4〜§6）。
  5. G1・G2 の差異は、§6 の誤りのうち沐浴・胎の2件だけで完全に説明でき、他の5件が一致する理由（該当要素の §6 項目が正しかった）とも整合する。
  6. Python エンジンとの独立突合も全7件一致し、計算実装側に原因はない（§8）。
- 残る UNKNOWN：§6 の誤値が生成された具体的な過程のみ（§7 末尾）。これは不整合の所在と原因の確定には影響しない。

## 10. 実物の変更有無

- `site/index.html`、`reading/content_data.json`、棚卸し記録 v1 原本は**無変更**（作業前後の SHA-256 一致で確認）。
- 本調査で新規作成したのは、基準成果物一式・棚卸し記録 v2・本報告書のみ。計算規則・属性対応表・統合規則の変更、期待値に合わせる目的のコード修正は行っていない。

## 11. 基準成果物の固定（R454-1 の閉鎖条件への対応）

`notes/phase0-baseline/` に以下を固定した。

- `manifest.json`：対象ファイルのサイズ・SHA-256、git リポジトリではない旨、実行環境（Node v24.22.1）、基準日の供給規則、本文テキストの描画規則、成果物一覧（22ファイル分のサイズ・SHA-256）。
- `reproduce_baseline.mjs`：別セッションから再実行できる再現スクリプト。既定は検証モードで、再実行結果が `expected/` と全件一致すれば終了コード 0 を返す（作業ディレクトリを変えての実行でも全件 MATCH を確認済み）。
- `fixtures/G1.json`〜`G7.json`：入力（生年月日・ケースの位置づけ・基準条件）。
- `expected/G1.result.json`〜`G7.result.json`：計算要素、属性と出現元、属性の並び順、核、競合判定と解決類型、悩み・対処の選択、章構成、全文文字数。
- `expected/G1.reading.txt`〜`G7.reading.txt`：生成文の全文。

## 12. 棚卸し記録 v2 の修正内容

`notes/nenmon_phase0_inventory_2026-12-11_v2.md`（40,437 バイト、SHA-256 `b0c370582cecbbb5…`）を新規作成した（v1 原本は無変更）。

- §6 の対応表13件を実測に基づいて訂正（修正履歴を v2 の §15 に旧→正の一覧で明記）。
- §1 に対象ファイルの SHA-256 と「git リポジトリではない」旨を追記。
- §10.1 に基準成果物の固定先と「いま」の供給値の固定方法を追記。
- §10.2 の値は、再実行で全件一致を確認したため一切変更していない。

## 13. 未解決事項

- §6 の誤値が生成された具体的な過程は、残された成果物からは特定できない（UNKNOWN）。ただし不整合の所在（§6）と正しい値（実データ）は確定済みであり、Phase 0 の凍結の障害にはならない。
- 公開版サイト（https://nenmon.pages.dev/）と `site/index.html` のバイト単位の同一性は、本調査の範囲外であり未確認のまま（棚卸し記録 §13 の項目1と同じ）。
- 正式設計書 v2 への改訂（R454-2〜R454-8）は本調査の範囲外であり、別途の作業になる。
