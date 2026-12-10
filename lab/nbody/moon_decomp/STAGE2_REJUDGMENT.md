# 段階2 再判定記録 ― C22 再点検（EVP/1-20261210-316-R の手続きによる）

- 実施: 2026-12-10、VM 内（.venv、Python 3.12.3 / numpy 2.5.5 /
  scipy 1.18.1 / numba 0.68.1）。Titan 不使用、製品コード・
  v1.0.0 無変更、push なし。
- 依据: 裁定 EVP/1-20261210-316-R（正本
  `notes/elis_verdict_316_stage2_respec.md`）。測定基準改訂補遺
  `STAGE2_PREFLIGHT_ADDENDUM_316.md` を再検査の**実行前に**
  固定し（SHA-256
  `f6d2a4d1f62e80598d7afd7f25662d80d684c49ce264e68329558bf2c639f7cc`）、
  その定義どおりに項目 (e) を再検査した。閾値 1e-12 は維持し、
  結果を見てから基準は動かしていない。
- **旧結果の扱い**: 段階2の旧判定 FAIL は
  `stage2_results.json`（SHA-256
  `e82dd68845f0979da5b5eb70145ae2b9594ba845608b6fb34f6736e6a18f166f`、
  本再検査後も不変更であることを確認）と `STAGE2_RESULTS.md`
  にそのまま保存する。本書はそれを上書きしない、改訂版の
  検査記録である。
- 再検査の正本データ: `stage2_recheck_results.json`。
  実施スクリプト: `stage2_recheck_e.py`。

## 再判定: 段階2 PASS（新基準 PASS = (a) ∧ (b) ∧ (c) ∧ (e) ∧ (f)）

| 項目 | 判定 | 根拠 |
|---|---|---|
| (a) ポテンシャル | **PASS**（引き継ぎ） | 旧記録: 最悪 1.05e-15（SET_B、U_ref 正規化）< 1e-12。同一性確認済み（§1） |
| (b) 解析勾配 | **PASS**（引き継ぎ） | 旧記録: 4集合とも通常点の最悪 9.4e-16 級 < 1e-10、極小点 0 点。同一性確認済み（§1） |
| (c) 符号試験 | **PASS**（引き継ぎ） | 旧記録: 全指定点で解析予測と一致。同一性確認済み（§1） |
| (d) 有限差分 | **判定不能（非ゲート診断・未解決）** | 合否に含めない。§3 に明示記録 |
| (e) 力・反作用・ラッパー | **PASS**（ブロック水準で再検査） | 本再検査: A 3.6e-16 / B 7.4e-17 / C 0.0、いずれも < 1e-12（§2） |
| (f) JIT／NumPy 等価性 | **PASS**（引き継ぎ） | 旧記録: 主・副指標とも両行で差 0.0（ビット一致）。同一性確認済み（§1） |

## 1. 既存 PASS 項目の証拠同一性の確認（316-R 手続き3）

(a)(b)(c)(f) の引き継ぎに先立ち、対象コード・係数・入力・
CFG・格子・実行条件の同一性をハッシュとマニフェストで確認
した。**全て一致し、引き継ぎ可能と判定する。**

- ファイルハッシュ: `STAGE2_RESULTS.md` §5 に記録された
  17ファイル（dynamics2.py、rhs_jit.py、g03_attitude_c22.py、
  stage2_gradient.py、STAGE2_PREFLIGHT.md、設計書 v2、段階0・1
  の正本、段階2の part JSON 4件と集約 JSON 他）の現在の
  SHA-256 が記録値と**全て一致**。
- マニフェスト: `stage0_manifest.json` に記録された26ファイル
  （上記に加え dynamics.py、model.py、final_run.py、
  planet_physics.py、v5_system.py、moon_common.py、
  stage_b_common.py、入力 gravity.json / tides.json、
  GRGM900C 係数・潮汐ファイル、SPICE カーネル2件、de440.bsp、
  小惑星 IC 等）の現在の SHA-256 が記録値と**全て一致**。
- 実行環境: Python 3.12.3 / numpy 2.5.5 / scipy 1.18.1 /
  numba 0.68.1 が `stage2_results.json` の記録と一致。
- 係数・CFG・条件: 係数集合は stage0 マニフェストの生辞書から
  再構成し（(2,2) = [2.2381540911723932e-05,
  7.041382504599142e-11] を含む）、CFG は G-03 の CFG
  （moon_zonal_only=False、τ_E = 641.6 s、τ_M = 0、次数4、
  EIH 有効、tides 有効）で stage0 マニフェストの B 腕記録と
  一致。評価 JD・格子は補遺 §4・§2.5 の固定値どおり。
- 傍証: 本再検査で参考値として再計算した旧方式の全加速度
  A/B 差分（‖Δa_E‖・‖Δa_M‖、3評価 JD）が、旧記録
  `stage2_results.json` の wiring 項目の値と全桁一致した
  （例: 元期で 5.567508204008049e-15 / 4.52642293899133e-13）。
  測定条件が旧実施と同一であることの独立した裏付けとする。

## 2. 項目 (e) の再検査（ブロック水準、補遺 §1）

### 2.1 捕捉方法

lab プロセス内で `dynamics2.harmonic_acceleration` と
`dynamics2.moon_rotation_matrix` を記録プロキシに差し替え
（元の関数をそのまま呼び、戻り値は不変更）、
`accelerations2` の月場ブロックの実際の呼び出し（引数
r_bf・係数辞書 SET_B・戻り値 a_pa）と、その評価で使われた
姿勢行列 M（SPICE PA）を捕捉した。a_pa の (2,2) 成分は
捕捉した実引数に対して元の関数を (2,2) のみの部分辞書で
評価して得た（係数に対する線形性による成分分解）。

計測機構の健全性（いずれも記録であり、判定条件ではない）:

- プロキシ経由の `accelerations2` 出力は、プロキシなしの
  出力と3評価 JD 全てで**ビット一致**した（計測が組立を
  変えていない）。
- 捕捉した r_bf は、状態と捕捉した M から計算した M·r_in と
  全 JD で差 0.0。
- 成分分解の残差 ‖a_pa − (a_pa(帯状分) + a_pa,22)‖ は
  全 JD で ≤ 1.8e-30（ブロック出力 ‖a_pa‖ ~ 1.4e-14 に
  対して丸め水準）。
- BLOCKED 事由は発生しなかった（各評価で月場ブロックの
  呼び出しはちょうど1件、捕捉係数は SET_B と一致）。

### 2.2 結果（閾値はいずれも 1e-12）

評価 JD: {2451545.0, +27.55455 日, +365.25 日}、位置・速度は
元期状態に固定。正規化スケール: A_E,22^ref = 5.6077e-15、
A_rel,22^ref = 4.6152e-13（いずれも AU/day²）。

- **A. 直接一致**: ε_direct は JD ごとに
  3.5e-17 / 3.5e-17 / 3.6e-16、最大 **3.6e-16 < 1e-12**。
  捕捉した地球行の C22 寄与は、独立閉形式 g_22 から作る
  参照値と丸め水準で一致した。
- **B. 運動量保存**: ε_P,22 は JD ごとに
  7.4e-17 / 0.0 / 2.6e-17、最大 **7.4e-17 < 1e-12**。
- **C. ラッパー照合**: G-03 ラッパー内部で捕捉した寄与を
  ラッパーの線形変換で伝播した a_rel,22^wrap /
  a_com,22^wrap は、直接捕捉から作る参照値と3評価時刻
  全てで**差 0.0**（ビット一致、正規化誤差 0.0 < 1e-12）。

→ 項目 (e) は新基準で **PASS**。旧方式（全加速度の A/B 差分）
での FAIL の帰属については、316-R の UNRESOLVED のとおり
本記録でも確定させない。旧方式の差分値は参考値として
`stage2_recheck_results.json` に併記した（合否には不使用）。

## 3. 項目 (d) の明示記録（316-R §2）

- 有限差分は**非ゲート診断**であり、段階2の合否に含めない。
- Richardson 収束確認は**判定不能のまま未解決**である
  （収束確認 6/87 点、δ_3 は全点 ≤ 6.5e-10 で plateau。
  plateau を収束とは認定しない。6/87 を全点合格に
  読み替えない）。
- FD と実装の一致（全87点で ≤ 5.8e-10、基準 1e-8 以内）は
  補助的な整合性記録として保持するが、FD の収束を認定する
  ものではない。
- **段階3では、有限差分による検証が完了したかのように
  扱わない。** (d) の収束性は UNRESOLVED のまま残る。

## 4. 申し送り

- 本工程では段階3を開始していない。新基準で PASS が成立
  したため、316-R の条件4（新基準で PASS が成立するまで
  段階3を開始しない）は満たされた。段階3への進行は
  E.L.I.S. への提出・判断を経てからとする。
- CONDITION 4（R1 の仕事・エネルギー定義の補完）は
  段階4の開始前に別途行う（本再検査の範囲外）。
- E.L.I.S. への提出物: 本書 + `stage2_recheck_results.json`
  + `STAGE2_PREFLIGHT_ADDENDUM_316.md`。

## 5. 証拠パッケージ（本再検査の正本と SHA-256）

- `lab/nbody/moon_decomp/STAGE2_PREFLIGHT_ADDENDUM_316.md`
  `f6d2a4d1f62e80598d7afd7f25662d80d684c49ce264e68329558bf2c639f7cc`
- `lab/nbody/moon_decomp/stage2_recheck_e.py`
  `688d52835895f6d501c30466ee45715d2587f7b66b8a21e8297d69b0733234ae`
- `lab/nbody/moon_decomp/stage2_recheck_results.json`
  `94205f2ffa71e1da02b491da27d9d00337f42835849150c201642218d95b354c`
- 旧記録（保存を確認）: `stage2_results.json`
  `e82dd68845f0979da5b5eb70145ae2b9594ba845608b6fb34f6736e6a18f166f`、
  `STAGE2_PREFLIGHT.md`
  `48c07c623501df7e29dcbb5b02cc0d9ec0d81b0bd58ebc401f101ca79c80fbde`
- 対象コード: `src/meijutsu_engine/astronomy/ephemeris/dynamics2.py`
  `f6ad8155050cdbbab2eb5cce7e9bca3fb23bc8ab01264283b6663572f03c02b5`、
  `lab/nbody/moon_decomp/g03_attitude_c22.py`
  `0c41a84bfa8c5814d02051e1bfe495ea32c71c8d19df3a5377e8fcfa45e91615`
