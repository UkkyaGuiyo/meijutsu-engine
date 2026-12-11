# G03-DIFF GD-2b B-ii prestart 実施記録

- 実施日時：2026-12-11 20:42:21–20:42:46 JST（11:42:21–11:42:46 UTC）
- 実施根拠：E.L.I.S. 裁定 EVP-474（prestart 条件付き許可）。許可範囲は prestart のみ。stage-s／stage-m／stage-l は未許可のため実行していない。
- 実行コマンド：`python3 g03diff_gd2b_bii_run.py prestart`（`lab/nbody/moon_decomp/` で実行）
- 終了状態：**prestart PASS**（終了コード 0、標準出力 `prestart PASS`）
- run_id：`a000145ae7d99ba10fa8fdef49d6350c4590404a23d8d6b52d7ec8167e1ab3e5`（実行前マニフェスト JSON の SHA-256）

## 実施前条件の確認結果（全5項目を確認のうえで実施）

### 条件1：承認対象ソースの SHA-256 一致 — PASS

| ファイル | 期待値 | 実測値 | 判定 |
|---|---|---|---|
| g03diff_gd2b_bii_run.py | `896dc7ba4cc18c703a188f1991a8a079b782128dbf603c83c2806f01c2ee18fa` | 同左 | 一致 |
| g03diff_gd2b_bii_rhs.py | `48db180129df9d04df558d5d96c5d7c44e7667b99b86dc740a443d5850771e1a` | 同左 | 一致 |

### 条件2：固定ファイル18点の再照合 — PASS

実行係の `FIXED_HASHES`（18点）を独立に再計算し、全点一致を確認した。実行係自身の `verify_fixed_hashes()` も空（問題なし）を返した。

対象：実施仕様 v6、EVP-438 裁定記録、g03diff_gd2b_core.py、g03diff_gd2b_taylor.py、g03diff_gd2b_r4.py、g03diff_gd2b_r5.py、g03diff_gd2b_gate.py、g03diff_gd2b_gate2.py、g03diff_gd2b_run.py、g03diff_bii_audit.py、gate 結果・マニフェスト、gate2 結果・マニフェスト、監査結果・マニフェスト、ケース表 g03diff_gd2b_cases.json、g03diff_gd2b_ref.py — 18点すべて一致。

### 条件3：依存ソースのリーフ性（プロセス生成経路なし） — PASS

- 確認方法：実行係から到達するプロジェクト内モジュールの推移的 import 閉包（AST 解析、13ファイル：実行係本体＋依存12ファイル）を求め、各ファイルについてプロセス生成 API（`subprocess`、`os.system`、`os.popen`、`posix_spawn`、`os.spawn*`、`os.exec*`、`os.fork`、`multiprocessing`、`Popen`、`create_subprocess` 等）を走査した。動的ロード（`__import__`、`eval`、`exec`）も併せて走査した。
- 確認対象（依存12ファイル）：g03diff_gd2b_bii_rhs.py、g03diff_gd2b_ref.py、g03diff_gd2b_core.py、g03diff_gd2b_gate.py、g03diff_gd2b_run.py、g03diff_gd2b_taylor.py、g03diff_gd2b_r1.py、g03diff_gd2b_r2.py、g03diff_gd2b_r3.py、g03diff_gd2b_r4.py、g03diff_gd2b_r5.py、g03diff_gd2a_driver.py。
- 結果：12ファイルすべてでプロセス生成経路のヒットなし。動的ロードは `importlib.metadata`（バージョン照会のみ）だけで、コードの動的読み込みはない。
- 実行係本体については、`subprocess` の使用は親側の `_start_child()`（ユニット起動）1箇所に限定され、ユニットハンドラ群（`_unit_*` および `_CHILD_UNITS`）からは `_run_unit`／`_start_child`／`subprocess` への参照がないこと（＝実行子は再帰的にプロセスを生成しないこと）を確認した。親の単一スレッド方式は維持されている。

### 条件4：授権 JSON を作成しない — PASS（遵守）

- 実行前の時点で `g03diff_gd2b_bii_authorization.json` は存在せず、作成していない。実行後も存在しないことを確認した。実行は prestart のみに限定した。

### 条件5：不一致・停止未確認・必須条件不合格時の停止 — 該当事象なし

- 実施前確認で不一致はなく、prestart 実行中も停止未確認・必須条件の不合格は発生しなかった（全ユニットが正常終了し、停止手続きは一度も発動しなかった）。

### 証拠ファイルの衝突確認

- 実行前の時点で、prestart の出力先である `g03diff_gd2b_bii_results.json`、`g03diff_gd2b_bii_manifest.json`、`G03_DIFF_GD2B_BII_RESULTS.md` はいずれも存在しなかった。既存の正式証拠の上書きは発生していない。残留していたユニット一時ファイル・ロックファイル・実行中プロセスもなかった。

## prestart 実行結果の要約（実行前マニフェスト JSON の prestart 記録より）

- 総合：`pass: true`、固定入力の問題 `fixed_input_problems: []`
- prestart レコード状態：COMPLETED（ユニット4件すべて終了コード 0、停止未確認なし、全件「窓内確認済み」）

| 確認項目 | 結果 | 要点 |
|---|---|---|
| gate2 完了照合 | PASS（ok: true） | gate2 結果・マニフェストのハッシュ一致、全ゲート strict true、段階キー完全一致 |
| 変換同一性試験 | PASS（ok: true） | 全28成分が完全一致（exact_zero、最大絶対差 0.0）。精度保持経路を確認 |
| RHS-1・2・5 アンカー（必須経路） | PASS（mandatory_ok: true、ok: true） | 最大偏差 rhs1 = 9.63e-18、rhs2 = 9.63e-18、rhs5 = 1.04e-10（いずれも閾値 3e-10 以下） |
| RHS-3・4 アンカー（A2 診断） | 記録済み | 偏差は rhs3／rhs4 とも最大 9.68e-18 級（診断記録として保存） |
| 加速度の独立丸め照合 | PASS | 方法Aのビット完全一致（`ap_method_a_bit_exact: true`）。無次元丸め量は最大でも 5.9e-30 級 |
| Kepler アンカー（基準腕） | PASS（ok: true） | 解析 Kepler 解（dps 80）との偏差 base_r = 1.76e-15、base_u = 1.02e-15（閾値 3e-10 以下）。対象ケース B2-1e-09@I-S |
| 段階別費用見積もり | PASS（feasible: true） | BIi-S 約 362 s、BIi-M 約 1,585 s、BIi-L 約 967 s（いずれも段階上限の半分 10,800 s 以下） |
| 出所（provenance） | 記録済み | 初期状態の出所 `stage5_B_yearly.npz`（SHA-256 `823ffd12…`）、GM の出所 `asteroid_ic_j2000.npz`（SHA-256 `66ae50a6…`）をマニフェストへ固定 |

## 生成された証拠ファイル

| ファイル | サイズ | SHA-256 |
|---|---|---|
| `lab/nbody/moon_decomp/g03diff_gd2b_bii_manifest.json`（実行前マニフェスト：全設定・同一性・provenance・prestart 全結果） | 24,159 B | `a000145ae7d99ba10fa8fdef49d6350c4590404a23d8d6b52d7ec8167e1ab3e5`（= run_id） |
| `lab/nbody/moon_decomp/g03diff_gd2b_bii_results.json`（結果：prestart レコードとユニット監視記録） | 3,054 B | `539b4807e4489593d92fc4dc47338f09225c41719a7cac3d14ff28638f3d9d50` |
| `lab/nbody/moon_decomp/G03_DIFF_GD2B_BII_RESULTS.md`（報告書：段階はすべて未開始） | 204 B | `de4865a339c5c699df62815ac1a3c7748cc89fc78109681f954325296a73f78d` |

- 変換同一性試験結果・各アンカー結果・丸め照合・Kepler アンカー結果・費用見積もり・実行前条件（固定ファイル照合）の詳細は、すべて実行前マニフェスト JSON の `prestart` 記録内に格納されている（個別ファイルとしては分離されていない）。
- ユニット一時ファイル（`_bii_unit_*`）は実行後に残っていない。

## 備考

- 正式時間積分（stage-s／stage-m／stage-l）は未許可のため実行していない。次段階は prestart 結果の審査提出と、E.L.I.S. による最終実行授権の裁定である。
- 凍結ファイル・実施仕様 v6・ソースは変更していない。作業台帳は編集していない。
