# フェーズ2 (惑星側) 外部入力の来歴・利用条件記録

公開 (OSS 化) 時にそのまま来歴文書として出せるよう、本レーンで
外部から取得した全入力について、出典・取得日・利用条件
(ライセンス / クレジット要件) を記録する。プロジェクト全体の
ライセンス方針 (コード MIT / 生成データセット CC BY 4.0) は
`notes/license_distribution_decision_2026-12-07.md` が正本。

## 1. 外部入力の一覧

| # | 入力 | 内容 | 出典 | 取得日 | 利用条件・クレジット |
|---|------|------|------|--------|----------------------|
| 1 | DE440 header.440 | 太陽定数 (ASUN, J2SUN, MOISUN, OMGSUN)、個別 KBO 30 個の GM (MA8001–MA8030)、リング 36 点の GM (MA8201–MA8236) | NASA/JPL Solar System Dynamics (SSD)、DE440 暦ファイル付属ヘッダー。ローカル: `inputs/header.440`、パース結果 `planet_de440_header_constants.json` (パーサ `planet_parse_header440.py`) | 2026-12-07 | 米国政府著作物 (著作権の対象外)。利用に制限なし。学術的クレジットとして Park et al. 2021 (AJ 161:105, DOI: 10.3847/1538-3881/abd414) の引用が求められる慣行 |
| 2 | HORIZONS 元期状態 (10 天体分) | Eris, Haumea, Makemake, Gonggong (2007 OR10), Quaoar, Orcus, 2003 AZ84, Salacia, Varda, 2002 UX25 の J2000.0 (JD 2451545.0 TDB) SSB 状態ベクトル (ICRF)。生応答: `inputs/horizons_<name>.txt` (各ファイルに軌道解の出典番号、例 Eris = JPL#103 を含む) | NASA/JPL HORIZONS System (API: https://ssd.jpl.nasa.gov/api/horizons.api)、取得スクリプト `planet_kbo_fetch.py` | 2026-12-07 | 米国政府著作物。HORIZONS の利用慣行として、成果物では HORIZONS System への言及・引用 (Giorgini et al. 1996 等) が推奨される。制限的ライセンスなし |
| 3 | 個別 KBO の質量 (公表値) | 衛星を持つ TNO 10 天体の質量 (不確かさ付き)。GM 採用値の天体別内訳は `planet_kbo_inputs.json` | Pitjeva, E. V. & Pitjev, N. P. 2018, "Mass of the Kuiper Belt", Celestial Mechanics and Dynamical Astronomy 130:57 (arXiv:1810.09771) Table 1/3。補助照合: 同著者 Astronomy Letters 44 (2018) (arXiv:1811.05191)。ローカル: `inputs/pitjeva_kbo_2018.pdf`, `inputs/pitjeva_astlet2018.pdf` | 2026-12-07 | 数値 (科学的事実) の抽出と出典明記による利用。論文自体は Springer の著作物であり本文の再配布はしない (ローカル PDF は調査用)。公開時は値と引用のみを含める |
| 4 | DE440 の KBO モデル構成 | 個別 30 個 + 44 au・黄道面内・等質量 36 点リングという構成、太陽 LT の導入経緯 | Park, R. S. et al. 2021, AJ 161:105 (DOI: 10.3847/1538-3881/abd414)。補助: Park et al. 2017, AJ 153:121 (太陽 LT) | 2026-12-07 (参照) | 構成情報 (事実) の参照。論文は © AAS、本文の再配布はしない |
| 5 | 太陽極軸 | α0 = 286.13°, δ0 = +63.87° (J2000) | IAU Working Group on Cartographic Coordinates and Rotational Elements 報告 (Archinal et al. 2018, Celest. Mech. Dyn. Astr. 130:22) の公表値 | 2026-12-07 (参照) | 標準定数。引用により利用 |
| 6 | gm_de440.tpc | 主天体・衛星系 GM の照合 (本レーンでは Eris 等の系質量の補助照合に使用) | NAIF/JPL PCK ファイル (Giorgini / Semenov、ファイル内ヘッダーに来歴記載)。プロジェクト既存キャッシュ `lab/nbody/ephemeris_cache/gm_de440.tpc` | (既存) | 米国政府著作物。ファイル内記載の出典 (IOM 392R-22-003 等) を尊重する |
| 7 | de440.bsp | 主天体 J2000 初期状態 (既存パイプライン `final_run.load_y0` 経由) と比較参照暦 | NASA/JPL DE440 SPK。プロジェクト既存キャッシュ `lab/nbody/ephemeris_cache/de440.bsp` | (既存) | 米国政府著作物。クレジットは Park et al. 2021 |

## 2. 本レーンの派生物とその系統

- `planet_de440_header_constants.json` — 入力 #1 の機械パース結果 (値の改変なし)。
- `planet_kbo_ic.npz` / `planet_kbo_inputs.json` — 入力 #2 の状態 + 入力 #1/#3 から採用した GM の組。天体ごとの GM 出典は `planet_kbo_inputs.json` に記録。DE440 の MA 番号と天体の対応表は未公表である点、採用 10 天体が DE440 個別質量の 85.5% である点も同ファイルと報告書に明記する。
- リング初期状態 — 入力 #4 の構成 (44 au・等質量・36 点) に基づき `planet_physics.ring_state` で構成した再構成値。DE440 のリング点初期位相は未公表であり、位相 0 からの等間隔配置は本レーンの再構成上の選択として報告書に明記する。
- 積分系列・結果表 (`planet_series_*.npz`, `planet_results.json`) — 上記入力と自作コードから生成した派生物。

## 3. ソフトウェアのライセンス衛生 (本レーン)

- 使用ライブラリ: NumPy (BSD-3-Clause)、SciPy (BSD-3-Clause)、Numba / llvmlite (BSD-2-Clause)、jplephem (MIT)。いずれもコピーレフト条項なし。
- **GPL / AGPL 系のコード・データは本レーンに取り込んでいない。** pyswisseph (AGPL / Professional のデュアル) は本レーンでは不使用 (プロジェクト内の別件として管理)。
- Modal は実行基盤としての利用のみで、配布物には含まれない。
- 本レーンのコード (`planet_*.py`) は全て自作であり、公開時はプロジェクト方針のライセンス (MIT) で出せる状態に書く。他者のコードの複製・翻案は含まない。
