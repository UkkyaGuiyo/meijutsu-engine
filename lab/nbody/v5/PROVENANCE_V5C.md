# PROVENANCE — v5 変種 C（フェーズ4 フォローアップ「ハイブリッド変種 C」）

生成日: 2026-12-07。設計の正本: `notes/precision_plan_elis_2026-12-07.md`。
判定の報告書: `REPORT_V5C.md`。数値の正本: `validation_product_v5c.json`
（製品検証）、`validation_v5ast24c.json`（生成時統計）。

## 候補データセット

| 変種 | ファイル | model_id | サイズ | SHA-256 |
|---|---|---|---|---|
| C (ast24c) | `planets_v5ast24c.zip` | `nbody-cheb/5.0c` | 35,007,909 B | `8e65cac1b563d04c9fb6e83067d166ec8616b107c731cedd921802c554ed329a` |

形式は v4 製品・変種 A/B と同一: Chebyshev 係数（次数13、天体別区間長は
meta 記載）、範囲 JD 2378497.0〜2597649.0 TDB（1800〜2399年）、検証結果は
ZIP の meta.json に埋め込み済み。同梱: `LICENSE-DATA.txt`（生成係数
データ CC BY 4.0）、`SOURCES.md`。

## モデル構成

- 基礎: 現行製品 v4 の 35 天体（主天体11＋小惑星24、`final_run.load_y0`）。
  **小惑星はこの24のみで、変種 A の除外6・変種 B の感度上位34は
  どちらも追加しない**（変種 C の定義）。
- KBO: 個別10天体＋残余リング36点（44 au）。変種 A/B と同一の構成・
  同一の入力（`planet_kbo_ic.npz`＋`ring_state`）。リングの内側質量は
  本変種の系の合計（35＋KBO10 時点）を使う（A/B と同じ作法）。
- 太陽 J2 ＋ Lense–Thirring: 常時オン（A/B と同一）。
- 月の物理は v4 のまま: 地球・月の重力場（次数4、DE440 PA 強制姿勢）、
  地球潮汐 τ_E = 641.6 秒。τ_M は入れない。
- 物理全体: 全ペア重力＋完全 EIH 1PN＋上記。総計 **81 天体**。

## 右辺（RHS）の種別

- **JIT 版**（Numba、`rhs_jit` の `rhs_b`、太陽 J2＋LT フラグ常時オン）。
- 生成前に独立経路照合を実施: `v5c_verify_accel.py` が JIT 右辺と
  `dynamics2` 純 Python 経路（`v5_verify_accel.ref_rhs_b`）の加速度を
  比較し、相対差 1.902e-18 で一致（`v5c_verify_accel_results.json`）。
  A/B の照合（2.537e-18）と同水準。本番生成はこの照合を通過した
  JIT 右辺のみを使用。

## 初期条件・GM の出典

- 主天体 IC: JPL DE440（`de440.bsp`）、元期 JD 2451545.0 TDB。
- 小惑星24の J2000 状態: `lab/nbody/final/asteroid_ic.py` で導出。
- KBO 10天体の J2000 状態: JPL HORIZONS（`planet_kbo_fetch.py`）。
- GM: NAIF `gm_de440.tpc`（主天体）、小惑星24は `inputs_v2/asteroids.json`、
  KBO は DE440 ヘッダ（header.440）と Pitjeva & Pitjev 2018
  （`planet_kbo_inputs.json`）、リング GM は DE440 ヘッダ。
- 外部入力はいずれも出典と利用条件を上記ファイルに記録済み。GPL コードは
  取り込んでいない。

## 生成条件

- 定式化: 地球‐月重心＋相対状態を積分変数とする相対座標定式化（v4・
  A/B と同一）。
- 積分器: DOP853、条件A（rtol=3e-14 / atol=1e-15）。
- 実行: Modal（app `meijutsu-v5gen`、cpu=2・memory 8192）、順方向
  （2000→2399）と逆方向（2000→1800）を並列に連続積分。
- 再開回数: **順逆とも 0 回**（目標達成）。
- ステップ数と所要（Modal 実測）:
  - ast24c: fwd 215,008 steps / 1,225 s、bwd 107,511 steps / 704 s
  - ニュートンエネルギーの相対ドリフト（診断値）: fwd 1.13e-09、
    bwd 5.28e-10
- 生成時統計: `validation_v5ast24c_partial_{fwd,bwd}.json`、
  係数化と検証の記録: `generation_v5ast24c.json`、
  `planets_v5ast24c.validation.json`。

## 検証

- 公開 API（`NBodyEphemerisProvider`）経由の全格子検証（対 DE440、
  地心黄経差）: 惑星は日次 219,153 時刻、月は6時間格子 876,609 時刻。
  地球‐火星距離も併記。結果: `validation_product_v5c.json`
  （v4 製品・変種 A との3者比較。同ファイルで再測した v4・A の値は
  `validation_product_v5.json` の正本と全項目一致することを確認済み）。
- INPOP 三者比較は変種 C では未実施（A で実施済み。本フォローアップの
  判定軸は A との差分の切り分けであり、製品検証で足りるため）。
