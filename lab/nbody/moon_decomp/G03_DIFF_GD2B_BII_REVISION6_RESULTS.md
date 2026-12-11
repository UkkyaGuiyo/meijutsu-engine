# G03-DIFF GD-2b B-ii 限定修正（第6回）実施記録 — EVP-477

- 日付：2026-12-11
- 根拠：E.L.I.S. 裁定 EVP/1-20261211-477-R（F476-1 の固定追加と F476-2 の限定追補を確定し、限定修正を許可）。限定追補 `G03_DIFF_BII_FORMAL_SPEC_v6_ADDENDUM_EVP477.md`（2,903 B、SHA-256 `52c9b04c195987f76b453030d080c4d46fb2b359a91f30cfb4290530a7c115b6`）は彼女の添付から取得・配置され、実測ハッシュが提示値と一致することを確認した。
- 対象：`g03diff_gd2b_bii_run.py` のみ。変更範囲は固定・照合・仕様識別・記録処理に限定した。専用 RHS・積分ループ・数値比較・誤差閾値・プロセス管理には手を加えていない。
- 実施しなかったこと：prestart の再実施、授権 JSON の作成、正式時間積分（stage-s / stage-m / stage-l）。これらは限定ソース監査の通過後に別途許可される。旧 prestart の証拠は `archive/a000145ae7d99ba10fa8fdef49d6350c4590404a23d8d6b52d7ec8167e1ab3e5/` に保全済みで、本修正では一切変更していない（検証前後でハッシュ一致を確認）。

## 1. FIXED_HASHES への4項目追加（F476-1）

追加前に各実ファイルの SHA-256 を実測し、彼女が EVP-477 で提示した値と全て一致することを確認してから追加した。固定対象は既存18点＋4点＝**22点**となり、`verify_fixed_hashes()` の全件再照合が問題なし（空リスト）であることを確認した。

| ファイル | サイズ | SHA-256 | 位置づけ |
|---|---|---|---|
| g03diff_gd2a_driver.py | 10,034 B | `cd6056a288e996ca6ebda9099b1484248ea7fb92ae81b1b5ecc442069cf8a69a` | 固定済み run / gate / r5 が import し BlockStepper が実際に使われる実行時依存 |
| g03diff_gd2b_r2.py | 24,147 B | `e85965324d809355c55d33cc9c73e83c7c39d4900fab93b9b966187539e01c5c` | 固定済み r5 の top-level import でロードされる（関数は B-ii 経路から到達しない） |
| g03diff_gd2b_r3.py | 50,494 B | `f8d5022212358b0b435ac0ce753849c442ada3a977fe4c27f4d2c020770d259f` | 同上 |
| G03_DIFF_BII_FORMAL_SPEC_v6_ADDENDUM_EVP477.md | 2,903 B | `52c9b04c195987f76b453030d080c4d46fb2b359a91f30cfb4290530a7c115b6` | 限定追補そのもの（追補 §3：マニフェスト固定対象かつ段階開始時の再照合対象） |

除外した `g03diff_gd2b_r1.py`（48,542 B、SHA-256 `576dfe2a697ae194f673804d7ff4ac152868b85a3f209f51da0e45bc8d0dbcf3`）は固定対象へ追加していない。B-ii の実行経路では import されず、確認記録（G03_DIFF_GD2B_BII_F476_CONFIRMATION.md）の根拠と彼女の裁定に従う。次回監査では r1 の実体も提出する。

## 2. 仕様識別・授権範囲の表記（v6＋限定追補への対応）

- 実行前マニフェストの `specification` 表記を「仕様 v6（EVP-438）＋限定追補 EVP477（BIi-L の A2 省略）」の併記に変更し、マニフェストへ `authorization_scope`（AUTH_SCOPE の値そのもの）を新たに記録するようにした。
- `AUTH_SCOPE` を「… under G03_DIFF_BII_FORMAL_SPEC_v6 + G03_DIFF_BII_FORMAL_SPEC_v6_ADDENDUM_EVP477 (limited addendum, EVP/1-20261211-477)」へ更新した。今後の授権 JSON はこの範囲表記と一致しなければ段階開始を拒否する（従来どおり fail-closed）。
- prestart 記録の `judgment_criteria.a2_settings` に実施範囲（BIi-S / BIi-M は A2 両経路を実施、BIi-L は NOT_RUN_BY_DESIGN）を明記した。
- ファイル冒頭の Authority 記述と BIi-L の説明にも限定追補を反映した。

## 3. BIi-L の A2 省略の記録（F476-2／限定追補 §2 の記録形式）

- `_stage_l_body` のケース記録に `method1_A2_control` / `method2_A2_control` を新設し、いずれも `{"status": "NOT_RUN_BY_DESIGN", "note": …}` の形で記録するようにした。数値ゼロ・成功・失敗・未確認とは区別され、精度の PASS ではない旨を note に明記した。完了条件（conditions）にも文字列項目 `a2_control: NOT_RUN_BY_DESIGN …` を追加した（真偽条件の集合には影響しない）。
- 費用見積もり（`estimate_costs`）では、BIi-L の `a2_method1_s` / `a2_method2_s` は従来どおり 0.0 のままとしつつ、段階記録に `a2_status: "NOT_RUN_BY_DESIGN"` と `a2_allocation_note`（0 秒は計画上の割当値であり実測値ではない旨）を追加した。BIi-S / BIi-M は `a2_status: "RUN"` と記録する。見積もりの basis にも `bii_l_a2` の説明を追加した。
- BIi-L の他の実施範囲（A1 両経路・H1・二腕対照・局所検証・自己収束比較・D_21 とその識別状態）は変更していない。

## 4. 検証結果（全て隔離環境で実施）

隔離環境 `/tmp/bii_iso_rev6/`（lab/nbody/moon_decomp の複製＋ notes の裁定438＋ final の GM 出所ファイル）に複製を置き、正式な証拠ファイルへは一切書き込んでいない。検証の前後で正式マニフェスト・結果 JSON・結果報告および archive 内の全ファイルの SHA-256 が不変であることを照合した。

1. **固定22点の全件再照合**：実環境および隔離環境の双方で `verify_fixed_hashes()` が問題なしを返した。
2. **追加ファイルの欠落・不一致による段階開始拒否**：隔離環境で専用検査（21項目、全て PASS）を実施した。正常な固定集合では `require_stage("BIi-S", …)` が開始を認める対照を確認した上で、追加4ファイルのそれぞれについて (a) 末尾へ1バイト追加した改変コピーではハッシュ不一致として検出され段階開始が `StageFail`（fixed-input verification failed）で拒否されること、(b) ファイルを除去した状態では欠落として検出され同様に拒否されること、を確認した。復元後は全件再照合が再び通った。
3. **異常系回帰試験**：`bii_rev3_regression_tests.py` を隔離環境で実行し、**68件全件合格**（68 checks, 68 passed, 0 failed、終了コード0）。試験スクリプト自体は変更していない。隔離用の複製でのみ、冒頭の HERE 定数を隔離先パスへ差し替えた（原本は無変更、SHA-256 `e1f75c560e7461ee3a8f53cb10e322741a3cfa72787ab9b18520b3f6ea8d7d01` のまま）。
4. **費用見積もりの記録形式**：隔離環境で `estimate_costs` を関数レベルで確認した。BIi-S：A2 方式 (1)・(2) とも 2.941 s、`a2_status: RUN`、合計 362.3 s。BIi-M：同 14.704 s、`RUN`、合計 1,584.7 s。BIi-L：同 0.0 s、`a2_status: NOT_RUN_BY_DESIGN`（割当注記付き）、合計 967.1 s。全段階 feasible（上限 10,800 s 以下）で、前回 prestart の見積もり（362 / 1,585 / 967 s）と一致する。
5. **変更範囲の確認**：変更は `g03diff_gd2b_bii_run.py` の冒頭記述、SPEC_ADDENDUM_PATH 定数、FIXED_HASHES、AUTH_SCOPE、マニフェスト生成（specification / authorization_scope）、prestart 判定基準記録（a2_settings.scope）、費用見積もりの A2 状態記録、BIi-L 段階本体の A2 記録、に限られる。凍結ファイル（追加対象4ファイル自体・仕様書 v6・専用 RHS・参照ソース・ケース表ほか固定22点）は全て無変更で、検証後も提示ハッシュと一致する。

## 5. 変更ファイルと次回提出物

| ファイル | サイズ | SHA-256 | 備考 |
|---|---|---|---|
| g03diff_gd2b_bii_run.py（変更） | 189,236 B | `dc15f06104b9036f1c745bbeb347fbf43a179c1d9b19aaeabd0da2a39f71b9fd` | 修正前：183,500 B、`896dc7ba4cc18c703a188f1991a8a079b782128dbf603c83c2806f01c2ee18fa` |
| g03diff_gd2a_driver.py（無変更・追加依存） | 10,034 B | `cd6056a288e996ca6ebda9099b1484248ea7fb92ae81b1b5ecc442069cf8a69a` | 次回監査の提出対象 |
| g03diff_gd2b_r2.py（無変更・追加依存） | 24,147 B | `e85965324d809355c55d33cc9c73e83c7c39d4900fab93b9b966187539e01c5c` | 次回監査の提出対象 |
| g03diff_gd2b_r3.py（無変更・追加依存） | 50,494 B | `f8d5022212358b0b435ac0ce753849c442ada3a977fe4c27f4d2c020770d259f` | 次回監査の提出対象 |
| g03diff_gd2b_r1.py（無変更・固定から除外） | 48,542 B | `576dfe2a697ae194f673804d7ff4ac152868b85a3f209f51da0e45bc8d0dbcf3` | 次回監査では実体を提出する |
| G03_DIFF_BII_FORMAL_SPEC_v6_ADDENDUM_EVP477.md（無変更） | 2,903 B | `52c9b04c195987f76b453030d080c4d46fb2b359a91f30cfb4290530a7c115b6` | 固定対象へ追加済み |
| g03diff_gd2b_bii_rhs.py（無変更） | 28,403 B | `48db180129df9d04df558d5d96c5d7c44e7667b99b86dc740a443d5850771e1a` | 専用 RHS |
| bii_rev3_regression_tests.py（無変更） | 47,195 B | `e1f75c560e7461ee3a8f53cb10e322741a3cfa72787ab9b18520b3f6ea8d7d01` | 隔離複製でのみ HERE を差し替え |

次回の限定ソース監査へは、修正版実行係・変更差分・追加依存ソース3点（gd2a_driver・r2・r3）・除外した r1 の実体・本実施記録を提出する。prestart の再実施と授権 JSON の作成は、その監査の通過後に別途許可されるまで行わない。
