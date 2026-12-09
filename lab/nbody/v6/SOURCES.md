# 惑星係数データセットの来歴 (SOURCES) ― Ver1

対象: `planets_v6.zip`（モデル `nbody-cheb/6.0`）
内容: 1800〜2399 年の太陽・水星・金星・地球・月・火星系重心・木星系重心・
土星系重心・天王星系重心・海王星系重心・冥王星系重心の位置ベクトル
Chebyshev 係数。

本データセット自体のライセンスは CC BY 4.0（同梱 `LICENSE-DATA.txt`
参照）。以下は生成に使った入力資料の来歴であり、入力資料の権利は
各提供者に帰属する。生成の詳細記録は `lab/nbody/v6/PROVENANCE_V6.md`
を参照。

## 生成系譜の要約

nbody-cheb/4.0 の力モデル（EIH 1PN + 地球・月の重力場（次数4）+
潮汐 τ_E=641.6 s）に、太陽 J2・太陽 Lense-Thirring・個別 KBO
10 天体・44 au 残余リング 36 点を追加した独自 N 体積分
（地球‐月相対座標定式化、DOP853、条件A: rtol=3e-14 / atol=1e-15、
方向ごとに連続積分、右辺は numba JIT 化した dynamics2 相当 +
planet_physics 拡張項）で生成した天体暦。小惑星は 24 天体
（nbody-cheb/4.0 と同一の構成）。IMCCE 係数
（VSOP87・ELP・TOP2013）は不使用であり、DE440 の係数データの
流用も無い（時間発展は全て自前積分）。

係数化は次数13 の Chebyshev 当てはめで、区間長は天体別に
短縮している（水星 2 日、金星 8 日、地球 8 日、月 4 日、
火星 16 日、他は従来どおり）。補間誤差は当てはめに使って
いない標本点で実測し、meta.json に収録した。

## 入力資料

- 初期条件（主天体）: JPL DE440 SPICE カーネル `de440.bsp`
  （J2000.0 の 1 時点のみ）
- GM（主天体）: NAIF `gm_de440.tpc`（DE440 値）
- 小惑星 24 天体の初期状態・GM: `lab/nbody/inputs_v2/asteroids.json`
  （SBDB 接線要素から導出、導出手順は `lab/nbody/final/asteroid_ic.py`）
- 個別 KBO 10 天体: 元期状態は JPL HORIZONS の軌道解（J2000.0、
  SSB、ICRF。取得記録は `lab/nbody/precision/inputs/horizons_*.txt`）、
  GM は DE440 header.440（6 天体）と Pitjeva & Pitjev 2018
  Table 1 の中心値（4 天体）（対応表は
  `lab/nbody/precision/planet_kbo_inputs.json`）
- 残余リング: GM は DE440 header.440（36 点 × 247.688422 km³/s²、
  44 au、黄道面、等間隔、位相 0 の再構成。DE440 のリング点初期
  状態は未公表のため）
- 太陽 J2: 極軸 IAU WGCCRE（α0=286.13°、δ0=+63.87°）、基準半径
  696,000 km と J2=2.1961391516529825e-07 は DE440 header.440
- 太陽 Lense-Thirring: 角運動量は header.440 の MOISUN=0.06884・
  OMGSUN=0.24756443290699712 rad/day から構成
- 地球・月の重力場係数: IERS Conventions / EGM96（地球）、
  GRGM900C（月）（v4 と同一のテーブル）
- 月姿勢: DE440 由来の主慣性軸系（PA）を評価時刻ごとに使用
  （v4 と同一）
