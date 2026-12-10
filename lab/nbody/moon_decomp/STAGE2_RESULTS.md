# 段階2（静的検算）実施結果 ― C22 再点検

- 実施: 2026-12-10、VM 内（.venv、Python 3.12.3 / numpy 2.5.5 /
  scipy 1.18.1 / numba 0.68.1）。Titan 不使用、製品コード・
  v1.0.0 無変更、push なし。
- 基準: 設計書 `C22_RECHECK_DESIGN_v2.md` §5、補遺
  `STAGE2_PREFLIGHT.md`（閾値・境界値・手順は実行前に固定し、
  結果を見てから動かしていない）。
- 正本データ: `stage2_results.json`（集約）、
  `stage2_part_analytic.json` / `stage2_part_fd.json` /
  `stage2_part_wiring.json` / `stage2_part_jit.json`（項目別）。
  実施スクリプト: `stage2_gradient.py`。

## 全体判定: FAIL（その他）― ただし欠陥の帰属は2項目とも UNVERIFIED

補遺 §6 の規則どおりの分類である。勾配・配線の欠陥を確定させる
項目（符号試験・解析勾配の通常点）は**全て合格**した。不合格の
2項目は、いずれも「規定した測定方法そのものの float64 ノイズ
フロア」に帰属する強い数量的証拠があり、実装の欠陥とは確定
しない（下記 §3・§4）。この帰属判断は当方の分析であり、測定
基準の再規定（絶対許容差への置換、ブロック水準での差分など）は
設計事項として E.L.I.S. の判断に上げる。段階3には進まない。

## 1. 項目別結果

| 項目 | 結果 | 実測値（最悪） | 基準 |
|---|---|---|---|
| (a) ポテンシャル直接比較 | **PASS** | SET_C22 4.2e-16 / SET_S22 1.2e-21 / SET_ZONAL 4.2e-16 / SET_B 1.1e-15（U_ref 正規化） | < 1e-12 |
| (b) 解析勾配（第三の経路） | **PASS** | 通常点の相対誤差: SET_C22 9.4e-16 / SET_S22 7.2e-16 / SET_ZONAL 7.3e-16 / SET_B 6.8e-16。極小点は全集合で 0 点 | < 1e-10 |
| (c) 特殊点の符号試験 | **PASS** | U22 の符号（λ=0 +、90 −、180 +）、a_λ（45° −、135° +）全て解析予測と一致 | 符号一致 |
| (d) 有限差分 | **判定不能**（§4） | 収束確認 6/87 点。ただし FD 勾配と実装の一致は全87点で ≤ 5.8e-10（基準 1e-8 以内） | 収束確認 + < 1e-8 |
| (e) 運動量・直接一致・ラッパー | **FAIL（帰属 UNVERIFIED、§3）** | 直接一致 1.2e-6〜2.8e-6、ε_P 6.3e-7〜1.4e-6、ラッパー 1.5e-8〜3.4e-8（いずれも相対） | < 1e-12 |
| (f) JIT／NumPy 等価性 | **PASS** | 主指標・副指標とも両行で差 **0.0**（ビット一致） | ε < 1e-12 |

導出の健全性確認（補遺 §1.3）: 手計算勾配と複素ステップ微分の
一致は全集合で ≤ 2.7e-15（基準 1e-12）。ただし初回実行では
当方の閉形式自体の誤り（(3,0)・(4,0) の r の冪）が §1.5 の
ポテンシャル直接比較で検出され、補遺の修正記録1として訂正の
うえ最初から再実行した。本書の数値は再実行のものである。
なお項別の切り分けでは、実装は scipy 独立ポテンシャルと
(3,0)・(4,0) でも相対 5e-16 級で一致しており、誤りは当方の
解析側だけにあったことが確定している。

## 2. 合格項目の意味

- (b) により、`harmonic_acceleration` の勾配は、C22 のみ／
  S22 のみ／帯状のみ／B 全集合の4通り全てで、独立に書き下した
  直交座標閉形式の勾配と丸め水準（1e-15 級）で一致した。
  M1 の合格範囲外だった「G-03 の係数集合そのもの」での勾配の
  正しさが、第三の経路で確定した。
- (f) により、生成系の JIT 経路（`_accelerations2_jit`）は
  NumPy 経路とビット一致した。G-03 が numpy 経路を使ったこと
  は、月場寄与については経路差を生まない。
- (a)(c) も含め、静的な係数・勾配・符号・経路のいずれにも、
  試験Bの永年ドリフト（相対 3e-7 級）を説明できる規模の
  誤りは見つからなかった。

## 3. 項目 (e) の帰属分析（UNVERIFIED）

不合格の内訳は全て「全加速度の差分」という規定の測定方法に
由来すると考えられる。数量的根拠:

- 信号の大きさ: Δa_E ≈ 5.6e-15 AU/day²（(2,2) 寄与）。一方、
  差し引かれる全加速度は地球 3.07e-4・月 2.62e-4 AU/day² で、
  信号はその約 1e-11。float64 の ulp は全加速度に対して
  約 6.8e-20 / 5.8e-20 AU/day²。
- 実測の直接一致の絶対差は 1.55e-20 AU/day² で、全加速度の
  **1 ulp 未満**である。規定の相対基準 1e-12（信号比）は絶対
  5.6e-27 の一致を要求し、規定の測定方法では原理的に到達
  できない（測定方法のフロアが基準より約6桁上）。
- 先行する M1 監査 E 項は同じ直接一致を絶対差 3.2e-21
  AU/day² で受領しており、本件の絶対差 1.55e-20 は同じ桁
  である（M1 は次数2全項の差分で信号が大きく、相対では
  本件より有利な条件だった）。
- ε_P とラッパー地球行の残差も同じ構造で、絶対量では
  ulp 水準に収まる。反作用の構成そのもの（同一の a_in を
  質量比で月へ返す）は段階0の RHS 捕捉と M1 E 項で確認済み
  であり、本項目の不合格をもって反作用の欠陥とは確定しない。

以上より (e) は「規定の相対基準に対する FAIL、欠陥の帰属は
UNVERIFIED（測定方法のノイズフロアが有力）」として記録する。
再測定の設計（月場ブロック水準での差分、絶対許容差による
基準など）は基準の新設にあたるため、現場では作らず
E.L.I.S. に上げる。

## 4. 項目 (d) の帰属分析（判定不能）

- 収束確認の基準（Richardson 推定列の単調減少 δ_3 < δ_2
  かつ δ_3 < 1e-9）は 6/87 点でしか満たされなかった。
  δ_3 自体は全点で ≤ 6.5e-10（中央値 2.4e-10）と小さく、
  δ が減少し続けるのではなく約 1e-10 の水準で plateau する
  ― FD 推定自体の丸めフロアに達した様相である（ポテンシャル
  の差分は h ≈ 1e-6·r の区間で相対 1e-10 級のノイズを持つ）。
- FD 勾配（採用値 R_4）と実装の一致そのものは、全87点で
  ≤ 5.8e-10 と基準 1e-8 の内側にある。設計書 §5.2 の扱い
  どおり、本項目は「有限差分の設定側の問題」として切り分け、
  勾配候補の欠陥とは確定させない。(b) の解析経路が独立に
  合格しているため、勾配の正しさ自体は (b) で確定している。

## 5. 証拠パッケージ（正本への参照と SHA-256）

313-R §4 の留保（段階0・1は報告ベースの受領だった）への対応
として、段階0・1・2の正本ファイルと実施スクリプト、対象
コードのハッシュをここに固定する。

段階0:
- `lab/nbody/moon_decomp/stage0_manifest.json`
  `0143a97be633d4ff18a7229ce60662673c9479b462e1c2634add3aee936b2ea3`
- `lab/nbody/moon_decomp/stage0_manifest.py`
  `fc65fcdce603dd8f8a6c3c7e6a02a247ed482b39010613636425946ff9f27444`

段階1:
- `lab/nbody/moon_decomp/stage1_results.json`
  `2acc9490d5e4b3bc2a5c1df7b2fc77a886c37a67d3b489fad05c9ab918180561`
- `lab/nbody/moon_decomp/stage1_conventions.py`
  `aacfd2f9ada535db07473e679a4af7b060d4a8ceb4c7cb23377e7e3e69c057ff`
- `lab/nbody/moon_decomp/C22_STAGE01_RESULTS.md`
  `41f2019556cf291c93b96aa949959bd44549f2f5b73092d4df1f74a7201109c6`

段階2:
- `lab/nbody/moon_decomp/STAGE2_PREFLIGHT.md`
  `48c07c623501df7e29dcbb5b02cc0d9ec0d81b0bd58ebc401f101ca79c80fbde`
- `lab/nbody/moon_decomp/stage2_gradient.py`
  `4ff4acd1ab3f61f7c1ef0c1124a1edbae4455a433769391e97078ad666899dbf`
- `lab/nbody/moon_decomp/stage2_results.json`
  `e82dd68845f0979da5b5eb70145ae2b9594ba845608b6fb34f6736e6a18f166f`
- `lab/nbody/moon_decomp/stage2_part_analytic.json`
  `59f9f343867e10c85b2c8cf742ca300e92df175fd39e27f53f6299aee3694532`
- `lab/nbody/moon_decomp/stage2_part_fd.json`
  `f6127b21fd9c85b4934b2f8bd0e3039a9b568e344fa409d04bafc6b49cfe978a`
- `lab/nbody/moon_decomp/stage2_part_wiring.json`
  `eb2a5c0017866d28fc702c5271b418144ab60d94d65f9ee9ff46cb3d86aa7688`
- `lab/nbody/moon_decomp/stage2_part_jit.json`
  `9b093b1d7fc9adcc71608068191958346d03590d6dbbda232cd9d524735e6fa2`

基準文書・対象コード:
- `lab/nbody/moon_decomp/C22_RECHECK_DESIGN_v2.md`
  `03d7d53d58d95643fc46f50163104e9e511ea6b8d5e459486dc0d426c94139f2`
- `notes/elis_verdict_313_c22_v2.md`
  `07fd404d22f36a0001c7c50ab4d875e617faafd04b9d645477a1a79f7c7a66bd`
- `src/meijutsu_engine/astronomy/ephemeris/dynamics2.py`
  `f6ad8155050cdbbab2eb5cce7e9bca3fb23bc8ab01264283b6663572f03c02b5`
- `lab/nbody/rhs_jit/rhs_jit.py`
  `892bd32dfb1865d59704c51c02298b8f52ca64eba1c26c1bfb825ee78266c6df`
- `lab/nbody/moon_decomp/g03_attitude_c22.py`
  `0c41a84bfa8c5814d02051e1bfe495ea32c71c8d19df3a5377e8fcfa45e91615`

## 6. 次工程への申し送り

- 段階3には進まない（全体判定が PASS でないため）。
- E.L.I.S. への提出物: 本書 + `stage2_results.json`。
  判断を仰ぐ点: (i) 項目 (e) の測定基準の再規定（絶対許容差
  または月場ブロック水準の差分への置換）の可否と形、
  (ii) 項目 (d) の収束確認の扱い（plateau を収束とみなす
  基準への置換、または FD 項目の位置づけ変更）、
  (iii) 両項目の再規定後に段階2を PASS として段階3へ進む
  手続きでよいか。
- CONDITION 4（R1 の仕事・エネルギー定義の補完）は段階4の
  前に別途行う（本段階の範囲外のまま）。
