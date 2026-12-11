# G03-DIFF GD-2b B-ii 正式時間積分 — 実行係・専用 RHS 作成記録

- 作成日時: 2026-12-11（JST）
- 根拠: 実施仕様 v6 `G03_DIFF_BII_FORMAL_SPEC_v6.md`（SHA-256
  `0281419ff02aa9bfc52048a076fb44e21f224338acea01f2a1d2f834b473d715`）、
  裁定 EVP/1-20261211-438（ACCEPT_WITH_CONDITIONS、
  `notes/elis_verdict_438_formal_spec_v6_accept.md`、SHA-256
  `8f61770af641275554ad74e5ac943b47def680de75b1b1ea50078e99ebc7a043`）
- 実施範囲: 仕様 §8 手順 (2) の**作成のみ**。prestart の実施・解析
  アンカーの実行・参照積分・正式時間積分は一切行っていない。静的
  確認は `py_compile` まで（両ファイルとも通過）。結果ファイル・
  実行前マニフェスト（`g03diff_gd2b_bii_results.json` /
  `g03diff_gd2b_bii_manifest.json`）は未生成であることを確認済み。
- push・提出は行っていない（提出は親ラインの作業）。

## 作成ファイル

| ファイル | サイズ (B) | SHA-256 |
|---|---|---|
| `g03diff_gd2b_bii_rhs.py` | 22,906 | `aaecb4e6eb851d6aae7580c3780902665681fee7dcc16c481b04c5b3aef5d7d8` |
| `g03diff_gd2b_bii_run.py` | 92,393 | `645beff153631e2ae3f932b9ebdf5c8e1de8c61443a1dedb3611fae855de8c1f` |
| 本記録 `G03_DIFF_GD2B_BII_CREATION_RECORD.md` | （自己参照のため省略） | （同左） |

副作用: `py_compile` により `__pycache__` に .pyc が生成された
（静的確認の範囲内）。既存ファイルの変更はなし（下記照合）。

## 仕様 v6 の各節との対応

| 仕様 | 実装 |
|---|---|
| §1.1 主方式 A1（正本係数＋longdouble、CanonicalStepper、M1・最大歩幅 0.25 day・AUGMENTED_LANDING_GRID） | 実行係 `_canonical_record`（gate2.run_canonical の構成を踏襲。係数は `g03diff_gd2b_r5.coef_canon_ld/mp` を輸入し無変更） |
| §1.2 専用 RHS 5 経路（強制項必須・float() 格下げ禁止） | RHS ファイル `make_rhs1_ld`（RHS-1）/`make_rhs2_ld`（RHS-2）/`make_rhs1_mp`（RHS-3）/`make_rhs2_mp`（RHS-4）/`make_rhs5_ld`（RHS-5）。全経路 a_p=None を例外で拒否。数式は core／r4／gate2／監査の実証済みミラーを精度ネイティブに踏襲 |
| §1.3 解析アンカー＋方式 A | 実行係の子ユニット `anchor_a1`/`anchor_a2` と親側 `run_anchor`（期待値は実行係側で独立構成しビット一致を照合。丸め前差は合否対象外の記録）。無次元化は S_δr／S_δu（差分・変分）と a／S_u（基準腕・確認項目1）、閾値 3e-10 |
| §1.4 参照エンジン（Taylor、dps 80/120・tol 1e-40/1e-50） | RHS ファイル `integrate_ref3_exact`／`integrate_variational_exact`（級数機構は taylor の `_var_coeffs` 等を mpf ネイティブ入口から使用。`integrate_variational` 本体は内部 float64 変換のため呼ばない） |
| §1.5 gate2 完了状態の照合 | 実行係 `check_gate2_completion`（ファイルハッシュ固定／全段階 gate_pass 厳密 true／F1 再評価記録 `f1_reevaluation_A1` と BI_S 記録のハッシュ束縛照合（EVP-414 方式、実データで一致を静的確認済み）／旧 gate 側 F1 記録の存在） |
| §1.7 正確変換（単一実装） | RHS ファイル `longdouble_to_mpf_exact`（float64 hi/lo 分解による厳密変換。int(longdouble) の正確性に依存しない）＋ `mpf_to_longdouble_rounded`（整数仮数の最近接偶数丸め）。A2 入力・参照入力・局所厳密伝播の全てがこの単一実装を経由 |
| §2 段階構成・ケース・標本 | 実行係 `CASES_OF_STAGE`（ケース表 group "B-ii" の case_id のみ。標本はケース表 k_max から t_k＝k・T/8） |
| §3.1 参照 (3)・自己差前提・識別床 | 子ユニット `ref3`（設定別に独立ユニット）＋親側の自己差照合（`reference_selfcheck` 流用）と識別床構成（D 正規化・両参照の自己差最大、10 倍超でのみ識別）・β 梯子の指数（識別可能な点が 2 未満なら NOT_ASSESSABLE） |
| §3.2 変分参照・D 量 | 子ユニット `refvar`（z(0)＝0）＋親側 `g03diff_gd2b_run.d_quantities` 流用 |
| §3.3 局所検証 | 子ユニット `local_trial`（CanonicalStepper の trial／first_accepted、h 梯子＋制御ステップ）と `local_exact`（Taylor 局所厳密伝播、(状態, h) ごとに独立ユニット）を親側で結合し L_b・R_b・handling・4 分類を記録。E_control 不一致の定義は下記フラグ参照 |
| §3.4 BIi-L・二腕対照 | 二腕対照は子ユニット `two_arm`（`exec_two_arm` の設定パラメータ化ミラー）。S/M は全 6 ケースで参照照合＋改善率を同表記録、連結制御は代表ケースのみ（`a1` ユニットの mode="link"）。L は M1/H1 自己収束＋対照の設定変更ばらつき幅 |
| §4.1 必須条件 | 実行係 `_mandatory_sm`（大域誤差・Δλ は `judge_global` 流用／復元照合は代表ケースのみ／局所不一致 0／応答規模整合／参照前提） |
| §4.2 BIi-L 完了形式 | `_stage_l_body` の completion_conditions（「参照精度に関して NOT_ASSESSABLE を明記した完了」。gate_pass は None とし PASS と呼ばない） |
| §4.3 記録量 | gate2 `_stepper_record` 形式（float64 描画＋全精度文字列、ステップ統計）を踏襲 |
| §5.1〜5.2 上限 | 定数化（単一 3,600 秒／参照 1,800 秒／段階 21,600 秒） |
| §5.3 プロセス管理（v5・v6 確定形＋438 条件） | 親は**単一スレッド**（subprocess の import は親側 `_start_child` 内に限定）。子は `start_new_session`（PGID＝子 PID）、開始直後に PR_SET_PDEATHSIG 設定＋親 PID 再確認、不一致なら即終了。子側コードパス（`_child_main` 以下）はプロセス生成 API を import も呼び出しもしない**リーフ**。親は `time.monotonic`（CLOCK_MONOTONIC、サスペンド除外）で監視し、有効期限＝各上限の最小値、期限−180 秒から SIGTERM→猶予 60 秒→SIGKILL、t_request／t_kill／t_confirmed を分離記録。未確認は STOP_UNCONFIRMED、親消失は次回起動時に PARENT_LOST として後処理。参照積分は積分ごとに独立ユニット |
| §5.4 費用見積もり | `estimate_costs`（gate2 BI_S 実測と監査プローブ B'／A' 実測からの周期数比例換算。全構成要素を対象とし、段階ごとに 10,800 秒以下を prestart 条件とする。換算根拠は basis に記録） |
| §6 停止条件 | ユニット失敗・期限超過で段階を FAILED／STOP_UNCONFIRMED として記録し後続を起動しない |
| §7 書き戻し禁止 | 実行係は gate／gate2／監査の結果・マニフェスト・ケース表を読み取りのみ |
| §8 手順 (3) prestart | `cmd_prestart`（固定ハッシュ照合・環境記録・§1.5 照合・§1.7 変換同一性試験（子ユニット `convtest`、旧 `mpf(float(x))` 経路の対照記録付き）・§1.3 アンカー・§5.4 見積もり・判定基準の確定値を実行前マニフェストへ固定。run_id＝マニフェストファイル自体の SHA-256） |
| §8 手順 (4) 授権 | `check_authorization`（`g03diff_gd2b_bii_authorization.json`、authorized 厳密 true・verdict・scope・manifest_sha256 の 4 項目照合。現時点で授権ファイルは存在せず、段階サブコマンドは fail-closed で拒否するのが正しい実装） |
| 434 申し送り（basis.d_hat 正本） | ケース表は `json.load(parse_float=Decimal)` で別途読み、d_hat は格納十進値を正本として再計算・正規化しない。μ・初期状態・β・g0 も Decimal 経由で構成し float64 を経由しない |
| R8／R10（gate2 先例） | 段階開始時に RUNNING を原子的に保存し後続段階の記録を無効化。段階開始ごとに固定ハッシュ・環境を再照合し run_id で束縛 |

## ソース監査への申し送り（判断を仰ぐ設計判断）

1. **局所検証の対象経路**: gate2 の先例に従い方式 (1) のみとした
   （§3.3 は経路を限定していない。結果記録に範囲を明記する）。
2. **BIi-L の A1 連鎖**: 周期ごとに実行単位を分け、longdouble 状態を
   正確に引き継ぐ（ステップ制御器は周期境界で再初期化される）。
   結果記録に chaining として明記する。
3. **二腕対照の設定パラメータ化**: `exec_two_arm` は設定 "M" 固定の
   ため、L の設定変更ばらつき幅用に設定引数化したミラーを子側に
   置いた（数式・制御は同一）。
4. **局所厳密伝播の設定**: dps 120・tol 1e-50（参照の最も厳しい
   照合設定）を用いる。§1.4 は局所伝播の設定を別途固定していない。
5. **E_control 不一致の操作定義**（§4.1-4）: 制御ステップについて
   「全ブロック E_b ≤ 1」と「全ブロック L_b ≤ 1」の真偽が食い違う
   場合を不一致とした。
6. **応答規模の整合の操作定義**（§4.1-5）: max|δr|／S_δr と
   max|δu|／S_δu がともに [1e-2, 1e2] に入ることを「桁の水準で
   整合」とした。
7. **§1.5 の旧 gate 側 F1 項目**: 旧 gate の `f1_reevaluation_M1`
   はハッシュ束縛形式より前の記録形式のため、その側は存在確認
   のみとした（gate2 側は束縛照合まで実施）。
8. **方式 A の独立構成経路**: 実行係側の期待値は dps 80 の積を
   40 桁描画して strtold で丸める経路、RHS 側は整数仮数丸めの
   経路とし、両者の一致をもって照合とする（独立性の担保）。

## 異常の同時記録

- **固定ハッシュの転記誤り（作成中に検出・修正済み）**: 初稿の
  `FIXED_HASHES` は、作成時点で接頭辞しか得ていなかった完全
  ハッシュを複数含み、実測値と後半が一致しなかった（仕様 v6・
  裁定 438・gate／監査系など）。作成完了前に全 13 件を実測値で
  書き直し、スクリプトで全件一致を再確認した。凍結ファイル側の
  変更ではない（下記照合のとおり全て作成前の記録と一致）。
- `/tmp/bii_pre_hashes.txt`（親セッションが作成前に取得した
  ハッシュ一覧）は本セッションの環境に存在しなかったため、照合は
  引き継ぎ記録に残るハッシュ値（接頭辞を含む）との直接照合で
  代替した。

## 凍結ファイル無変更の照合

作成前の記録（引き継ぎ）と作成後の実測が一致したファイル:
core `f758252a…`／taylor `ba3cc9a2…`／r4 `3ba35cbd…`／
r5 `00a291b9…`／gate `85dd274b…`／gate2 `a7615fd6…`／
run `e5767afd…`／bii_audit `20195e97…`／cases.json `52518838…`／
gate2 results `9c784fd4…`／gate2 manifest `56e22c01…`／
仕様 v6 `0281419f…`（いずれも完全ハッシュは実行係の
`FIXED_HASHES` に固定済み）。

## 次の段階（本作成の範囲外）

§8 手順に従い: 両ソースのソース監査 → prestart と実行前
マニフェストの固定 → prestart 結果の審査 → 正式時間積分の
最終授権（別途裁定）→ BIi-S → BIi-M → BIi-L。
