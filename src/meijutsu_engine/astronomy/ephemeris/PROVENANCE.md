# データ来歴マニフェスト (nbody-cheb/4.0)

監査 #21 の条件（入力データの来歴確定）に基づく記録。v2 では
第2段・最終段で追加した入力（`lab/nbody/inputs_v2/`、収集記録の
正本は同ディレクトリの `DATA_NOTES.md`）まで系譜を完成させた。
v3 では入力データは一切変更しておらず、生成側の積分変数
（地球‐月相対座標版の定式化）だけを変更した。v4 でも入力
データは一切変更しておらず、生成積分の許容誤差を条件A
（rtol=3e-14 / atol=1e-15）に締め、月を収録した。
本書は「何を・どこから・どの条件で使ったか」の事実記録である。

## 1. 生成物

| 項目 | 値 |
|---|---|
| ファイル | `data/planets_v4.zip` |
| サイズ | 35,009,018 バイト（約 35.0 MB、v0.45.1 再生成値。下記の再梱包記録を参照） |
| SHA-256 | `940217a4615af55dcd4a0802fd4a3ccaed8fc1e5adeab145f4ff1f8b170541cc`（v0.45.1 再生成値） |
| 生成スクリプト | `lab/nbody/v4/v4_run.py`（積分+検証+サンプル収集。Modal アプリ `meijutsu-gen` で順逆並行実行し、生成物は Volume `meijutsu-gen-out` 経由で回収）+ `lab/nbody/v4/build_product_v4.py`（係数化）。定式化の変換は `lab/nbody/moon_diag/exp1_relative.py`（実験1 で検証済みの実装をそのまま使用）。生成条件は条件A（DOP853、rtol=3e-14 / atol=1e-15、再開 0 回） |
| モデル | `nbody-cheb/4.0`（仕様: `MODEL_SPEC.md`） |
| 内容 | 1800〜2399 年の太陽・水星・金星・地球・月・火星系重心・木星系重心・土星系重心・天王星系重心・海王星系重心・冥王星系重心の位置ベクトル Chebyshev 係数（自前積分の産物）。月は条件Aで 600 年ゲートに合格したため v4 から含める（実験5・実験6） |
| 生成記録 | `lab/nbody/v4/generation_v4.json`、検証は `lab/nbody/v4/validation_v4.json`（積分）と `lab/nbody/v4/validation_product_v4.json`（製品係数の直接評価）、生成環境の突き合わせは `lab/nbody/v4/crosscheck_modal.json`、総括は `lab/nbody/v4/REPORT_V4.md` |
| 配布形態 | GitHub Releases に asset として配布。経緯は次のとおり（時系列）。(1) v0.45.0 の Release を作成した時点（2026-12-07、対象コミット `85825304e24445b88c7ce8ed891d21b4360510e8`、URL: https://github.com/UkkyaGuiyo/meijutsu-engine/releases/tag/v0.45.0 ）では、リポジトリ自体が private だったため一般取得は不可だった。(2) その後、所有者（カケル氏）の決定によりリポジトリを public 化済みであり、**現在は一般利用可能**である。(3) v0.45.1 では下記の再梱包記録のとおり meta.json へ検証サマリを埋め込んだ再生成 ZIP を配布する（Releases v0.45.1 に添付）。データセットのライセンスは CC BY 4.0（ZIP 同梱の `LICENSE-DATA.txt`、クレジット例の版表記は v0.45.0）、来歴は ZIP 同梱の `SOURCES.md` にも転記 |

旧版 `planets_v3.zip`（nbody-cheb/3.0、25,969,952 バイト、
SHA-256 `a8658a3e17824b51f7a264df731fab43e00feb0686a2be6f3875638f007346d5`、
生成は `lab/nbody/v3/v3_run.py` + `build_product_v3.py`、
GitHub Releases v0.44.0 の asset として配布済み）は旧版の
生成物として保持するが、プロバイダは v4 を参照する。
（サイズ・SHA-256 は下記 v0.45.1 再梱包後の値。）

**配布用再梱包の記録（2026-12-07）**: v0.44.0 の公開にあたり、
生成物そのままの係数ペイロード（`meta.json` と全 20 件の
`.npy`、生成時点の SHA-256
`81858feb38177a2b6a5dce13bc798e6c2dc4021ee5d693a2fbef84c10e5dc1d2`、
25,965,595 バイト）に `LICENSE-DATA.txt` と `SOURCES.md` を
追加して ZIP を作り直した。全ペイロードがバイト単位で同一で
あることを照合済み。再梱包後に製品検証
（`lab/nbody/v3/validate_product_v3.py`）を再実行し、全天体の
製品最大値が再梱包前の記録と完全一致・全天体 1 秒角以下を
確認済み。旧版 `planets_v3.zip` の項に記したサイズ・SHA-256 は
再梱包後の配布物の値である。

**再梱包の記録（v0.45.1、2026-12-07）**: 監査 #24 フォロー
アップで発見された誤差予算の配布時欠落（C-3 FAIL）への是正
として、検証サマリ（天体ごとの DE440 最大黄経差）を両データ
セットの `meta.json` に `validation_max_abs_dlon_arcsec` として
埋め込み、ZIP を再生成した（彼女の推奨方式3）。実施は
`lab/nbody/v4/embed_validation_v0451.py`、記録は
`lab/nbody/v4/embed_validation_v0451.json`。係数ペイロード
（`.npy` は v3 が 20 件・v4 が 22 件）と同梱物
（`LICENSE-DATA.txt`・`SOURCES.md`）はバイト単位で同一である
ことを再生成前後のハッシュ比較で確認済みであり、変更は
`meta.json` への項目追加のみ。再生成後の値は、v4 が
35,009,018 バイト／SHA-256
`940217a4615af55dcd4a0802fd4a3ccaed8fc1e5adeab145f4ff1f8b170541cc`、
v3 が 25,969,952 バイト／SHA-256
`a8658a3e17824b51f7a264df731fab43e00feb0686a2be6f3875638f007346d5`。
再生成前の配布値（v4: 35,008,874 バイト／
`a7bc8fd11fdc8b5cd85fcc92cc983e15481fec0394718b180a775dd732403bb4`、
v3: 25,969,806 バイト／
`431de43713a5ac5fa9995c86b3848954dec45733e7148e0e54ed385ab75a5f92`）
は Releases v0.45.0／v0.44.0 に添付された実績値として履歴に
残る。モデル ID は係数が不変のため `nbody-cheb/4.0`／
`nbody-cheb/3.0` のまま据え置く。

旧版 `planets_v2.zip`（nbody-cheb/2.0、25,965,680 バイト、
SHA-256 `beac30963a1f11e9c39b84a69984d67bfa23426ad00ac517151aaaf968e55ba7`、
生成は `lab/nbody/final/final_run.py` + `build_product.py`）と
`planets_v1.zip`（nbody-cheb/1.0、26,066,754 バイト、
SHA-256 `086eeef6b9d1412c0270a26ffbbcd9315e55f1270a90fa2bfe1221488936ad11`）
は旧版の生成物として保持するが、プロバイダは v4 を参照する。

**出荷対応記録（監査 #23）**: 最終出荷監査 #23 の対象コミットと
生成物の対応をここに固定する（対象は v2）。

| 項目 | 値 |
|---|---|
| 対象コミット | `d369a6d420e47041497a9e5e479a2a3a9b85dd79`（パッケージ 0.43.0 時点） |
| データファイル | `data/planets_v2.zip` |
| サイズ | 25,965,680 バイト |
| SHA-256 | `beac30963a1f11e9c39b84a69984d67bfa23426ad00ac517151aaaf968e55ba7` |

クリーン環境試験（新しい venv へのビルド・インストール + 本
ファイルの配置）でも、実物から再計算した SHA-256 が上記の生成
記録と一致することを確認済み（監査 #23 対応作業、0.43.1）。

## 2. 入力データ

### 2.1 初期条件: JPL DE440 SPICE カーネル

| 項目 | 値 |
|---|---|
| ファイル名 | `de440.bsp` |
| サイズ | 119,799,808 バイト |
| SHA-256 | `a4ce9bf9b3282becc9f4b2ac3cebe03a2ae7599981aabd7265fd8482fff7c4b5` |
| 配布元 | NASA/JPL Solar System Dynamics（`https://ssd.jpl.nasa.gov/ftp/eph/planets/bsp/de440.bsp`） |
| 出典論文 | Park, Folkner, Williams & Boggs 2021, AJ 161:105, doi:10.3847/1538-3881/abd414 |
| 用途 | 主天体の元期 JD 2451545.0 TDB 初期状態、小惑星導出時の元期（JD 2461200.5）における主天体・太陽の状態取得、および 600 年検証のオラクル。**係数データの流用は無い**（時間発展は全て自前積分） |
| 権利 | 米国政府（NASA/JPL）の著作物 |
| 保管場所 | `lab/nbody/ephemeris_cache/de440.bsp`（検証用に保持。製品には同梱しない） |

### 2.2 主天体 GM: NAIF PCK `gm_de440.tpc`

| 項目 | 値 |
|---|---|
| ファイル名 | `gm_de440.tpc` |
| サイズ | 12,406 バイト |
| SHA-256 | `924ddf4fb9ead9fe8a1aa55780bcabde40b09d00065d58226e24b68d8092f140` |
| 内容 | gm_Horizons.pck（2022-11-28 版）のうち GMs for 1..10, 199, 299, 301, 399 を DE440 の値（DE-440 NAVIO "ASTRO-VALUES" 由来）に差し替えたもの。提供: Jon Giorgini, SSD/JPL（2022-11-28/30）、整形: BVS/NAIF（2022-12-14）。最新版の取得先はファイルヘッダ記載の `https://ssd.jpl.nasa.gov/ftp/xfr/gm_Horizons.pck` |
| 用途 | 積分に使う主天体 11 天体の GM（km³/s²）。全値は `model.py` の `GM_KM3_S2` に転記 |

使用した GM（km³/s²）:

| ID | 天体 | GM |
|---:|---|---:|
| 10 | 太陽 | 1.3271244004127942e11 |
| 199 | 水星 | 2.2031868551400003e04 |
| 299 | 金星 | 3.2485859200000000e05 |
| 399 | 地球 | 3.9860043550702266e05 |
| 301 | 月 | 4.9028001184575496e03 |
| 4 | 火星系重心 | 4.2828375815756102e04 |
| 5 | 木星系重心 | 1.2671276409999998e08 |
| 6 | 土星系重心 | 3.7940584841799997e07 |
| 7 | 天王星系重心 | 5.7945563999999985e06 |
| 8 | 海王星系重心 | 6.8365271005803989e06 |
| 9 | 冥王星系重心 | 9.7550000000000000e02 |

### 2.3 小惑星の軌道要素と GM（`lab/nbody/inputs_v2/asteroids.json`）

収集日: 2026-12-07 JST（取得は UTC 2026-12-06）。対象 30 天体の
うち GM のある 24 天体を採用（§2.5 の導出経路で J2000 初期状態化）。

- **軌道要素**（全 30 天体）: 接触要素 a, e, i, Ω, ω, M（+ σ）。
  元期 JD 2461200.5 TDB、太陽中心・黄道 J2000。
  出所: NASA/JPL Small-Body Database API
  （`https://ssd-api.jpl.nasa.gov/sbdb.api?sstr=<番号> <名前>&phys-par=1&full-prec=1`）。
  権利: 米国政府（NASA/JPL）の著作物＝パブリックドメイン、製品可。
  生応答 JSON 30 件の SHA-256 は `DATA_NOTES.md` §1 に記録。
- **GM**（24 天体、出典内訳）:
  - SBDB phys_par の GM（現代的・σ付き）: 5 天体
    （1 Ceres 62.6284±0.0009、Dawn / Nature 2016／2 Pallas
    13.63±0.18、Vernazza et al. 2021／4 Vesta
    17.2882844±0.0000030、Park et al. 2025／16 Psyche 1.601±0.017、
    Farnocchia et al. 2024／107 Camilla 0.7475±0.0022、
    Pajuelo et al. 2018）。
  - JPL SB441-N16（DE441 摂動天体質量）: 11 天体
    （3, 7, 10, 15, 31, 52, 65, 87, 88, 511, 704）。
    転記元は既存キャッシュ `gm_de440.tpc`（実体 gm_Horizons.pck、
    SHA-256 は §2.2 と同一ファイル）。米国政府著作物＝製品可。
  - Baer & Chesley 2017（AJ 154:76）Table 1 加重平均: 8 天体
    （6 Hebe, 8 Flora, 9 Metis, 11 Parthenope, 20 Massalia,
    29 Amphitrite, 324 Bamberga, 532 Herculina）。機械可読表を
    IOP から取得し Average 行を使用（太陽質量×GM☉(DE440) で換算）。
    論文自体は AAS 著作権だが、使用・再配布するのは質量という
    事実データと出典引用のみで、論文本文は含まない。
    生ファイル SHA-256: `9fe366b4f1e97983a9f8357ac07b4ff830840273be86833b1d56e32405d50196`。
  - 値の食い違いの記録: 107 Camilla は SB441-N16 の 1.4437 に対し
    採用値（Pajuelo et al. 2018、三重系の軌道解）0.7475 と約 1.9 倍
    異なる。新しい直接測定を採用した（`asteroids.json` の
    `gm_note` に明記）。
- **UNRESOLVED（GM=null のため不採用）**: 5 Astraea, 12 Victoria,
  13 Egeria, 14 Irene, 45 Eugenia, 48 Doris の 6 天体。SBDB
  phys_par に GM が無く、SB441-N16 非収録、Baer & Chesley 2017 の
  対象外であり、検証済みの密度・質量を取得できなかったため、
  密度仮定からの GM 推算は行っていない。

### 2.4 地球・月の重力場係数（`lab/nbody/inputs_v2/gravity.json`）

- 地球: EGM96 ファイルセット（360×360）から次数 4 まで。
  取得元は NASA GMAT リポジトリ
  （`https://raw.githubusercontent.com/nasa/GMAT/main/application/data/gravity/earth/EGM96.cof`）。
  GMAT リポジトリは **Apache-2.0**（リポジトリ直下 `License.txt` を
  実物確認）。原モデル EGM96 は米国政府（NGA/NASA）モデル。
  実装では IERS Conventions 2010 (TN36) Table 6.2 の推奨セット
  （C20/C30/C40/C22/S22 と永年変化率、公表された規約値）を優先し、
  IERS が値を持たない係数を EGM96 で補う。
- 月: GRGM900C（GRAIL）。同 GMAT リポジトリの `grgm900c.cof`
  （Apache-2.0、原モデルは NASA/GSFC の米国政府著作物）。
  付随 `grgm900c.tide`（月の k2 = 0.024116）も同出所。
- 正規化規約: GMAT `.cof` の値は完全正規化係数であり、非正規化への
  換算は IERS TN36 式 (6.3) の Nnm で行った（`gravity.json` に併記）。
- 生ファイル SHA-256（抜粋）: EGM96.cof
  `4735c9301e20ee8db09b6d0882a24671b327cd35ec5740ea497c8eeb43a39807`／
  grgm900c.cof `f80c5a30f8aa0c67bcefb6a8de5e1ee7332d2f69c362423025d3`／
  GMAT License.txt `b9ea20f6e648554b46334d2322b9c237657febc746d862f52e47ea1bfacb87be`／
  IERS TN36 ch.6 PDF `1a476aaa06175e8445aa8eee2344d97b12a6c8821960ed15f467e061ac1da241`。
  全量は `DATA_NOTES.md` §2。

### 2.5 小惑星 J2000 初期状態の導出系譜

`lab/nbody/final/asteroid_ic.py` による（報告書:
`notes/elis_audit_22_final_report.md` §2）:

1. §2.3 の接線要素（元期 JD 2461200.5）からケプラー方程式を解いて
   太陽中心・黄道 J2000 の状態ベクトルを導出（μ = 太陽 GM + 小惑星
   GM）。導出状態から軌道要素を復元し、a が入力と相対 1e-9 以内で
   一致することを確認済み。
2. 黄道→赤道回転（ε_A(J2000)）+ DE440 の太陽 SSB 状態で重心系へ。
3. 主天体（DE440 から元期状態を取得）と一緒に `dynamics2.py` の
   物理で元期→J2000.0 を逆伝播（DOP853、rtol=1e-13、単一連続積分）。
4. 誤差評価: 要素 σ の一次伝播で元期位置不確かさ最大 205 km
   （20 Massalia）。逆伝播の往復閉合誤差は最大 0.0004 km。
   逆伝播後の主天体と DE440 J2000 状態の差は最大 77.8 km で、
   これを導出状態の実務的な不確かさの併記指標とする。
   導出結果は `lab/nbody/final/asteroid_ic_j2000.npz` と
   `asteroid_ic_report.json` に保存。

### 2.6 潮汐・Love 数（`lab/nbody/inputs_v2/tides.json`）

- 地球の固体潮汐 k2 = 0.29525: IERS Conventions 2010 (TN36)
  Table 6.3 公称値（公開技術文書）。h2/l2 は変位用で不使用。
- 散逸パラメータ τ_E = 641.6 秒: **公表定数ではなくプロジェクト
  由来の較正値**。アンカーは月の平均黄経の潮汐加速度
  ṅ = −25.82 ± 0.13 "/cy²（Williams, Turyshev & Boggs 2014、
  LLR 43 年・DE430 解）。較正手順と実測は第2段報告書 §5。
- τ_E の性質と適用条件（監査 #23 で明記）: τ_E は**モデル固有の
  有効較正パラメータであり、地球の普遍的物理定数ではない**。
  適用条件は ― 次数 2 の固体潮汐、k2 = 0.29525（上記 IERS 公称値）、
  周波数に依存しない定時間遅れ、海洋潮汐なし、月の潮汐遅れ
  τ_M = 0 ― であり、条件が変われば較正値も変わる。
- τ_E の不確かさ参考値（監査 #23 で追記）: アンカー不確かさの
  伝播として、ṅ_tidal の τ_E への線形性（較正手順の前提）から
  σ_τ ≈ τ_E × σ_ṅ / |ṅ| = 641.6 × 0.13 / 25.82 ≈ **3.23 秒**。
  これはアンカー由来の感度換算による参考値であり、モデル全体の
  統計的不確かさではない。
- 月の k2 = 0.024116: GMAT `grgm900c.tide`（GRGM900C と対の値、
  Apache-2.0）。公表範囲 0.0227±0.0025（Williams et al. 2004）〜
  0.026±0.003（Konopliv et al. 2001）の内側。
- **UNRESOLVED**: 地球潮汐の時間遅れの公表値（単一定数として。
  JPL の DE 解は帯域別 3 個の遅れを解く方式で数値は独立定数として
  公表されていない）、月の潮汐時間遅れ τ_M および核・マントル境界
  散逸パラメータの公表値（τ_M = 0 として実装）、地球の海洋潮汐
  単独の Love 数/Q の一次公表値（固体潮 + ṅ アンカー較正で代替）。

### 2.7 SSAPy-Data（LLNL）の GRGM1200A ― 権利確認済み・不採用の記録

- 実物確認: リポジトリ `LLNL/SSAPy-Data` の `LICENSE` は MIT
  License。`sources.json` の `ssapy_grail_grgm1200a` 項目は出典を
  NASA PDS（GRAIL-L-LGRS-5-RDR-V1.0, GGGRX_1200A_SHA.TAB）とし、
  権利欄は "U.S. Government work (NASA); no copyright restrictions"。
  同リポジトリは権利不明ファイルには "not recorded; confirm before
  redistributing" と明記しており、権利欄が機能していることも確認。
- 判定: 製品利用可（権利上）。ただし v2 では係数を**採用していない**
  （88 MB の .tab は未ダウンロード。月の重力場は GRGM900C で足りる
  と判断）。採用する場合は SSAPy-Data 経由ではなく NASA PDS から
  直接取得し、その時点で PDS ラベルを再確認すること。
  生ファイル SHA-256 は `DATA_NOTES.md` §2 に記録。

## 3. 依存ライブラリとライセンス確認結果

生成・検証に使ったライブラリ（バージョンは生成環境 `.venv` の実測）:

| ライブラリ | バージョン | 用途 | ライセンス |
|---|---|---|---|
| scipy | 1.18.1 | DOP853 積分器（生成時のみ） | BSD-3-Clause（パッケージメタデータの License 表記と classifier で確認） |
| numpy | 2.5.5 | 数値計算・Chebyshev fit（生成・検証時のみ） | License-Expression: BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0（本体は BSD-3-Clause、同梱コンポーネントを含む複合表記をメタデータで確認） |
| jplephem | 2.24 | DE440 カーネルの読み出し（生成・検証時のみ） | MIT（パッケージメタデータで確認） |

- 実行時プロバイダ（`provider.py` / `datafile.py`）は Python 標準
  ライブラリのみに依存し、上記ライブラリを一切使わない。
- pyswisseph（Swiss Ephemeris、AGPL-3.0 / Professional のデュアル
  ライセンス）は本パイプラインでは**不使用**。
- skyfield（MIT）は本パイプラインでは不使用（他のモジュールの
  テスト専用オラクルとしてのみ存在）。
- GPL コードの製品への複写は行っていない（運動方程式は公表された
  式に基づく自前実装）。

## 4. 系譜の要約

DE440 由来の初期条件（主天体は J2000 の 1 時点、小惑星は SBDB
接線要素 + DE440 の元期状態から導出）と公表 GM・重力場係数・
潮汐パラメータを使い、独自の運動方程式（EIH 1PN + 重力場 +
潮汐、`dynamics2.py`）と DOP853 積分（条件A: rtol=3e-14 /
atol=1e-15、再開なし連続積分）で生成した天体暦。v3 では積分
変数として地球‐月重心 + 相対状態を使う相対座標版の定式化を
採用した（力モデルと入力は v2 と同一。変換の実装は実験1 で
検証済みの `lab/nbody/moon_diag/exp1_relative.py`）。v4 の
生成積分は Modal で実行し、ローカル独立実行との突き合わせで
移植の忠実さを確認した（`lab/nbody/v4/crosscheck_modal.json`）。
IMCCE 係数（VSOP87・ELP・TOP2013）は不使用。入力データの権利
は上記のとおり個別に確認済みである。ライセンスはコード MIT・
係数データ CC BY 4.0 で確定済み（v0.44.0）。

## 5. nbody-cheb/6.0（Ver1、2026-12-09）の追記

現行既定データセットは nbody-cheb/6.0（`planets_v6.zip`）。
v4 からの変更点:

- 基礎構成を変種Cへ拡張（81 天体）: 小惑星 24 天体に加え、
  個別 KBO 10 天体（元期状態は JPL Horizons 由来、逆伝播で
  取得）と黄道面リング 36 点（44 au、0.03 M_earth、公表値
  固定）、太陽 J2（1.0e-7）と太陽 Lense–Thirring を追加。
  主天体・小惑星の初期状態と GM は v4 と同一（DE440 由来）。
- 係数化を作り直した: 次数 13 のまま区間を短縮（水星 2 日・
  金星 8 日・地球 8 日・月 4 日・火星 16 日、他は v4 と同じ）。
  標本は積分の密出力から直接採取し、当てはめに使わない検査点
  （高速 5 天体には追加の 16 点/区間）で補間誤差を実測した。
- 生成は TITANG14 (CPU) で実施。同一コードの 4 日間スモークを
  VM と Titan で独立実行し、標本値の完全一致で移植を確認した。
- 詳細な生成記録は `lab/nbody/v6/PROVENANCE_V6.md`、数値の正本は
  `lab/nbody/v6/generation_v6.json` と
  `lab/nbody/v6/validation_product_v6.json`。
