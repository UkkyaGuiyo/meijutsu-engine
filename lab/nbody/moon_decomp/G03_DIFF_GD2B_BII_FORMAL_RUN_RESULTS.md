# G03-DIFF GD-2b B-ii 正式時間積分 実施記録

- 授権：EVP/1-20261211-479（自称 479-R、TYPE: FINAL_EXECUTION_AUTHORIZATION、VERDICT: ACCEPT_WITH_CONDITIONS）
- 授権対象 run_id：`7b073c7a9bbdeadd36f9d132ea0e6721005c63c0b3829028aace07eb3e52b80b`（実行前マニフェストの SHA-256）
- 基準仕様：実施仕様 v6（SHA-256 `0281419ff02aa9bfc52048a076fb44e21f224338acea01f2a1d2f834b473d715`）＋限定追補 EVP477（SHA-256 `52c9b04c195987f76b453030d080c4d46fb2b359a91f30cfb4290530a7c115b6`）
- 承認済み実行係 SHA-256：`dc15f06104b9036f1c745bbeb347fbf43a179c1d9b19aaeabd0da2a39f71b9fd`／専用 RHS SHA-256：`48db180129df9d04df558d5d96c5d7c44e7667b99b86dc740a443d5850771e1a`（実施前に実測一致を確認）
- 実施日：2026-12-11

## 1. 裁定記録ファイルの改名

- 裁定記録を `notes/elis_verdict_479_bii_final_authorization_accept.md` から、彼女が授権 JSON テンプレートで指定したファイル名 `notes/elis_verdict_479_bii_final_authorization.md` へ改名した（リポジトリルート `~/workspace/meijutsu-engine/notes/` 内）。
- 改名後の SHA-256 は `84d5a21430d665cd839526bc7366bfaa380134ffd8003b8535c3dc0e6691da14`（7,177 B）で、改名前の値と同一であることを確認した（内容無変更）。
- 改名の事実は `~/vestard-ops/evp/id_ledger.jsonl` へ補正エントリ（status: verdict_file_renamed）を1件追記した。既存エントリは変更していない。

## 2. 授権 JSON の作成と内容照合

- 保存先：`lab/nbody/moon_decomp/g03diff_gd2b_bii_authorization.json`（479 B、SHA-256 `5d049512c5279119613185bacfbf66cd9cee4cf8dca589c674255763902a9638`）
- 内容は彼女のテンプレートどおり（キー順序・値とも）。`verdict_file_sha256` のプレースホルダーは、改名後の裁定記録ファイルの実測 SHA-256 `84d5a21430d665cd839526bc7366bfaa380134ffd8003b8535c3dc0e6691da14` へ置換した。
- 運用者による内容照合（EVP-422 R6 以来の照合）の結果：
  - JSON として妥当。`authorized` は JSON boolean true。
  - `verdict` は `EVP/1-20261211-479-R` で、裁定記録の自称番号・裁定種別（FINAL_EXECUTION_AUTHORIZATION）・総合裁定（正式時間積分 AUTHORIZED）と一致。
  - `scope` は実行係内の `AUTH_SCOPE` 定数と完全一致（AST で抽出して照合）。
  - `manifest_sha256` は実行前マニフェスト実ファイルの SHA-256 と一致し、授権対象 run_id と同一。
  - `verdict_file` の実体が存在し、その SHA-256 が `verdict_file_sha256` と一致。
  - 裁定記録の内容（授権対象 run_id・承認済み実行係／専用 RHS／仕様 v6／限定追補の各ハッシュ）と授権 JSON の内容に齟齬なし。
- パス解決に関する注記：テンプレートの `verdict_file` は `../../notes/elis_verdict_479_bii_final_authorization.md` であり、実行係の置き場所（`lab/nbody/moon_decomp/`）から解決すると `lab/notes/` を指す。裁定記録の正本はリポジトリルートの `notes/` にあるため、正本とバイト単位で同一の写しを `lab/notes/elis_verdict_479_bii_final_authorization.md` にも配置し、テンプレートのパスが指す実体とハッシュ（`84d5a214…`）が一致する状態にした。正本・写しとも SHA-256 は同一である。
- 実行前マニフェスト（`g03diff_gd2b_bii_manifest.json`）は編集していない。全段階終了後も SHA-256 は `7b073c7a9bbdeadd36f9d132ea0e6721005c63c0b3829028aace07eb3e52b80b` のまま不変であることを確認した。

## 3. 段階の実行結果

実行は段階ごとに分けて行い、各段階の機械判定（結果 JSON の `gate_pass` とケース別必須条件）を確認してから次の段階へ進んだ。設定・精度・閾値の変更は行っていない。異常（`anomalies`）は全期間を通じて空であった。

### 3.1 BIi-S（stage-s）

- 実行：2026-12-11 12:23:49–12:33:09 UTC（21:23:49–21:33:09 JST）、終了コード 0
- 段階判定：status COMPLETED、gate_pass = True（実行ユニット 92 件）
- ケース別（1周期・各9標本）：

| ケース | mandatory | 参照判定（全体／群／Δλ） | D_21 r_max | D_21 u_max | Δλ 最大絶対誤差（目標 1e-5″） |
|---|---|---|---|---|---|
| B2-1e-06@I-S | PASS | PASS／PASS／PASS | 1.2710e-10 | 1.9177e-10 | 4.4853e-14″ |
| B2-1e-09@I-S | PASS | PASS／PASS／PASS | 1.2710e-16 | 1.9177e-16 | 4.4669e-17″ |
| B2-1e-12@I-S | PASS | PASS／PASS／PASS | 1.2710e-22 | 1.9177e-22 | 4.4893e-20″ |

- 必須条件の内訳（各ケース共通）：global_error_and_dlambda_pass、local_no_e_control_mismatch、method1_A1_integration_ok、method2_A1_integration_ok、reference_preconditions_pass、response_scale_consistent の全件 True（β 1e-9・1e-12 のケースでは restoration_pass も True）。

### 3.2 BIi-M（stage-m）

- 実行：2026-12-11 12:33:16–13:01:06 UTC（21:33:16–22:01:06 JST）、終了コード 0
- 段階判定：status COMPLETED、gate_pass = True（実行ユニット 235 件）
- ケース別（5周期・各41標本）：

| ケース | mandatory | 参照判定（全体／群／Δλ） | D_21 r_max | D_21 u_max | Δλ 最大絶対誤差（目標 1e-5″） |
|---|---|---|---|---|---|
| B2-1e-06@I-M | PASS | PASS／PASS／PASS | 3.4555e-09 | 5.8505e-09 | 1.2346e-12″ |
| B2-1e-09@I-M | PASS | PASS／PASS／PASS | 3.4554e-15 | 5.8504e-15 | 1.2386e-15″ |
| B2-1e-12@I-M | PASS | PASS／PASS／PASS | 3.4554e-21 | 5.8504e-21 | 1.2350e-18″ |

- 必須条件の内訳は BIi-S と同構成で全件 True。

### 3.3 BIi-L（stage-l）

- 実行：2026-12-11 13:01:14–13:32:42 UTC（22:01:14–22:32:42 JST）、終了コード 0
- 段階判定：status COMPLETED、gate_pass = True（実行ユニット 312 件）
- ケース：B2-1e-09@I-L（β 1e-9、25周期、201標本）
- 完了条件（結果 JSON の completion_conditions）：m1_completed_without_stop = True、h1_completed_without_stop = True、self_convergence_recorded = True、two_arm_spread_recorded = True、d21_recorded = True、local_no_e_control_mismatch = True。
- 主要指標：D_21 r_max = 1.0762e-13、u_max = 1.5837e-13。M1・H1 自己収束比較：base_r = 1.8534e-13、base_u = 2.0063e-13、delta_r = 2.6779e-11、delta_u = 1.7859e-10。二腕の設定変更スプレッド：delta_r = 9.4082e-06、delta_u = 6.2919e-05。局所分類の集計：COMPARISON_RECORD 510 件、NOT_ASSESSABLE 102 件、INVESTIGATE 0 件、CONSERVATIVE_ESTIMATE 0 件。局所 e-control 不一致は 0 件。
- A2 対照（方式1・方式2とも）は限定追補 EVP477 に基づき設計上省略され、状態は NOT_RUN_BY_DESIGN として記録された（成功・失敗・未確認のいずれでもなく、精度の PASS でもない）。
- **参照精度は NOT_ASSESSABLE である。** BIi-L には参照 (3) が存在しないため D_nonlinear は NOT_ASSESSABLE であり、D_21 はその代替ではない。本段階の完了は参照精度の PASS を意味しない（結果 JSON の conclusion にも同旨が記録されている）。

## 4. 証拠ファイルの一覧

| ファイル | サイズ | SHA-256 | 備考 |
|---|---|---|---|
| `lab/nbody/moon_decomp/g03diff_gd2b_bii_authorization.json` | 479 B | `5d049512c5279119613185bacfbf66cd9cee4cf8dca589c674255763902a9638` | 本実施で作成。結果 JSON に授権ファイルとして固定済み |
| `lab/nbody/moon_decomp/g03diff_gd2b_bii_manifest.json` | 25,501 B | `7b073c7a9bbdeadd36f9d132ea0e6721005c63c0b3829028aace07eb3e52b80b` | 実行前マニフェスト。無編集・不変（= run_id） |
| `lab/nbody/moon_decomp/g03diff_gd2b_bii_results.json` | 4,394,475 B | `111be69802941e2a6296fb5e3aab52e0168558dbe747f08623d786b7b0f61e10` | 実行係が段階ごとに更新した結果証拠 |
| `lab/nbody/moon_decomp/G03_DIFF_GD2B_BII_RESULTS.md` | 2,963 B | `2677be03ebbfe9435c0efb63be0390ba1c90eb6d7ec7910186c5c313a9588c4d` | 実行係の結果報告 |
| `notes/elis_verdict_479_bii_final_authorization.md` | 7,177 B | `84d5a21430d665cd839526bc7366bfaa380134ffd8003b8535c3dc0e6691da14` | 裁定記録（正本、改名後） |
| `lab/notes/elis_verdict_479_bii_final_authorization.md` | 7,177 B | `84d5a21430d665cd839526bc7366bfaa380134ffd8003b8535c3dc0e6691da14` | 授権 JSON の verdict_file が指す写し（正本とバイト同一） |

（このほか実行係のロックファイル `g03diff_gd2b_bii_runner.lock`（70 B）が実行に伴い更新されたが、証拠ではない。）

## 5. 最終的な run の状態

- run_id `7b073c7a9bbdeadd36f9d132ea0e6721005c63c0b3829028aace07eb3e52b80b` の正式時間積分は、BIi-S・BIi-M・BIi-L の3段階すべてが COMPLETED（gate_pass = True）で終了した。
- BIi-S・BIi-M の全6ケースは必須条件と参照判定の全件が PASS。BIi-L は完了条件をすべて満たして完了したが、参照精度は NOT_ASSESSABLE のままである。
- 正式積分の精度評価そのものは現時点では NOT_ASSESSABLE であり、結果監査は E.L.I.S. による実行後の審査に委ねられる。
