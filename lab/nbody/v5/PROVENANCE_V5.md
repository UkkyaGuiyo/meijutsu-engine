# PROVENANCE — v5 候補データセット（フェーズ4「製品として再判定」）

生成日: 2026-12-07。設計の正本: `notes/precision_plan_elis_2026-12-07.md`。
本記録は生成に使ったモデル構成・右辺の種別・初期条件と GM の出典・生成条件を残す。

## 候補データセット

| 変種 | ファイル | model_id | サイズ | SHA-256 |
|---|---|---|---|---|
| A (ast30) | `planets_v5ast30.zip` | `nbody-cheb/5.0a` | 35,007,316 B | `bb6993fb52f26f7686ba5a38f94db1980137393c575fbd0eb5002be24eb1620d` |
| B (ast64) | `planets_v5ast64.zip` | `nbody-cheb/5.0b` | 35,007,465 B | `a0ecb8d15e3285e8b579a1b5df40f733a0b5207a3cf77c186ac7e6a41cd51206` |

形式は v4 製品と同一: Chebyshev 係数（次数13、天体別区間長は meta 記載）、
範囲 JD 2378497.0〜2597649.0 TDB（1800〜2399年）、検証結果は各 ZIP の
meta.json に埋め込み済み。同梱: `LICENSE-DATA.txt`（生成係数データ CC BY 4.0）、
`SOURCES.md`。

## モデル構成（両変種共通）

- 基礎: 現行製品 v4 の 35 天体（主天体11＋小惑星24、`final_run.load_y0`）。
- KBO: 個別10天体＋残余リング36点（44 au）。フェーズ2 planet レーンの構成
  （`planet_kbo_ic.npz`＋`ring_state`）をそのまま使用。
- 太陽 J2 ＋ Lense–Thirring: 常時オン（セット採用、フェーズ2の結論）。
- 月の物理は v4 のまま: 地球・月の重力場（次数4、DE440 PA 強制姿勢）、
  地球潮汐 τ_E = 641.6 秒（LLR アンカー較正値）。τ_M は入れない（フェーズ2 M2 の結論）。
- 物理全体: 全ペア重力＋完全 EIH 1PN＋上記。

## 変種差分（小惑星）

- A (ast30): 24＋除外6（DE430/431 公表 GM）＝ 小惑星30、総計 **87 天体**。
- B (ast64): 24＋除外6＋感度上位34（`asteroid_ranking.json` の
  `selected_top64_additions` の選定どおり）＝ 小惑星64、総計 **121 天体**。
- 追加の各段で重心静止系へ再センタリング（従来の作法どおり）。

## 右辺（RHS）の種別

- **JIT 版**（Numba、`rhs_jit` の `rhs_b`、太陽 J2＋LT フラグ常時オン）。
- 生成前に独立経路照合を実施: `v5_verify_accel.py` が JIT 右辺と
  `dynamics2` 純 Python 経路の加速度を両変種で比較し、相対差 2.537e-18 で
  一致（`v5_verify_accel_results.json`）。本番生成はこの照合を通過した
  JIT 右辺のみを使用。

## 初期条件・GM の出典

- 主天体 IC: JPL DE440（`de440.bsp`）、元期 JD 2451545.0 TDB。
- 小惑星24＋除外6の J2000 状態: `lab/nbody/final/asteroid_ic.py` /
  `lab/nbody/precision/asteroid_ic_ext.py` で導出。
- 追加34の状態・GM: `lab/nbody/precision/asteroid_ranking.json` の天体別出典。
- KBO 10天体の J2000 状態: JPL HORIZONS（`planet_kbo_fetch.py`）。
- GM: NAIF `gm_de440.tpc`（主天体）、小惑星24は `inputs_v2/asteroids.json`、
  除外6は DE430/431 採用値、KBO は DE440 ヘッダ（header.440）と
  Pitjeva & Pitjev 2018（`planet_kbo_inputs.json`）、リング GM は DE440 ヘッダ。
- 外部入力はいずれも出典と利用条件を上記ファイルに記録済み。GPL コードは
  取り込んでいない。

## 生成条件

- 定式化: 地球‐月重心＋相対状態を積分変数とする相対座標定式化（v4 と同一）。
- 積分器: DOP853、条件A（rtol=3e-14 / atol=1e-15）。
- 実行: Modal（app `meijutsu-v5gen`、cpu=2・memory 8192）、順方向（2000→2399）
  と逆方向（2000→1800）を並列に連続積分。
- 再開回数: **全4本とも 0 回**（目標達成）。
- ステップ数と所要（Modal 実測）:
  - ast30: fwd 214,050 steps / 1,308 s、bwd 107,032 steps / 721 s
  - ast64: fwd 209,679 steps / 2,038 s、bwd 104,846 steps / 1,024 s
- 生成時統計: `validation_v5<variant>_partial_{fwd,bwd}.json`、
  係数化と検証の記録: `generation_v5<variant>.json`、
  `planets_v5<variant>.validation.json`。

## 検証

- 公開 API（`NBodyEphemerisProvider`）経由の全格子検証（対 DE440、地心黄経差）:
  惑星は日次 219,153 時刻、月は6時間格子 876,609 時刻。地球‐火星距離も併記。
  結果: `validation_product_v5.json`（v4 製品との3者比較）。
- INPOP 三者比較（変種 A）: INPOP21a TDB m1000_p1000 SPICE
  （IMCCE、ftp.imcce.fr から取得）を使用。結果: `inpop_compare.json`。
