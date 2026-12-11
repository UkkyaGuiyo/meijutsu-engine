# G03-DIFF GD-2b B-ii 限定補完実行係 — EVP-484 修正記録

- 対象：限定補完実行係 `g03diff_gd2b_bii_supplement.py` とそのマニフェスト管理のみ。
- 根拠：E.L.I.S. 限定ソース再監査 EVP/1-20261211-483-R（REVISE）の残存修正要求 F483-1〜F483-5。
- 実施日：2026-12-12。
- **補完積分は実行していない**（未授権のまま。`supplement/` 実行ディレクトリは存在しない。`run` は授権ファイル不在のため終了コード2で拒否されることを確認済み）。本記録の作業はソース修正・隔離環境の模擬／回帰試験・マニフェスト再確定のみ。
- 変更しなかったもの：承認済み正式実行係・専用 RHS・凍結ケース表・仕様 v6・限定追補 EVP477・誤差閾値・48ユニットの補完計画（`build_unit_plan()` の内容は無変更）・補完マニフェストの固定方式。
- EVP-483 で PASS とされた部分（F482-1 の確定マニフェスト方式、提出物同一性、固定入力22点、計画 48/48、費用見積もり約602秒の受理）はそのまま維持した。

## 本記録の位置づけ（再検証と2点の追加修正）

- 本ラウンドの開始時点で、F483-1〜F483-5 の修正の大半は既にソースに実装され、REVISION2 記録（`G03_DIFF_GD2B_BII_SUPPLEMENT_REVISION2_RESULTS.md`、2026-12-11 23:55 JST 作成）が 30/30 合格を主張していた。本記録はその主張を一次資料で再検証したものである。再検証では、裁定文の要求文を1件ずつ実際のソース・実際の親結果 JSON・実際のテスト実行と突き合わせた。
- 再検証の結果、残っていたのは次の2点のみであり、本ラウンドで追加修正した。
  - F483-3：`_recovery_block()` が起動拒否の判定に接続されていなかった（状態報告の生成のみで、拒否は `_cross_run_blockers` が別経路で行っていた）。裁定文は `_recovery_block()` 自体の接続を要求しているため、判定を同関数の返す復旧記録から取る形に改めた。
  - 費用見積もり：監視待ちと証拠保存を含む見積もりが、実施記録の文章にのみあり、`estimate_costs()` の返す値として別に記録されていなかった。裁定文の「実行前確認では、監視待ちと証拠保存を含む見積もりも別に記録すること」に従い、関数の返り値として追加した。
- それ以外の F483-1〜F483-5 の実装は、再検証で裁定文どおりであることを確認した（各節に確認方法を記す）。追加修正に伴いソースが変わったため、確定方式どおりマニフェストを再確定した（新しい supplement_run_id `85a24249…`）。前回の supplement_run_id `49aa352f…` は今回の版では無効であり、授権は新しい `85a24249…` に対して行われる必要がある。

## F483-1：確定マニフェストの環境と確定計画の利用

- 再検証：`verify_identity(finalized=man)` は、確定マニフェストが渡された場合にその `environment` 記録を直接照合する（`_environment_problems(parent_env, finalized_env)`）。新規生成した `build_manifest()` の環境はこの検査に使われない。`cmd_run` は `plan=man["execution_units"]` を `execute_plan()` へ渡し、実行ユニットを再生成しない。確定一覧と `build_unit_plan()` の完全一致検査は `verify_identity` 内に残っている。
- テスト23（確定マニフェストの環境だけが異なる場合の拒否）が合格することを再実行で確認した。
- 本ラウンドでの変更：なし（実装済みを確認）。

## F483-2：承認済み監視規則への復帰（重大）

- 再検証：`_run_unit_supp()` を承認済み `_run_unit()` と AST 抽出で比較した。存在しない関数 `_signal_group`／`_await_group_gone` への呼び出しは補完側・承認済み側のいずれにも存在しない。承認済み側が定義する `_group_live_members()`／`_proc_start_time()`／`_terminate_group()` のうち、補完監視ループが使うのは前2者（`_terminate_group()` はクロス run ゲートの回復処理が使う）である。
- 承認済み規則の一致を、次の行の両実装での存在で確認した。
  - 実効期限の一本化 `D_effective = min(t0 + cap_s, D_stage)`（補完側は同式を `eff_deadline` という変数名で持つ）。
  - 停止タイミング：SIGTERM は `D_effective − DELTA_MARGIN_S`（180 s）、SIGKILL は要求から `TERM_GRACE_S`（60 s）後、停止確認窓は実効期限そのものまで（`now >= D_effective` で監視ループを打ち切る分岐あり）。
  - 終了確認は保証 G2 の2要件（リーダーが回収されていること **かつ** プロセスグループの生存メンバーが存在しないことが観測できていること）。グループ観測不能は消滅として扱わない。
  - 停止確認時刻 `t_confirmed` は消滅観測時点で一度だけ取得し、期限判定と記録の双方に同じ値を使う。
  - 期限後に初めて終了を観測した場合は `deadline_exceeded` として UnitFail（正常完了にしない）。
- 承認済み `_run_unit()`（279行）と補完 `_run_unit_supp()`（271行）の正規化差分は、次に挙げる6点の差異に限定されることを確認した（差分の内訳は REVISION2 記録の表と同じ。差分行数は追加132行・削除96行だが、その大半は run_state への永続化と child_docs の添付・返却である）。
  1. 子ファイルの置き場所（ユニット証拠ディレクトリ内）。
  2. 子ファイルの扱い（成功・失敗の双方で削除しない。子の全出力文書を呼び出し側へ返す／失敗時は例外へ添付する）。
  3. 実行中記録の保存先（補完専用の `run_state.json`）。
  4. 起動前の停止確認不能チェック（自分の `run_state.json` の未解決 STOP_UNCONFIRMED で起動拒否。クロス run の確認は F483-3 のゲートが担う）。
  5. 子の起動（`_start_child_supp()` が承認済み `_start_child()` を鏡写しにする）。
  6. ユニット上限の渡し方（実行器は段階期限のみを渡し、ループが種別ごとに同じ値を選ぶ。ref3／refvar は REFERENCE_LIMIT_S 1,800 s、その他は SINGLE_RUN_LIMIT_S 3,600 s）。
- テスト24（個別期限前後の終了観測での既定の期限判定：模擬時計・模擬プロセス・模擬グループ観測の3経路）が合格することを再実行で確認した。
- 本ラウンドでの変更：なし（実装済みを確認）。

## F483-3：run をまたぐ復旧・起動禁止

- 再検証（実装済みの部分）：`_cross_run_blockers()` は `cmd_run` が共有排他ロック（承認済み `_acquire_lock()`）の取得後、子を起動する前に評価する。対象は既存のすべての補完 run と正式実行側の記録。STOP_UNCONFIRMED は解消確認（clear-stop）まで起動禁止。RUNNING のまま親消失はゲートが回復確認を行う（記録 PGID のグループを承認済み `_group_live_members()` で観測し、生存していれば承認済み `_terminate_group()`（PGID 再利用の同一性確認付き）で停止・確認する。確認できれば解消記録をその run の `run_state.json` と証拠マニフェストへ反映して起動を許可し、確認できなければ禁止する）。状態記録が破損・読取不能の場合は起動禁止。結果記録だけが RUNNING で `run_state.json` が無い場合も禁止する。正式実行側は、段階／事前記録が RUNNING・STOP_UNCONFIRMED・PARENT_LOST のまま、ユニットの停止確認が未完了、復旧記録が blocked、のいずれかでも起動禁止。正式結果が読めない場合も禁止する（親の証拠は読み取りのみで、書き換えない）。`clear-stop` も共有ロック下で実施し、解消後はその run の証拠マニフェストを再生成して解消記録を反映する。同一 run_id の再起動拒否は従来どおり維持。
- **本ラウンドの追加修正**：`_one_run_blockers()` が `run_state.json` と `results.json` を直接読み込んで判定しており、`_recovery_block()` は `cmd_status` からの状態報告の生成にしか使われていなかった。裁定文は「`_recovery_block()` は状態報告を生成するが、起動を拒否する判定には接続されていない」ことを問題としているため、`_one_run_blockers()` を改め、判定の入力を `_recovery_block(run_dir)` の返す復旧記録そのものから取る形にした。復旧記録の読み取りに失敗した（破損・読取不能）場合も起動を拒否する。判定の分岐内容（STOP_UNCONFIRMED／RUNNING の回復確認／正常終了・解消済みの許可／未知状態の拒否）は変更していない。`_recovery_block()` 自体の報告内容は変更していない。
- テスト25（別 run_id に未解決停止がある場合の起動拒否：禁止／解消後の許可／親消失 RUNNING の回復確認と解消記録／破損した状態記録での禁止／正式側の未解決停止記録での禁止、の5点）が合格することを再実行で確認した。破損記録の副次例は、追加修正により `_recovery_block()` の例外経路を通って拒否されることを確認した。

## F483-4：完了判定と報告書生成

- 再検証：
  - (A) `render_report()` は実際の `judge_global()` スキーマを使う（群 RMS 最大は `groups` の各 `max` から算出し、Δλ 最大は `dlambda_max_abs_err_arcsec` を使う。存在しない `global_rms_max`／`dlambda_max_arcsec` への参照はない）。親結果 JSON の実測でも、保存されている `judgment_vs_ref3` の項目は all_groups_pass、dlambda_max_abs_err_arcsec、dlambda_pass、dlambda_target_arcsec、groups、pass の6項目であり、要求する2項目は存在しないことを確認した。COMPLETED は `complete_run()` が比較ファイル・報告書・証拠マニフェストの生成がすべて成功した後に初めて記録する。生成に失敗した場合は INCOMPLETE として誤差を記録する。`execute_plan()` の成功時の状態は RECOMPUTED までである。
  - (B) `_validate_unit_payload()` とその後の証拠保存はユニットループの失敗捕捉範囲内にある。検証自体が例外を発生させた場合は、結果を RUNNING のまま残さず FAILED として記録・永続化する（ペイロードは再現文字列へ落として記録自体の書き込み可能性を保証する）。
  - (C) 再検算された既存必須判定の不合格は保存して停止する。ケースの参照が揃った時点（参照ゲート）で、親の保存済み方式 (1) A1 標本に対する `judge_global` の再検算を実施し、不合格なら後続ユニットを起動しない。再検算後にも各 S/M ケースの `judge_global` pass と参照自己検査 pass を必須判定として再確認し（`mandatory_recomputation` として記録）、不合格なら保存して停止する（COMPLETED に進めない）。親記録との単なる数値差は従来どおり失敗条件にしていない。新しい閾値は設定していない。
- テスト26（検証関数自身が例外を発生した場合の未完了証拠保存）、テスト27（実際の結果スキーマでの報告書生成）、テスト30（実際の運用経路の通し確認：授権確認→確定一覧での実行→`complete_run()` まで。途中の状態が RECOMPUTED であり、最終成果物が揃って初めて COMPLETED になること）が合格することを再実行で確認した。
- 本ラウンドでの変更：なし（実装済みを確認）。

## F483-5：比較精度・比較項目・Δλ

- 再検証：
  - (A) `_cmp_scalar()` の多倍長比較の作業精度は **200桁**（承認済み多倍長ヘルパー `_mp_matrix`／`_validate_ref_inputs` と同じ `workdps(200)` の水準）。親記録の多倍長文字列（125桁）との比較で、1+10⁻⁸⁰ と 1 の差が differs になることをテスト28で確認した。1+10⁻³⁰ と 1 は differs（テスト21）、None と False は not_comparable（テスト22）。
  - (B) 欠落していた比較項目が戻っている。S・M の **二腕対照改善倍率**（`error_ratio_vs_method1`）を親記録と比較する（二腕の success と judgment も併せて比較）。BIi-L の **D_21 最大値と201標本系列**（`D_r_series`／`D_u_series`）を親記録と比較する。親結果の実ファイルを実測し、BIi-L の D_21 に `D_r_series`／`D_u_series` がそれぞれ201点（float）の系列として保存されていることを確認したうえで、比較処理内の「親は最大値のみ保持」という誤った説明と absent_in_parent の当該項目は削除・訂正されている。系列の比較は float 配列の最大絶対差で行う。
  - (C) Δλ 系列の記録範囲。S・M：A2 の2経路（route1／route2）についても、保存済みの A2 状態標本から参照 (3) に対する Δλ 系列を生成・保存する（従来は方式 (1)・(2)・二腕のみ）。BIi-L：参照が存在しないため誤差は形成できないが、**各方式自身の Δλ 値**（方式 (1) M1／方式 (2) M1／方式 (1) H1／二腕 M／二腕 H）を標本時刻・単位・算出方式とともに保存し、参照値と誤差は null とする。比較記録には単位（arcsec）と判定への影響を明記した（S・M の系列は新規証拠であり判定を変えない。BIi-L の系列は判定を形成せず、参照精度は NOT_ASSESSABLE のまま）。
- テスト28（1e-80 の多倍長差が differs）、テスト29（L の D_21 系列と二腕改善倍率が比較記録に存在。誤った absent 主張の除去、L の Δλ 系列（参照 null）と A2 の Δλ 系列の記録を含む）が合格することを再実行で確認した。
- 本ラウンドでの変更：なし（実装済みを確認）。

## 費用見積もり（監視待ち・証拠保存を含む見積もりの追加）

受理済みの見積もり（単位計算時間ベース、合計 601.73 s：A 569.88／B 0.71／C 15.68／D 10.45／E 5.0 s）は変更しない。実行前確認では、これに次の2区分を分けて記録する（追加の費用測定用積分は行わない）。

- **監視待ち（ポーリング量子化）**：監視は 5 s 間隔のポーリングであり、正常終了時の監視経過時間は「子の実計算時間＋最大1間隔（5 s）」になる。C・D 群の見積もりは親の watch `t_confirmed_s`（量子化込みの実測）をそのまま使っているため監視待ちは内包済み。A・B・E 群は子の計測時間ベースなので、単位あたり最大 +5 s、43単位で最大 +215 s を上限幅として別記する（実測値ではなく上限の考え方）。異常停止時の停止確認窓（実効期限まで）は異常時の上限であり、通常の見積もりには含めない。
- **証拠保存**：証拠マニフェストは状態変化のたびに再生成される（ユニットごと1回＋最終書き込み、約49回）。1回あたりの再生成は run_dir 配下ファイルの SHA-256 再計算（保存標本と親規模の JSON で数十 MB 以下）と JSON の原子書き込みであり、1回あたり数秒以内に収まる。全体の上限として **60 s の計画上の許容量**を置く。これは実測値ではなく計画上の許容量であり、費用測定用の積分は行っていない。
- **本ラウンドの追加修正**：上記の2区分は従来、実施記録の文章にのみあり、`estimate_costs()` の返り値として別に記録されていなかった。裁定文の「実行前確認では、監視待ちと証拠保存を含む見積もりも別に記録すること」に従い、`estimate_costs()` が次の値を返すようにした。テスト11で算術関係と上限値を検査する。
  - `monitoring_wait_upper_bound_s`：215.0 s（43 A/B/E 単位 × 5 s ポーリング間隔。根拠文字列を併記）
  - `evidence_saving_planning_allowance_s`：60.0 s（計画上の許容量であり実測値ではない旨を根拠文字列に明記）
  - `total_including_monitoring_and_evidence_s`：**876.73 s**（601.73 + 215 + 60）。段階上限 21,600 s に対して約 4.06%。`total_including_monitoring_and_evidence_feasible_within_stage_limit` は True。
  - 単位計算のみの合計 `total_estimate_s` 601.73 s とその feasibility は従来どおり。

## 回帰試験（隔離環境のみ・実積分なし）：30/30 合格

従来系22件はすべて合格を維持した。F483 新規系8件（彼女の要求した8項目に対応する）もすべて合格した。全30件を本ラウンドで再実行し、合格を確認した（実行時間 約28秒）。

| # | 検査 | 結果 |
|---|---|---|
| 1 | no deletion calls in this runner | 合格 |
| 2 | unit plan shape (48 = 36+6+3+2+1) | 合格 |
| 3 | manifest is deterministic; parent authorization not reused | 合格 |
| 4 | parent identity (manifest / results / runner) | 合格 |
| 5 | static verification incl. F482-2 identity | 合格 |
| 6 | run refused without a supplement authorization | 合格 |
| 7 | isolated mock run completes end to end | 合格 |
| 8 | mock: wrong sample count stops the run | 合格 |
| 9 | mock: non-ok A1 status stops the run | 合格 |
| 10 | mock: non-finite samples stop the run | 合格 |
| 11 | cost estimate feasible for all groups（監視待ち +215 s・証拠保存 +60 s を含む合計 876.73 s の算術関係と上限値を検査する形に拡張） | 合格（total 601.7 s、含む合計 876.7 s） |
| 12 | F482-1: a correctly authorized finalized manifest is accepted | 合格 |
| 13 | F482-1: a manifest changed after authorization is rejected | 合格 |
| 14 | F482-1: supplement_run_id is the finalized file's SHA-256 | 合格 |
| 15 | F482-2: a changed approved-runner file is rejected | 合格 |
| 16 | F482-2: an environment mismatch is rejected | 合格 |
| 17 | F482-3: child files preserved on success and on failure | 合格 |
| 18 | F482-3/4: STOP_UNCONFIRMED blocks later starts until resolved | 合格 |
| 19 | F482-4: an UNKNOWN (None) sample count stops the run | 合格 |
| 20 | F482-4: a recomputation exception still leaves the incomplete evidence | 合格 |
| 21 | F482-5: a 1e-30 multiprecision difference is not exact | 合格 |
| 22 | F482-5: None (UNKNOWN) is not False | 合格 |
| 23 | F483-1: the FINALIZED manifest's environment record is verified directly（確定マニフェストの環境だけが異なる場合の拒否） | 合格（真正な記録では環境の問題 0 件、改変した記録では 2 件） |
| 24 | F483-2: the ported watchdog's deadline judgement (mock clock / process / group)（個別期限前後の終了観測での既定の期限判定） | 合格（停止余裕前に終了→正常完了／SIGTERM 後に終了を初観測→期限超過／SIGKILL 後もグループが消えない→確認窓の中で STOP_UNCONFIRMED として監視が終了し、後続起動が拒否される） |
| 25 | F483-3: the cross-run gate (other run_id, stale RUNNING recovery, corrupt record, formal side)（別 run_id に未解決停止がある場合の起動拒否） | 合格（未解決停止で禁止／解消後に許可／親消失 RUNNING の回復確認と解消記録／破損記録で禁止／正式側の未解決停止記録で禁止） |
| 26 | F483-4: a validation exception leaves a recorded incomplete run（検証関数自身が例外を発生した場合の未完了証拠保存） | 合格（status=FAILED、証拠マニフェストあり） |
| 27 | F483-4: the report renders from the real judge_global schema（実際の結果スキーマでの報告書生成） | 合格（KeyError なし） |
| 28 | F483-5: a 1e-80 multiprecision difference is differs at 200 digits（1e-80 の多倍長差が differs） | 合格（abs_diff_mp ≈ 1e-80） |
| 29 | F483-5: comparison coverage (two-arm improvement ratios, BIi-L D_21 series, delta-lambda series)（L の D_21 系列と二腕改善倍率が比較記録に存在） | 合格（二腕改善倍率の比較あり／L D_21 の比較あり／L D_21 系列の比較あり／誤った absent 主張なし／L の Δλ 系列（参照 null）あり／A2 の Δλ 系列あり） |
| 30 | F483-1/4: the full run path (authorize -> finalized plan -> artifacts -> COMPLETED)（実際の運用経路の通し確認） | 合格（再検算後の状態は RECOMPUTED、最終成果物が揃って初めて COMPLETED） |

## 修正後のファイル

| ファイル | サイズ | SHA-256 |
|---|---|---|
| `g03diff_gd2b_bii_supplement.py`（修正版補完実行係） | 200,221 B | `775fe5133dfec2c85656adde738f9c666807f537a117ec7faa56e6b90ba3b1b5` |
| `g03diff_gd2b_bii_supplement_manifest.json`（確定マニフェスト） | 28,599 B | `85a242491f0ca3eb9ddb503de16b217325d475b55e76ec0a02d66de6caf7c7a7`（＝新しい supplement_run_id） |
| `g03diff_gd2b_bii_supplement_manifest_draft.json`（案） | 28,599 B | `85a242491f0ca3eb9ddb503de16b217325d475b55e76ec0a02d66de6caf7c7a7`（確定版と同一バイト） |

補完実行係のソース変更に伴い `supplement_runner_sha256` が変わったため、確定方式どおり再確定した（`plan`→`finalize`）。再確定は決定的であること（再実行で同一ハッシュになること）を確認した。前回の supplement_run_id `49aa352f…` は今回の版では無効であり、授権は新しい `85a24249…` に対して行われる必要がある。マニフェストの固定方式自体は変更していない。確定後の `verify` は PASS（確定マニフェストの環境記録を含む全照合）。

## 正式証拠と承認済みファイルの無変更確認

2026-12-12 の本修正の前後で実測し、いずれも承認値と一致したままであることを確認した。

| ファイル | SHA-256 | 判定 |
|---|---|---|
| 正式実行係 `g03diff_gd2b_bii_run.py` | `dc15f06104b9036f1c745bbeb347fbf43a179c1d9b19aaeabd0da2a39f71b9fd` | 承認値と一致・無変更 |
| 専用 RHS `g03diff_gd2b_bii_rhs.py` | `48db180129df9d04df558d5d96c5d7c44e7667b99b86dc740a443d5850771e1a` | 承認値と一致・無変更 |
| 凍結ケース表 `g03diff_gd2b_cases.json` | `52518838bae67e8bf1a764a02558d5086a9086cb8d401cffff7f541748b80af6` | 無変更 |
| 仕様 v6 `G03_DIFF_BII_FORMAL_SPEC_v6.md` | `0281419ff02aa9bfc52048a076fb44e21f224338acea01f2a1d2f834b473d715` | 無変更 |
| 限定追補 EVP477 | `52c9b04c195987f76b453030d080c4d46fb2b359a91f30cfb4290530a7c115b6` | 無変更 |
| 親マニフェスト | `7b073c7a9bbdeadd36f9d132ea0e6721005c63c0b3829028aace07eb3e52b80b`（＝親 run_id） | 無変更 |
| 親結果 JSON | `111be69802941e2a6296fb5e3aab52e0168558dbe747f08623d786b7b0f61e10` | 無変更 |
| 親授権 JSON | `5d049512c5279119613185bacfbf66cd9cee4cf8dca589c674255763902a9638` | 無変更 |

## 現在の状態

- 補完実行係の F483-1〜F483-5 の修正は完了し、確定マニフェスト（supplement_run_id `85a24249…`）が保存された。回帰試験は 30/30 合格。
- 補完積分は **NOT_AUTHORIZED** のまま（授権 JSON は存在しない。`run` は終了コード2で拒否される）。
- 次の手順は彼女の指定どおり：限定ソース監査への再提出（EVP-484）→ 実行前確認・限定授権 → 限定補完実行 → 統合結果監査・完全閉鎖。
