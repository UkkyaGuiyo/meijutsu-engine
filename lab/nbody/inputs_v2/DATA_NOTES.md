# inputs_v2 — データ来歴・権利記録

自作天文暦（N体積分方式）の改良用入力データの収集記録。
収集日: **2026-12-07 JST（取得は UTC 2026-12-06）**。製品コード（`src/`）は変更していない。
成果物: `asteroids.json` / `gravity.json` / `tides.json` / 本ファイル（いずれも `lab/nbody/inputs_v2/`）。
生ファイル置き場: `lab/nbody/ephemeris_cache/inputs_v2/`（`sbdb/` `gmat/` `iers/` `literature/` `ssapy/`）。

権利表記の凡例: **製品可** = 商用利用・再配布可能な根拠を実物で確認したもの。
**検証専用** = 検証・照合には使えるが製品同梱の根拠が無いもの。**UNRESOLVED** = 確認できなかったもの（推測で埋めていない）。

---

## 1. 小惑星の軌道要素と GM → `asteroids.json`（30天体）

### 軌道要素（全30天体で取得成功）
- 何を: 接触軌道要素 a, e, i, Ω, ω, M（+ q, Q, 周期, 平均運動, 近日点通過時刻、各要素の σ）。
  元期は全天体共通 **JD 2461200.5 TDB**、座標系は **太陽中心・黄道 J2000（SBDB の equinox=J2000）**。
- どこから: NASA/JPL Small-Body Database API
  `https://ssd-api.jpl.nasa.gov/sbdb.api?sstr=<番号> <名前>&phys-par=1&full-prec=1`
- 権利: **製品可**。米国政府（NASA/JPL）の著作物＝パブリックドメイン。
- 注意: 接触要素はそのままでは重心系の初期条件にならない。惑星と同じ DE440 から
  天体中心の状態ベクトルを取るか、要素→直交座標変換＋太陽系重心への平行移動を経ること
  （`asteroids.json` の description に明記済み）。
- 対象の内訳: 課題で列挙された「1〜16＋324 Bamberga」（17天体）と、実際の ASSIST
  （Holman et al. 2023）／SB441-N16 摂動天体セット（1,2,3,4,7,10,15,16,31,52,65,87,88,107,511,704）
  の和集合＝30天体。課題文の「ASSISTの16個」は番号順 1〜16 で、実際の ASSIST 16天体とは
  一致しないことを `asteroids.json` の `assist_note` に明記した（両解釈をカバーする収集とした）。

### GM（24天体で値あり／6天体 UNRESOLVED）
出典の優先順位と内訳:

| 出典区分 | 天体数 | 内容 |
|---|---|---|
| SBDB phys_par の GM（現代的・σ付きを採用） | 5 | 1 Ceres 62.6284±0.0009（Dawn, Nature 2016）／2 Pallas 13.63±0.18（Vernazza et al. 2021）／4 Vesta 17.2882844±0.0000030（Park et al. 2025）／16 Psyche 1.601±0.017（Farnocchia et al. 2024）／107 Camilla 0.7475±0.0022（Pajuelo et al. 2018） |
| JPL SB441-N16（DE441 摂動天体質量） | 11 | 3, 7, 10, 15, 31, 52, 65, 87, 88, 511, 704。既存キャッシュ `lab/nbody/ephemeris_cache/gm_de440.tpc`（実体は gm_Horizons.pck、ヘッダの Sources 第3項が SB441-N16）の `BODY2000xxx_GM` から転記。米国政府著作物＝**製品可**。同ファイル自体の SHA-256 は下表 |
| Baer & Chesley 2017（AJ 154:76）Table 1 加重平均 | 8 | 6 Hebe 0.941±0.095／8 Flora 0.630±0.048／9 Metis 0.519±0.043／11 Parthenope 0.3185±0.0098／20 Massalia 0.329±0.052／29 Amphitrite 0.925±0.037／324 Bamberga 0.799±0.102／532 Herculina 2.283±0.413（太陽質量×GM☉(DE440) で換算、機械可読表をダウンロードして Average 行を使用） |
| UNRESOLVED（GM=null） | 6 | 5 Astraea, 12 Victoria, 13 Egeria, 14 Irene, 45 Eugenia, 48 Doris |

- 値の食い違いを検出したものは `gm_note` に明記した。最大のものは **107 Camilla**:
  SB441-N16 は 1.4437 で、採用した Pajuelo et al. 2018（三重系の軌道解）0.7475 の約1.9倍。
  新しい直接測定を採用したが、DE441 摂動モデルとの整合を優先するなら切替が必要な旨を記録。
  10 Hygiea と 704 Interamnia は SBDB の古い概数（σなし、7.／5.）を N16 値で置換し、
  Baer & Chesley 2017 の平均値と数%で一致することも確認した。
- UNRESOLVED 6天体の理由: SBDB phys_par に GM が無く、SB441-N16 に含まれず、
  Baer & Chesley 2017 Table 1 の対象でもない。直径は SBDB にあるが、検証済みの密度・質量を
  今回取得できなかったため、**密度仮定からの GM 推算は製品用には行っていない**（行うなら
  Carry 2012 の密度推定を使う検証専用概数として別途作ること）。

### 生ファイル（SBDB 応答 JSON、30件）
置き場 `ephemeris_cache/inputs_v2/sbdb/NNNN_<Name>.json`。SHA-256:

```
a00b9e846400357f178a3ae769cd8216fee75b94b624a3ad5e67c06f431b4287  0001_Ceres.json
7a47779a6954a5b1a34cd3b0ca32a97c33c891ba0927fb6c9adef8f6b19be764  0002_Pallas.json
c1dc32b2a6a32a3eca20cf82ec15237cabcbc3726eea854839f7370555569e69  0003_Juno.json
07ada491d30aa8ccf7352a293f789ce63e92f26cbbab9ff908261e6cb190c890  0004_Vesta.json
ac9ecb9ae9e0bd1f0c8de6521cc69c57e2a64bd29f88c801821cb41eb32d01ab  0005_Astraea.json
f27868aa23aadbcf88b82507306d2930f98dac0adba8ea96f924f252d5d604d1  0006_Hebe.json
f1526a2900e303bc0089e2af64da1af077b91dcf2cd52ef88fd6571882c39ace  0007_Iris.json
048f165832f483a8e47df5d8ecb5f159c3cc5308cac4a43413cf1bc02dc245ec  0008_Flora.json
6189dc12330abe57fe6930c6829aaf3e00317f744113f2122f3cb0f830372c79  0009_Metis.json
107d9dae164cd535e9eb60c61fe1fca19c2faffc76a9cb141c06f01e81dcc679  0010_Hygiea.json
376fc2eccd2ac86fc3856b6179979bf3d7c96d68cc6384b6d9d9f4d97e20db27  0011_Parthenope.json
6aefe8dda7add98c74dda00d1555a4289e38c7a26d97121a207ef596262d876a  0012_Victoria.json
f994f909aff08730fb9c4092184ab402e590bd861eb350596062e240731c88f8  0013_Egeria.json
f72015599c7034fbc58af9c27ad876f7b0fb97620d4c5175373ea47  0014_Irene.json
5391dc91a2e3b6e1dae611875f23ab002714f8987aba0ccee9cab28ce2d90d81  0015_Eunomia.json
258bce9b870d7faa26c6c79890be7da8d79c001e4e1bf5bced48eb5669f93e34  0016_Psyche.json
5cb07f97976fcdaf03faf5f628d1b4c40f2723641e55198105faffa2f28150a3  0020_Massalia.json
e7d8d1f90d712c5890f156f84c33f1fd46f2327e934468d66989b74f4d18490f  0029_Amphitrite.json
2efeddbf73ca4d4c942f268f7fbf7436d22b00b3ca8876e09b9236ca096873b1  0031_Euphrosyne.json
73d5e8edc7f275742b06d083d3609f1c4a2b7586600fc09f17f9bfc44dcdd32c  0045_Eugenia.json
d0f1100351cc4d9dd33f99c1585e58866840cbedf24c18cf32779b79e26ce241  0048_Doris.json
1c5360aac1465c19c9867c24913abba6a7b44f92cd093bce7268fedad575acf6  0052_Europa.json
c7e8990651febe973d9baa726d4e6dc37e18deaf836521bc2a3d0972f0962662  0065_Cybele.json
ff2b11c07ae4ae89961f151b73c6df82967998f07ce7f441bf8171ebe2406f13  0087_Sylvia.json
9cb0bbed9aebe4ab0084d59d880bbe4ff614ba982c87f74356b2a4d38d4a47d2  0088_Thisbe.json
6196a0f064e356834291595f3831609fb4f1eaa5c46b3dc96c3018409a8bd90d  0107_Camilla.json
abe27694be1a0b823c09c5cfeec8afb998082ef40a757194b07bd59cd8ec01fe  0324_Bamberga.json
76c68540280b839432c4f198f7edc12e3395544da338ea9c365528d6d999e424  0511_Davida.json
f731c7631351638b1eb2cfe8af8e9d0b19c6cbbcae200aaa5bc25e25a0c0ecab  0532_Herculina.json
57f24195071859bd8781ec250acb2ff0df3603d27fd9cd85989eb05a55368608  0704_Interamnia.json
9fe366b4f1e97983a9f8357ac07b4ff830840273be86833b1d56e32405d50196  literature/baer_chesley_2017_table1_mrt.txt
924ddf4fb9ead9fe8a1aa55780bcabde40b09d00065d58226e24b68d8092f140  (既存) ephemeris_cache/gm_de440.tpc ※N16 GM の転記元
```
Baer & Chesley 表の取得元 URL: `https://content.cld.iop.org/journals/1538-3881/154/2/76/revision1/ajaa7de8t1_mrt.txt`
（論文自体は AAS 著作権だが、本ファイルが使うのは質量という事実データと出典引用のみ。再配布するのは数値と出典であり論文本文ではない。）

MPCORB は SBDB で全件取得できたため未使用（フォールバック不要だったことを記録する）。

---

## 2. 地球・月の重力場低次係数 → `gravity.json`

### 地球
- ファイル由来セット: **EGM96** `EGM96.cof`（360×360）。
  取得元: `https://raw.githubusercontent.com/nasa/GMAT/main/application/data/gravity/earth/EGM96.cof`
  GM = 398600.4415 km³/s²、ae = 6378.1363 km（ファイル POTFIELD 行）。
  次数4までの全係数を `gravity.json` に正規化値・非正規化値の両方で収録。
  検算: J2（非正規化）= **1.0826267×10⁻³**。
- IERS 規約セット（推奨・照合用）: IERS Conventions 2010（TN36）第6章 Table 6.2 と式(6.5)本文。
  C̄20(zero-tide) = −0.48416948×10⁻³、C̄30 = 0.9571612×10⁻⁶、C̄40 = 0.5399659×10⁻⁶、
  C̄22 = 2.4393836×10⁻⁶、S̄22 = −1.4002737×10⁻⁶、永年変化率つき。
  GM は時刻系で使い分け: TDB 互換 398600.4356／TT 398600.4415／TCG 398600.4418 km³/s²、ae = 6378136.3 m。
  PDF を iers.org から取得し実物で確認（`iers/tn36_ch6_geopotential.pdf`、ハッシュ下表）。
- 権利: どちらも **製品可**。GMAT リポジトリは Apache-2.0（リポジトリ直下 `License.txt` を
  raw 取得して実物確認）。EGM96/EGM2008 は米国政府（NGA/NASA）モデル、IERS 値は公表された規約値。
- 推奨: 本積分器（TDB・DE440 初期条件）では IERS セット＋GM_TDB の組を使い、GM/ae をモデル間で混ぜないこと。

### 月
- **GRGM900C** `grgm900c.cof`（GRAIL、900×900 を 360×360 に切断した GMAT 配布形）。
  取得元: `https://raw.githubusercontent.com/nasa/GMAT/main/application/data/gravity/luna/grgm900c.cof`
  GM = 4902.799967 km³/s²、基準半径 1738.0 km。次数4まで収録。
  検算: J2（非正規化）= **2.03229×10⁻⁴**（公表値 2.0321×10⁻⁴ と一致）。
  付随ファイル `grgm900c.tide`（月の k2 = 0.024116）も取得。
- 権利: **製品可**（GMAT = Apache-2.0、原モデルは NASA/GSFC の米国政府著作物）。

### 正規化規約（最重要の落とし穴）
- GMAT の `.cof` の RECOEF 値は **完全正規化（fully normalized）係数 C̄,S̄** である
  （地球 C̄20 = −4.84165×10⁻⁴、月 C̄22 = 3.46733×10⁻⁵ 等が既知の正規化値と一致することで確認）。
- 非正規化への換算は IERS TN36 式(6.3): `Cnm = Nnm·C̄nm`、
  `Nnm = sqrt( (n−m)! (2n+1) (2−δ0m) / (n+m)! )`。N20 = √5 ≈ 2.236068、N22 ≈ 0.645497。
  `gravity.json` の各係数に換算後の非正規化値と Nnm を併記した。**J2 = −C20（非正規化）**。

### SSAPy-Data（LLNL）の GRGM1200A — 権利判定のみ
- 実物確認したもの:
  - リポジトリ `LLNL/SSAPy-Data` 直下 `LICENSE` = **MIT License**（Copyright 2018 LLNL）— raw 取得。
  - `src/ssapy_data/data/sources.json` の項目 `ssapy_grail_grgm1200a`:
    出典は NASA PDS `GRAIL-L-LGRS-5-RDR-V1.0, GGGRX_1200A_SHA.TAB (GSFC)`
    （https://pgda.gsfc.nasa.gov/products/50）、権利欄は
    **"U.S. Government work (NASA); no copyright restrictions"**、変換 "none"、
    同梱ファイル `ssapy/gggrx_1200a_sha.tab` / `.lbl`。
  - `src/ssapy_data/manifest.json` に同ファイルの実在を確認
    （.tab = 88,059,844 バイト、SHA-256 `fa04c3dce9376948ad243f3df74144e2602f12d183ea4d179604ed0a79da7ded`）。
  - 同じ sources.json は権利不明なファイル（地球・月のテクスチャ）には
    "not recorded; confirm before redistributing" と明記しており、権利欄が機能している
    レポジトリであることも確認した（GRGM1200A にはその警告が無い）。
- **判定: 製品利用可（権利上）**。根拠は (1) リポジトリ MIT、(2) ファイル単位の権利表記が
  米国政府著作物・著作権制限なし、(3) 制限条項・非商用条項は見つからなかった。
- ただし本収集では**係数を採用していない**（88 MB の .tab は未ダウンロード。課題指示どおり判定のみ）。
  採用する場合は SSAPy-Data 経由ではなく NASA PDS から直接取得し、その時点で PDS ラベルを再確認すること。

### 生ファイル SHA-256（gravity 関連）
```
b9ea20f6e648554b46334d2322b9c237657febc746d862f52e47ea1bfacb87be  gmat/GMAT_License.txt (Apache-2.0)
4735c9301e20ee8db09b6d0882a24671b327cd35ec5740ea497c8eeb43a39807  gmat/earth_EGM96.cof
abac32a233e8662885778018d02e41553a5b6e5e1ee7332d2f69c362423025d3  gmat/earth_JGM2.cof（参考取得・未使用）
a622342e7c5421ee0b0f01f1b5cd38e6be87f1118fbd81b8c695e8c969603819  gmat/earth_JGM3.cof（参考取得・未使用）
f80c5a30f8aa0c67bcefb6a0ad00ac6a06c8d5a71bee4465d72a50b1b7c16e46  gmat/grgm900c.cof
66256949ef32c6a8de5e32f148f6ff8e8f0e6a06fd63d3ebd39c411562313550  gmat/grgm900c.tide
bf8600177bb01cc04171d3b9a986679dc9f8c58e4ccdd0a6ec40c7118bc8660b  gmat/luna_dir.json（GitHub API の luna 一覧応答）
1a476aaa06175e8445aa8eee2344d97b12a6c8821960ed15f467e061ac1da241  iers/tn36_ch6_geopotential.pdf
2269e79605efdec427607dd66fb555927ef52a81d208955860016653bf678d7d  ssapy/LICENSE (MIT)
8a57996ff70b8a27690cbacbd3b297cd1fab32c4f15f65db6c7aed50c4287f5a  ssapy/NOTICE
bcab5d57ece32c4d76c84ffbdae7f473c38111f8402a43dbf0035276278d3c99  ssapy/sources.json（16,384 バイト、全17項目。再取得してハッシュ一致を確認済み）
04dbc3a8c002b23bab770dd1cffbde630fd0e7b3166c6f7fb15807e7cbaf8bf1  ssapy/manifest.json
```

---

## 3. 潮汐・Love数 → `tides.json`（自前算出の経路設計）

前提の確認: 製品再配布可能な「月の時間変動重力係数・Love数」の配布資産は使わない
（GRGM1200A の時間変動部分や商用暦の潮汐係数表は対象外）。以下はすべて
**公開式と公表値から自前で計算する**設計であり、権利は **製品可**
（IERS TN36 は公開技術文書、Love数・潮汐加速度は公表された科学定数）。

### 採択値
- 地球の固体潮汐 k2: IERS 公称値（Table 6.3）。次数2・次数 m 別の複素数:
  m=0: 0.29525−0.00087i（非弾性 k⁽⁺⁾=0.30190）／m=1: 0.29470−0.00079i（0.29830）／
  m=2: 0.29801−0.00057i（0.30102）。k3 公称 0.093。
  単一スカラーで始める場合の採択値は **k2 = 0.29525**。
  h2 = 0.6078／l2 = 0.0847 は変位用で、重力ポテンシャルには不要（記録のみ）。
- 周波数依存性: 日周潮（k21）は FCN 共鳴で強く周波数依存（公称 k21 = 0.29830−0.00144i、
  TN36 式(6.9)＋Table 6.5 補正）。長周期帯は非弾性分散（Table 6.6）。
  実装は TN36 第6.2節 Step 1（公称 k で ΔC̄/ΔS̄ を計算）→ Step 2（周波数補正）の順が正式経路。
- 地球潮汐の散逸（永年項のアンカー）: 月の平均黄経の潮汐加速度
  **ṅ = −25.82 ± 0.13 秒角/cy²**、ȧ = +38.08 ± 0.19 mm/yr
  （Williams, Turyshev & Boggs 2014、LLR 43年・DE430 解。旧値 −25.85（DE421）、−25.88±0.5（1994）も範囲内）。
  許容範囲として −26.0〜−25.7 秒角/cy² を記録。
- パラメータ化の推奨: **定時間遅れ τ_E を本プロジェクトのフィットパラメータとする**。
  JPL の DE 解は単一の τ_E を使わず、日周1個＋半日周2個の地球潮汐時間遅れと月の τ_M を
  別々に解いており（Williams & Boggs 2016／Park et al. 2021）、その数値自体は
  独立した定数として公表されていない（今回の取得範囲では確認できず **UNRESOLVED**）。
  したがって τ_E を文献定数と偽らず、ṅ = −25.82 に合うよう積分側で較正し、
  較正残差とともに記録する設計とした。走査窓の目安（半日周成分で 100〜1000 秒級）は
  推定であり公表値ではないことを `tides.json` に明記済み。
  注意: 複素 k（固体潮の散逸）と τ_E（海洋潮含む全散逸の較正）を二重に効かせないこと。
- 月: **k2_moon = 0.024116** を採択（GMAT `grgm900c.tide`、GRGM900C と対の値、Apache-2.0）。
  公表範囲は 0.0227±0.0025（LLR, Williams et al. 2004）〜 0.026±0.003（Konopliv et al. 2001）で、
  採択値は全区間の内側。月の散逸は τ_M（JPL 解のパラメータ、数値は未公表＝**UNRESOLVED**）と
  流体核・マントル境界の散逸パラメータで表される。月潮汐は ṅ への寄与が約1%だが
  離心率変化率（合計 (1.9±0.2)×10⁻¹¹/yr のうち月潮汐 約 −0.4×10⁻¹¹/yr）には効くため、
  第1実装では τ_M = 0 とし、必要なら離心率で較正する。
- 太陽が地球に起こす潮汐: **同じ k2 で月潮汐と同様に扱える**。IERS 式(6.6) は
  起潮天体ごとに（質量比・距離・方向を入れて）評価して合計する形であり、k_nm 自体は
  天体に依らない。違いは周波数（S2 等）と海洋応答の側。太陽の起潮ポテンシャルは月の約0.46倍。

### 導出経路（実装順）
1. 静的重力場: `gravity.json`（地球 IERS/EGM96、月 GRGM900C、Nnm で非正規化）。
2. 地球の時間変動場: TN36 第6.2節 Step 1 を式から実装（月＋太陽、公称複素 k2m・k3）。
   必要なら Step 2 の周波数補正を追加。
3. 散逸: 地球潮のポテンシャルに単一の τ_E をかけ、600年積分が ṅ = −25.82±0.13 と
   離心率変化率を再現するよう較正。較正値はプロジェクト由来パラメータとして記録。
4. 月: 地球起潮に k2_moon = 0.024116（実数）、τ_M = 0 で開始。
5. 検証: `VALIDATION_600Y.md` と同じ条件で DE440 照合し、月の黄経ゲート
   （600年で60秒角以下）を合否とする。

---

## 4. UNRESOLVED 一覧

| # | 項目 | 理由 |
|---|---|---|
| U1 | 5 Astraea, 12 Victoria, 13 Egeria, 14 Irene, 45 Eugenia, 48 Doris の GM | SBDB phys_par に GM なし、SB441-N16 非収録、Baer & Chesley 2017 の対象外。検証済み密度・質量を未取得のため推算していない |
| U2 | 地球潮汐の時間遅れ τ_E の公表値（単一定数として） | JPL DE 解は帯域別3個の遅れを解く方式で、数値は独立定数として公表されていない。プロジェクト側フィットパラメータとして設計（`tides.json`） |
| U3 | 月の潮汐時間遅れ τ_M および核・マントル境界散逸パラメータの公表値 | 同上。LLR 解の内部パラメータで、単独の公表定数を確認できなかった |
| U4 | 地球の海洋潮汐単独の Love数/Q の一次公表値 | 固体潮（IERS）で代替し、全散逸は ṅ アンカーで較正する設計としたため未収集。必要になった場合は FES 系の公表値から別途 |

## 5. 取得できなかった・使わなかったもの
- MPCORB: SBDB で全件取得できたため未使用。
- GMAT の JGM2/JGM3: 参考取得のみ（EGM96 を採用したため未使用、ハッシュは記録済み）。
- GRGM1200A 係数そのもの: 権利判定のみで未ダウンロード（上記 §2）。
- GitHub API の earth ディレクトリ一覧: レート制限（403）で失敗したが、raw 直取得で代替できたため実害なし（失敗した応答ファイルは削除済み）。
