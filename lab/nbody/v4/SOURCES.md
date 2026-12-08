# 惑星係数データセットの来歴 (SOURCES)

対象: `planets_v4.zip`（モデル `nbody-cheb/4.0`、meijutsu-engine v0.45.0）
内容: 1800〜2399 年の太陽・水星・金星・地球・月・火星系重心・木星系重心・
土星系重心・天王星系重心・海王星系重心・冥王星系重心の位置ベクトル
Chebyshev 係数。月は 600 年精度ゲート（最大 60 秒角以下）を条件Aの
生成積分で合格したため、本版から含む。

本データセット自体のライセンスは CC BY 4.0（同梱 `LICENSE-DATA.txt`
参照）。以下は生成に使った入力資料の来歴であり、入力資料の権利は
各提供者に帰属する（本データセットのライセンスで再ライセンスされる
ものではない）。詳細な生成記録はリポジトリの
`src/meijutsu_engine/astronomy/ephemeris/PROVENANCE.md` が正本である。

## 生成系譜の要約

JPL DE440 由来の初期条件（主天体は J2000.0 の 1 時点、小惑星は
SBDB 接線要素 + DE440 の元期状態から導出）と公表 GM・重力場係数・
潮汐パラメータを使い、独自の運動方程式（EIH 1PN + 地球・月の
重力場 + 潮汐）と DOP853 積分（条件A: rtol=3e-14 / atol=1e-15、
方向ごとに連続積分）で生成した天体暦。積分変数は地球‐月重心 +
相対状態を使う相対座標版の定式化。IMCCE 係数（VSOP87・ELP・
TOP2013）は不使用であり、DE440 の係数データの流用も無い
（時間発展は全て自前積分）。

生成条件の根拠: 前版（nbody-cheb/3.0、rtol=1e-13）では月の
600 年誤差が最大 150 秒角に達したが、実験5・実験6
（リポジトリの `lab/nbody/moon_diag/REPORT_EXP5.md` /
`REPORT_EXP6.md`）で、その大半は力モデルではなく積分器の
数値ドリフトだったことが解同士の差で確定した。条件Aでは
順方向最大 14.90 秒角 / 逆方向 1800 年代最大 14.24 秒角
（いずれも実験での測定）となり、本版の生成積分でも同水準を
再確認している。周波数依存の潮汐モデルは実験6で改善が
検出できなかったため採用していない。

## 入力資料

### 初期条件: JPL DE440 SPICE カーネル

- ファイル: `de440.bsp`（119,799,808 バイト、
  SHA-256 `a4ce9bf9b3282becc9f4b2ac3cebe03a2ae7599981aabd7265fd8482fff7c4b5`）
- 配布元: NASA/JPL Solar System Dynamics
  （https://ssd.jpl.nasa.gov/ftp/eph/planets/bsp/de440.bsp）
- 出典論文: Park, Folkner, Williams & Boggs 2021, AJ 161:105,
  doi:10.3847/1538-3881/abd414
- 用途: 主天体の元期 JD 2451545.0 TDB 初期状態、小惑星導出時の
  元期状態の取得、および 600 年検証のオラクル。
- 権利: 米国政府（NASA/JPL）の著作物。製品には同梱しない。

### 主天体 GM: NAIF PCK `gm_de440.tpc`

- ファイル: `gm_de440.tpc`（12,406 バイト、
  SHA-256 `924ddf4fb9ead9fe8a1aa55780bcabde40b09d00065d58226e24b68d8092f140`）
- 内容: gm_Horizons.pck（2022-11-28 版）のうち GMs for 1..10, 199,
  299, 301, 399 を DE440 の値に差し替えたもの。提供: Jon Giorgini,
  SSD/JPL、整形: BVS/NAIF。
- 用途: 積分に使う主天体 11 天体の GM（km³/s²）。

### 小惑星の軌道要素と GM（30 天体中 GM のある 24 天体を採用）

- 軌道要素: NASA/JPL Small-Body Database API
  （https://ssd-api.jpl.nasa.gov/sbdb.api）の接触要素（元期
  JD 2461200.5 TDB、太陽中心・黄道 J2000）。権利: 米国政府
  （NASA/JPL）の著作物＝パブリックドメイン。
- GM の出典内訳: SBDB phys_par の GM（5 天体、Dawn 等の直接測定）、
  JPL SB441-N16（11 天体）、Baer & Chesley 2017, AJ 154:76,
  Table 1 加重平均（8 天体。論文本文は含まず、質量という事実
  データと出典引用のみを使用）。
- GM が検証可能な形で得られなかった 6 天体（5 Astraea,
  12 Victoria, 13 Egeria, 14 Irene, 45 Eugenia, 48 Doris）は、
  密度仮定からの GM 推算を行わず不採用とした。

### 地球・月の重力場係数

- 地球: EGM96（米国政府 NGA/NASA モデル）から次数 4 まで。取得元は
  NASA GMAT リポジトリの `EGM96.cof`（GMAT リポジトリは
  Apache-2.0、SHA-256
  `4735c9301e20ee8db09b6d0882a24671b327cd35ec5740ea497c8eeb43a39807`）。
  実装では IERS Conventions 2010 (TN36) Table 6.2 の推奨セットを
  優先し、IERS が値を持たない係数を EGM96 で補う。
- 月: **GRGM900C**（GRAIL 重力場モデル、Lemoine et al.、
  NASA/GSFC の米国政府著作物）。取得元は NASA GMAT リポジトリの
  `grgm900c.cof`（Apache-2.0、SHA-256
  `f80c5a30f8aa0c67bcefb6a8de5e1ee7332d2f69c362423025d3`）。
  原モデルは NASA PDS の GRAIL アーカイブ
  （GRAIL-L-LGRS-5-RDR-V1.0）でも配布されている。付随
  `grgm900c.tide`（月の Love 数 k2 = 0.024116）も同出所。
  実装では帯状項のみ次数 4 までを使用。

### 潮汐・Love 数

- 地球の固体潮汐 k2 = 0.29525: IERS Conventions 2010 (TN36)
  Table 6.3 公称値。
- 散逸パラメータ τ_E = 641.6 秒: 公表定数ではなく、本プロジェクト
  が月の平均黄経の潮汐加速度 ṅ = −25.82 ± 0.13 "/cy²（Williams,
  Turyshev & Boggs 2014、LLR 43 年・DE430 解）をアンカーとして
  較正したモデル固有の有効較正パラメータ。地球の普遍的物理定数
  ではない（適用条件の詳細は PROVENANCE.md §2.6）。
- 月の k2 = 0.024116: GRGM900C 付随の `grgm900c.tide`（上記）。

## 生成・検証に使ったライブラリ（生成時のみ。実行時依存ではない）

| ライブラリ | バージョン | ライセンス |
|---|---|---|
| scipy | 1.18.1 | BSD-3-Clause |
| numpy | 2.5.5 | BSD-3-Clause ほか同梱コンポーネントの複合表記 |
| jplephem | 2.24 | MIT |

実行時プロバイダ（`provider.py` / `datafile.py`）は Python 標準
ライブラリのみに依存する。pyswisseph（Swiss Ephemeris）は本
パイプラインでは不使用。GPL コードの製品への複写は行っていない
（運動方程式は公表された式に基づく自前実装）。
