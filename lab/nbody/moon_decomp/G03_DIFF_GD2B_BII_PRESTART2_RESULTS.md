# G03-DIFF GD-2b B-ii prestart 再実施記録

- 実施日時：2026-12-11 21:14:27–21:14:49 JST（12:14:27–12:14:49 UTC）
- 実施根拠：E.L.I.S. 裁定 EVP-478（prestart 再実施の条件付き許可）。許可範囲は prestart のみ。stage-s／stage-m／stage-l は未許可のため実行していない。
- 実行コマンド：`python3 g03diff_gd2b_bii_run.py prestart`（`lab/nbody/moon_decomp/` で実行）
- 終了状態：**prestart PASS**（終了コード 0、標準出力 `prestart PASS`）
- 新 run_id：`7b073c7a9bbdeadd36f9d132ea0e6721005c63c0b3829028aace07eb3e52b80b`（新しい実行前マニフェスト JSON の SHA-256）
- 前回 run：`a000145ae7d99ba10fa8fdef49d6350c4590404a23d8d6b52d7ec8167e1ab3e5`（EVP-474 許可による実施。証拠は `archive/<旧 run_id>/` に保全済み。本記録の条件3を参照）

## 実施前条件の確認結果（全6項目を確認のうえで実施）

### 条件1：承認対象ソースの SHA-256 一致 — PASS

| ファイル | 承認値（EVP-478） | 実測値 | 判定 |
|---|---|---|---|
| g03diff_gd2b_bii_run.py | `dc15f06104b9036f1c745bbeb347fbf43a179c1d9b19aaeabd0da2a39f71b9fd` | 同左 | 一致 |
| g03diff_gd2b_bii_rhs.py | `48db180129df9d04df558d5d96c5d7c44e7667b99b86dc740a443d5850771e1a` | 同左 | 一致 |

### 条件2：固定対象22点の再照合 — PASS

実行係の `FIXED_HASHES`（22点）を、ソースの AST 解析で抽出した登録値と各実ファイルの SHA-256 を独立に照合し、全点一致を確認した。

対象：実施仕様 v6、限定追補 EVP477、EVP-438 裁定記録、g03diff_gd2b_core.py、g03diff_gd2b_taylor.py、g03diff_gd2b_r4.py、g03diff_gd2b_r5.py、g03diff_gd2b_gate.py、g03diff_gd2b_gate2.py、g03diff_gd2b_run.py、g03diff_bii_audit.py、gate 結果・マニフェスト、gate2 結果・マニフェスト、監査結果・マニフェスト、ケース表 g03diff_gd2b_cases.json、g03diff_gd2b_ref.py、g03diff_gd2a_driver.py、g03diff_gd2b_r2.py、g03diff_gd2b_r3.py — 22点すべて一致（不一致・欠落なし）。

### 条件3：旧 prestart 証拠の保全と再照合 — PASS

- 保全先：`archive/a000145ae7d99ba10fa8fdef49d6350c4590404a23d8d6b52d7ec8167e1ab3e5/`
- 実施前に、保全ファイル4点の SHA-256 を改めて計算し、保全記録（`PRESERVATION_RECORD.md`、自体の SHA-256 `856b8aef14d3631c3dd48d6b12dfd18daef03035f1687786b3a84fd25b00056b`）の記載と照合した。

| 保全ファイル | サイズ | SHA-256（再計算値＝保全記録の記載） | 判定 |
|---|---|---|---|
| `g03diff_gd2b_bii_manifest.json` | 24,159 B | `a000145ae7d99ba10fa8fdef49d6350c4590404a23d8d6b52d7ec8167e1ab3e5` | 一致 |
| `g03diff_gd2b_bii_results.json` | 3,054 B | `539b4807e4489593d92fc4dc47338f09225c41719a7cac3d14ff28638f3d9d50` | 一致 |
| `G03_DIFF_GD2B_BII_RESULTS.md` | 204 B | `de4865a339c5c699df62815ac1a3c7748cc89fc78109681f954325296a73f78d` | 一致 |
| `G03_DIFF_GD2B_BII_PRESTART_RESULTS.md` | 7,497 B | `b0927207c1e34ea3e76663153b7565881a5ca00b8daaf8ce23057549e4537750` | 一致 |

- 再実施の完了後にも archive 内5ファイル（保全4点＋保全記録）を再照合し、すべて無変更であることを確認した。archive 側は一切変更していない。
- 上書きの扱い：実施前の時点で、出力先の3ファイル（`g03diff_gd2b_bii_manifest.json`、`g03diff_gd2b_bii_results.json`、`G03_DIFF_GD2B_BII_RESULTS.md`）は対象ディレクトリ直下に旧 run の証拠が同名で残っていた。再実施によりこれらは新 run の証拠で上書きされたが、旧証拠は上記のとおり archive に保全済みであることを確認した上で実施した。なお新しい結果 JSON は旧 run を `past_runs` に記録している（旧 run_id と段階状態 null を保持）。
- 実施前の時点で実行中の runner プロセスはなく、ユニット一時ファイル（`_bii_unit_*`）の残留もなかった（ロックファイルは前回 run の実行時アーティファクトのみ）。

### 条件4：実行子のリーフ性と親の単一スレッド方式の維持 — PASS

- 前回（EVP-474 実施前条件）で確認した依存関係に変化がないことを確認した。根拠：条件1・条件2により、実行係・専用 RHS・依存ソース全点（core／taylor／r2〜r5／gate／gate2／gd2b_run／ref／gd2a_driver）を含む固定対象が、前回確認時点の監査済みハッシュとバイト単位で一致している。
- ソース構造の再確認：`subprocess` の import は親側のユニット起動箇所（`_start_child()`）に限定され、実行子側（`_unit_*`）はプロセス生成経路を持たない（ソース内の CHILD SIDE（leaf）区画の明記どおり）。親の単一スレッド方式の記述・構造も維持されている。

### 条件5：正式実行の授権 JSON が存在しないこと — PASS（遵守）

- 実施前の時点で `g03diff_gd2b_bii_authorization.json` は存在せず、作成していない。再実施の完了後も存在しないことを確認した。実行は prestart のみに限定した。

### 条件6：異常・不一致・必須検査不合格時の停止 — 該当事象なし

- 実施前確認で不一致はなく、再実施中も異常は発生しなかった。結果 JSON の `anomalies` は空であり、ユニット4件すべてが終了コード 0・停止手続き未発動・期限超過なしで正常終了した。

## prestart 再実施結果の要約（新しい実行前マニフェスト JSON の prestart 記録より）

- 総合：`pass: true`、固定入力の問題 `fixed_input_problems: []`
- prestart レコード状態：COMPLETED（ユニット4件：convtest／anchor_a1／anchor_a2／kepler_anchor。すべて終了コード 0、全件「窓内確認済み」`confirmed_within_window`、停止未確認なし）

| 確認項目 | 結果 | 要点 |
|---|---|---|
| gate2 完了照合 | PASS（ok: true） | gate2 結果・マニフェストのハッシュ一致、全ゲート strict true、段階キー完全一致、F1 再評価の A1 束縛有効 |
| 変換同一性試験 | PASS | 全28成分が完全一致（exact_zero、最大絶対差 0.0） |
| RHS-1・2・5 アンカー（必須経路） | PASS（mandatory_ok: true、ok: true） | 最大偏差 rhs1 = 9.63e-18、rhs2 = 9.63e-18、rhs5 = 1.04e-10（いずれも閾値 3e-10 以下） |
| RHS-3・4 アンカー（A2 診断） | 記録済み | 偏差は rhs3／rhs4 とも delta_r = 9.68e-18 級（診断記録として保存） |
| 加速度の独立丸め照合 | PASS | 方法Aのビット完全一致（`ap_method_a_bit_exact: true`）。無次元丸め量は X = 2.84626313e-31、Y = −1.83341374e-29、Z = −5.86370525e-30（最大絶対値は Y 成分の 1.83341374e-29。EVP-476 で補足訂正された正しい最大値と一致） |
| Kepler アンカー（基準腕） | PASS（ok: true） | 解析 Kepler 解（dps 80）との偏差 base_r = 1.76e-15、base_u = 1.02e-15（閾値 3e-10 以下）。対象ケース B2-1e-09@I-S |
| 段階別費用見積もり | PASS（feasible: true） | BIi-S 約 362 s、BIi-M 約 1,585 s、BIi-L 約 967 s、合計 約 2,914 s（いずれも段階上限 10,800 s 以下） |
| 出所（provenance） | 記録済み | 初期状態の出所 `stage5_B_yearly.npz`（SHA-256 `823ffd12…`）、GM の出所 `asteroid_ic_j2000.npz`（SHA-256 `66ae50a6…`）をマニフェストへ固定 |

## 新マニフェストの必須記録事項6点の充足確認

| # | 必須記録事項 | 記録内容 | 判定 |
|---|---|---|---|
| 1 | 準拠仕様 v6＋限定追補 EVP477 | `specification`：「G03_DIFF_BII_FORMAL_SPEC_v6.md（EVP-438 ACCEPT_WITH_CONDITIONS）+ G03_DIFF_BII_FORMAL_SPEC_v6_ADDENDUM_EVP477.md（limited addendum, EVP/1-20261211-477: BIi-L A2 omitted by design）」。`authorization_scope` にも同旨を記録 | 充足 |
| 2 | 固定対象数22点 | `fixed_inputs` は22エントリ（条件2の対象と同一集合） | 充足 |
| 3 | 実行係ハッシュは承認値 | `sources_under_audit` の `g03diff_gd2b_bii_run.py` = `dc15f06104b9036f1c745bbeb347fbf43a179c1d9b19aaeabd0da2a39f71b9fd`（承認値と一致。専用 RHS も `48db1801…` で一致） | 充足 |
| 4 | A2 実施範囲（S・M で実施、L で省略） | `prestart.judgment_criteria.a2_settings.scope`：「BIi-S / BIi-M: A2 control routes (1) and (2) run; BIi-L: NOT_RUN_BY_DESIGN (limited addendum EVP-477)」。費用見積もり側でも BIi-S／BIi-M は `a2_status: RUN`、BIi-L は `NOT_RUN_BY_DESIGN` | 充足 |
| 5 | 新 run_id は新マニフェストの SHA-256 | 新マニフェストの SHA-256 = `7b073c7a9bbdeadd36f9d132ea0e6721005c63c0b3829028aace07eb3e52b80b` が run_id として結果 JSON・結果報告書に記録され、相互に一致 | 充足 |
| 6 | 正式段階の開始数は0段階 | 結果 JSON の `stages` は BIi-S／BIi-M／BIi-L すべて null、結果報告書も全段階「not started」 | 充足 |

## 生成された証拠ファイル

| ファイル | サイズ | SHA-256 |
|---|---|---|
| `lab/nbody/moon_decomp/g03diff_gd2b_bii_manifest.json`（実行前マニフェスト：全設定・同一性・provenance・prestart 全結果） | 25,501 B | `7b073c7a9bbdeadd36f9d132ea0e6721005c63c0b3829028aace07eb3e52b80b`（= 新 run_id） |
| `lab/nbody/moon_decomp/g03diff_gd2b_bii_results.json`（結果：prestart レコードとユニット監視記録、旧 run の past_runs 記録を含む） | 3,330 B | `95c058c76d7ece75482e0040d898d55dcbf1f9ccdaf56566df0b57a666d4408e` |
| `lab/nbody/moon_decomp/G03_DIFF_GD2B_BII_RESULTS.md`（報告書：段階はすべて未開始） | 204 B | `408aef417007ffa0b112ec0cc51d91ca1a93d1efed20be9eb3c05bc5ea583b8e` |

- 変換同一性試験結果・各アンカー結果・丸め照合・Kepler アンカー結果・費用見積もり・実行前条件（固定ファイル照合）の詳細は、すべて新しい実行前マニフェスト JSON の `prestart` 記録内に格納されている（個別ファイルとしては分離されていない）。
- ユニット一時ファイル（`_bii_unit_*`）は実行後に残っていない。

## 備考

- 正式時間積分（stage-s／stage-m／stage-l）は未許可のため実行していない。次段階は本再実施結果の審査提出と、E.L.I.S. による最終実行授権の裁定である。
- 旧証拠（archive 内）は変更していない。凍結ファイル・実施仕様 v6・限定追補・ソースは変更していない。作業台帳は編集していない。
