# G03-DIFF GD-2b B-ii 限定補完実行係 作成記録（EVP-481）

- 対象裁定：EVP/1-20261211-481-R（TYPE: CONDITION_REVIEW_AND_COMPLETION_PLAN、VERDICT: ACCEPT_WITH_CONDITIONS）
- 授権範囲：限定補完実行係の作成・補完マニフェスト設計・隔離環境での模擬・回帰試験は AUTHORIZED。**限定補完積分そのものは未授権（NOT_AUTHORIZED）であり、本記録の作業では1ユニットも実行していない。**
- 作成日：2026-12-11

## 1. 成果物

| ファイル | サイズ | SHA-256 |
|---|---|---|
| `g03diff_gd2b_bii_supplement.py`（新規・限定補完実行係） | 75,185 B | `3af2ffed93e9868f30b1d060eab1ab839c6309c0a6aa22c725b9f8339da4daa8` |
| `g03diff_gd2b_bii_supplement_manifest_draft.json`（補完マニフェスト案） | 27,931 B | `e028d399e95399b6569acaaf670e08117d17119c24345eabbf39c382e0b1b5f2` |

マニフェスト案の `authorization.status` は **NOT_AUTHORIZED** を明記し、元の正式実行の授権（EVP-479）を流用しない旨を記録した。案の canonical bytes の SHA-256（= ファイルの SHA-256）は `e028d399…` で、これは案段階の値である。正式な supplement_run_id は、別途の限定授権を受けた最終マニフェストの canonical bytes の SHA-256 として実行時に割り当てられる（マニフェスト内に割り当て規則を明記）。

無変更の確認（作成前後で実測）：
- 承認済み実行係 `g03diff_gd2b_bii_run.py`：`dc15f06104b9036f1c745bbeb347fbf43a179c1d9b19aaeabd0da2a39f71b9fd`（承認値と一致）
- 凍結ケース表 `g03diff_gd2b_cases.json`：`52518838bae67e8bf1a764a02558d5086a9086cb8d401cffff7f541748b80af6`（固定値と一致）
- 親 run の結果 `g03diff_gd2b_bii_results.json`：`111be69802941e2a6296fb5e3aab52e0168558dbe747f08623d786b7b0f61e10`（= parent_results_sha256）
- 親 run のマニフェスト：SHA-256 `7b073c7a…`（= parent_run_id）

## 2. 実装の概要

### 2.1 再利用（承認済み実行係は無変更・import で再利用）
- 子ユニットの入口：承認済み実行係の `_child_main` が実行する `_unit_a1` / `_unit_a2` / `_unit_ref3` / `_unit_refvar` / `_unit_two_arm` をそのまま使う。
- 監視機構：承認済み実行係の `_run_unit`（§5.3 ウォッチドッグ）を再利用する。呼び出しは必ず `res=None, stage=None, prec=None` とし、親 run の結果・マニフェストファイルへは一切書き込まない。上限は承認済みモジュールの定数を直接参照（単一実行 3,600 s／参照実行 1,800 s／段階 21,600 s、CLOCK_MONOTONIC）。
- 固定入力照合：`verify_fixed_hashes()`（22点）をそのまま使う。
- 多倍長ヘルパー：`_mp_arr` / `_mp_matrix` / `_mp_delta_self` / `_mp_dmax` / `_mp_d_nonlinear` / `_identification_mp` / `_validate_ref_inputs` を再利用し、参照自己差・識別床・D_nonlinear の再検算を親 run と同一のコードで形成する。
- 判定・D 量：`g03diff_gd2b_run.judge_global` / `d_quantities`、`g03diff_gd2b_core.group_rms_errors`、`g03diff_gd2b_gate.reference_checks_pass` を再利用する。

補完実行係が追加するのは、補完ユニットの選択（48件の計画）、証拠の保存、§4.3 の再検算、親記録との比較、同一性管理のみである。

### 2.2 補完ユニット48件の登録内容（マニフェスト案の execution_units）
| 群 | 件数 | 内容 | 上限 |
|---|---|---|---|
| A | 36 | S・M 6ケース ×（参照(3)・変分参照）× 3設定（主設定 dps80・tol 1e-40／桁数確認 dps120・1e-40／設定確認 dps120・1e-50）。全標本を多倍長文字列のまま保存 | 1,800 s |
| B | 6 | S・M 6ケースの二腕対照。base・delta を含む状態標本を保存 | 3,600 s |
| C | 3 | BIi-L の A1：方式(1) M1・方式(2) M1・方式(1) H1（コード上の設定表記 "M"/"H"）。各201点・25周期の連続積分（`_unit_a1` の単一連続 integrate の形そのまま。周期ごとの再起動なし）。`_unit_a1` の返す記録全体（状態標本・ステップ統計・RHS 評価回数・費用）を保存 | 3,600 s |
| D | 2 | BIi-L の二腕対照 M1・H1。状態標本を保存 | 3,600 s |
| E | 1 | F480-1 連結制御。EVP-481 §3.1 の指定を逐語で登録：`{"purpose": "F480-1 missing linked-control comparison", "kind": "a1", "args": {"case_id": "B2-1e-09@I-M", "setting": "M", "mode": "link", "routes": [1]}, "expected_periods": 5, "expected_samples": 41, "cap_s": 3600}`。凍結ケース表は変更しない | 3,600 s |

E ユニットの引数受理の静的確認：承認済み実行係の `_unit_a1` は `case_id` / `setting`（既定 'M'）/ `mode`（既定 'block'）/ `routes` を読み、routes がちょうど1件であることを要求する ― E の指定はこれを満たす。さらに承認済み実行係自身が `_case_sm` で連結制御ケースに `mode: "link"` を指定して `_unit_a1` を呼んでおり（B2-1e-09@I-S の linked_A1 がその実績）、'link' は承認済み経路の受理済みモードである。ケース表では B2-1e-09@I-M は 5周期・41標本で、`linked_control_cases` に含まれていない（F480-1 の前提そのもの）ことも確認した。

### 2.3 再検算（仕様 v6 §4.3）
- S・M：補完で再取得した参照標本（多倍長文字列）から、参照自己差4検査・識別床・D_nonlinear（多倍長）を再検算し、識別判定（D > 10F、多倍長）も行う。親 run に保存済みの A1・A2 標本を用い（A1・A2 自体の再積分はしない）、方式(1) の大域判定（judge_global）を再形成する。
- 群指標は群 RMS に加え、Frobenius ノルムと最大絶対誤差を**別項目**として保存し、正規化尺度（a／S_u／S_delta_r／S_delta_u）と集約範囲（全標本時刻 × 群の3成分、正規化後）を明記する。
- 方式(2) の参照誤差は2つを区別して記録する：有限応答参照に対する差（物理的な非線形残差 D_nonlinear を構造的に含み、積分器誤差ではない）と、変分参照に対する数値誤差（D_var の経路）。混同しない旨を各記録に注記する。
- A2 は対照記録として再検算するが、新しい必須合否条件にはしない（mandatory_gate は null を明記）。
- BIi-L：C ユニットの保存標本から自己収束差（M1 vs H1）と D_21（201標本系列を含む）を再検算し、D ユニットの保存標本から二腕対照の設定変更スプレッドを再検算する。ステップ統計は C ユニットの記録全体を保存することで充足する。BIi-L の参照精度は NOT_ASSESSABLE のまま変えない。

### 2.4 親記録との比較（EVP-481 §6）
`comparison_with_original.json` に、参照自己差・識別床・D_nonlinear・D_var・D_21・大域群 RMS・Δλ・二腕対照の改善倍率・BIi-L の自己収束差と D_21 系列を、量ごとに（元の値／補完の値／差分／単位／影響）記録する。**完全一致を失敗条件とする新しい科学的閾値は設定しない。** 補完実測値は補完実行で測った値として提示し、元の実行時に取得した値とは提示しない（provenance を比較ファイル冒頭に明記）。

### 2.5 同一性管理と保存規則
- 補完マニフェストには parent_run_id（`7b073c7a…`）、parent_results_sha256（`111be698…`）、supplement_runner_sha256、fixed_inputs（既存22点）、execution_units（48件）、environment（承認済み実行係の `capture_environment()`）、purpose、authorization を記録する。
- 保存先は `supplement/<supplement_run_id>/` とし、manifest.json / authorization.json / results.json / evidence_manifest.json / comparison_with_original.json / report.md / units/ を置く。units/<unit_id>/ には args.json・output.json（ユニットの payload を逐語保存）・watch.json・log.txt を保持する。**正常終了時にも生の数値出力を保存し、削除処理は補完実行係のどこにも入れていない**（回帰試験でソースを検査）。集約結果から元の数値へ遡れる。
- 実行は最初のユニットの失敗で停止し、証拠を保存したまま記録する（親 run の停止規律と同じ。一致するまで再試行しない）。
- 授権ガード：`run` コマンドは補完専用の授権ファイル（`g03diff_gd2b_bii_supplement_authorization.json`、scope の完全一致・マニフェストのハッシュ一致・裁定ファイルのハッシュ照合を要求）が無い限り拒否する。親 run の授権 JSON は参照しない。

## 3. 隔離検証・回帰試験の結果

実施方法：補完実行係の `verify`（静的検証）と `selftest`（回帰試験10件、隔離した一時ディレクトリでの模擬実行を含む）を実行した。模擬実行は合成 payload を返す模擬エグゼキュータによる機械系の通し確認であり、**積分は一切実行していない**（子プロセスも起動していない）。親 run の証拠ファイルは読み取りのみ。

| 試験 | 結果 | 内容 |
|---|---|---|
| plan_integrity | PASS | 48ユニット（A36 B6 C3 D2 E1）、上限は A=1,800 s・他=3,600 s、全ユニット JSON 化可能 |
| e_unit_verbatim | PASS | E ユニットが EVP-481 §3.1 の指定と逐語で一致 |
| unit_a1_static_acceptance | PASS | §2.2 の静的確認（引数の読み取り・単一 route 要求・'link' の実績・ケース表の前提） |
| case_table_counts | PASS | 標本数 S=9・M=41・L=201 が全計画ケースで一致 |
| fixed_inputs_and_parent_identity | PASS | 補完実行係を経由して固定入力22点が全件照合一致。親の結果・マニフェストのハッシュが授権値と一致 |
| group_metrics_known_answer | PASS | 同一配列で全指標が厳密に0、既知オフセットで Frobenius／最大絶対誤差／RMS の既知答えと一致 |
| manifest_determinism | PASS | マニフェスト生成が易変項目（created_at・pid・単調時計プローブ）を除きバイト単位で決定的 |
| authorization_guard_refuses | PASS | 授権ファイルが無い現状では `run` が拒否し、1ユニットも実行されない（終了コード2で実地確認） |
| no_deletion_in_supplement | PASS | 補完実行係のソースに削除呼び出しが存在しない |
| mock_end_to_end | PASS | 隔離モック実行が完了：48ユニットの証拠ディレクトリ（各 args/output/watch/log）、保存レイアウト全ファイル、比較エントリ174件、保存ファイル198件、削除なし。合成参照に対する再検算の自己検査も全ケース PASS |

試験の過程で見つけて直した試験側の問題（実装の欠陥ではない）：
- 既知答え試験で、O(0.1) の float64 標本に ~1e-10 級のオフセットを加える形ではオフセット自体が float64 の丸めで失われるため、ゼロ基線に対するオフセット形成に改めた。
- 削除トークン検査が検査文字列自身に一致する自己参照を起こしたため、トークンを実行時に組み立てる形に改めた。

## 4. 未実施事項

- **限定補完積分（48ユニットの実計算）は未実施** ― EVP-481 で未授権のため。実施には別途の限定授権（EVP-481 §9 手順3：実行前確認・限定授権）が必要である。
- 補完マニフェストは案の段階である。supplement_run_id は授権を受けた最終マニフェストに対して実行時に割り当てられる。
- 次の手順（EVP-481 §9 手順2）：本実行係・補完マニフェスト案・出力形式・本回帰試験記録を限定ソース監査へ提出する。
