# 物理の棚卸し ― 変数／関数／定数（猫削ぎ）

作成: 2026-12-09。本人の指示（2026-12-09 17:21「各惑星の質量←変数とする／
重力などの力学←関数とする／万有引力などなど←定数とする。コレの物理的な
変数・関数・定数を猫削ぎ！！」）に基づく。

## 概要（対象と方法）

- 対象は天文エンジン（自前 N 体積分暦、現行製品 Ver1 = `nbody-cheb/6.0`）の
  生成系と製品モデルに実装されている物理の全量。
- 一次資料はコードそのものとした。主要な読み取り先:
  - 製品側: `src/meijutsu_engine/astronomy/ephemeris/model.py`、
    `dynamics.py`（v1 物理）、`dynamics2.py`（v2 物理＝現行の正本）、
    `MODEL_SPEC.md`、`PROVENANCE.md`
  - 生成系: `lab/nbody/final/final_run.py`、`lab/nbody/rhs_jit/rhs_jit.py`、
    `lab/nbody/precision/planet_physics.py`、`lab/nbody/v5/v5_system.py`、
    `lab/nbody/v6/v6_run.py`、`lab/nbody/v6/PROVENANCE_V6.md`、
    `lab/nbody/v6/SOURCES.md`、`lab/nbody/v6/generation_v6.json`
  - 検証・実験系: `lab/nbody/nbody_core.py`（初期プロトタイプ）、
    `lab/nbody/moon_common.py`、`lab/nbody/calibrate_tau.py`、
    `lab/nbody/precision/`（moon_m2/m3、asteroid_pool 等）、
    `lab/nbody/fit/`（段階A〜D の適合パラメータ定義と報告書）
  - 入力資料: `lab/nbody/inputs_v2/`（gravity.json、tides.json、
    asteroids.json、DATA_NOTES.md）、
    `lab/nbody/precision/planet_kbo_inputs.json`、
    `lab/nbody/precision/planet_de440_header_constants.json`
- 検証区分の定義（猫削ぎの作法）:
  - **TEXT_VERIFIED** = 本棚卸しでコードまたは文書の原文を直接読み、照合した。
  - **CITATION_ONLY** = プロジェクト文書に来歴の記載はあるが、上流の原典
    （論文・原ファイル）そのものは本棚卸しでは開いていない。
  - **UNVERIFIED** = 資料で辿れず、確認できなかった。
- 「変数」は値を変え得る／適合対象になり得る物理量、「関数」は力モデル・
  法則として実装された計算、「定数」は物理・単位系の固定値、の3分類
  （本人の指定どおり）。
- 製品 Ver1 で固定されているものと、適合（段階B／D）で実際に動かした
  ものは区別して記す。適合で動かした値は**いずれも製品には未採用**
  （Ver1 は公表値・較正値のまま生成された）。
- **GM の数え方（EVP/1-20261209-285-R §3 による訂正）**: Ver1 の
  積分対象は 81 質点 = 実在の天体・系を表す 45 点（主天体 11 +
  小惑星 24 + 個別 KBO 10）+ リング 36 点。リング 36 点は同一 GM を
  与えた粒子であり、81 個の独立な質量を決定したという意味には
  ならない。実験専用の除外 6（V-16）とプール 34（V-16）は別枠で
  数え、実在分と合算した「85 天体分」という数え方はしない。

---

## 1. 変数

### V-01 主天体 GM（11 天体）

- 記号: μ_i = GM_i。単位: km³/s²（格納値）。積分時は AU³/day² へ換算（§4）。
- 定義箇所: `src/.../ephemeris/model.py` の `GM_KM3_S2`（55〜67 行）。
- 来歴: NAIF 公式 PCK `gm_de440.tpc`（DE440 値）からの転記。
  同ファイルの SHA-256 と転記経緯は `PROVENANCE.md` §2.2 に記録。
- Ver1 での扱い: 全て固定。適合でも動かしていない。

| ID | 天体 | GM (km³/s²) |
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

- 注記: 火星・外惑星・冥王星は**系重心を1点質量**として積分し、GM も
  系全体の値を使う。地球＋月の GM 合計 = 403503.2356254802 km³/s² は
  地球・月系重心 GM (ID 3) と正確に一致することが確認済み
  （`MODEL_SPEC.md` §2、監査 U-04 への回答）。
- 検証区分: TEXT_VERIFIED（コード転記値と `PROVENANCE.md` §2.2 の表が一致）。

### V-02 小惑星 GM（24 天体）

- 定義箇所: `model.py` の `ASTEROID_GM_KM3_S2`（96〜121 行）。
  値（km³/s²）: Ceres 62.6284 / Pallas 13.63 / Juno 1.920570700202589 /
  Vesta 17.2882844 / Hebe 0.940931199892671 / Iris 1.1398723232184107 /
  Flora 0.6303840901960772 / Metis 0.5189056405614025 /
  Hygiea 5.625147645385229 / Parthenope 0.31850985609907057 /
  Eunomia 2.0230209871098284 / Psyche 1.601 / Massalia 0.32912685130237296 /
  Amphitrite 0.9250057070877176 / Euphrosyne 1.079371457703356 /
  Europa (52) 2.6830359242821795 / Cybele 0.9381057563915913 /
  Sylvia 2.168232073699691 / Thisbe 1.1898077088121908 / Camilla 0.7475 /
  Bamberga 0.7989288890485021 / Davida 3.8944831481705644 /
  Herculina 2.282653968710006 / Interamnia 2.830409639329985。
- 来歴（`PROVENANCE.md` §2.3）: SBDB phys_par の GM が 5 天体
  （Ceres／Pallas／Vesta／Psyche／Camilla）、JPL SB441-N16 が 11 天体、
  Baer & Chesley 2017 Table 1 加重平均が 8 天体。
  Camilla は SB441-N16 の 1.4437 でなく Pajuelo et al. 2018 の
  0.7475 を採用（約1.9倍の食い違いを文書に記録済み）。
- Ver1 での扱い: 全て固定。
- 検証区分: 値は TEXT_VERIFIED（コード直読）。個別の出典論文は CITATION_ONLY。

### V-03 個別 KBO GM（10 天体、Ver1 で追加）

- 定義箇所: `lab/nbody/precision/planet_kbo_inputs.json`（値と出典を併記）、
  実データは `planet_kbo_ic.npz` の `gm`（AU³/day²）。
- 値（km³/s²）: Eris 1114.688287 / Haumea 267.370676 /
  Makemake 153.913865 / Gonggong 251.11827436941002 /
  Quaoar 66.566272729669 / Orcus 42.200836 / 2003 AZ84 27.503430049983 /
  Salacia 29.217411922663103 / Varda 17.785948 / UX25 8.343412。
  合計 1978.708413071725 km³/s²
  （同ファイルの `mass_accounting_km3_s2` で照合）。
- 来歴: 6 天体は DE440 header.440 の個別質量（MA8001 等）、
  4 天体（Gonggong／Quaoar／AZ84／Salacia）は Pitjeva & Pitjev 2018
  Table 1 の中心値（地球質量単位 → km³/s² 換算には同ファイルの
  `gm_earth_de440_km3_s2` = 398600.435507 を使用）。
  元期状態は JPL Horizons の軌道解を逆伝播で取得。
- Ver1 での扱い: 全て固定（公表値固定）。
- 検証区分: TEXT_VERIFIED（入力 JSON の値・出典注記を直読）。
  Pitjeva & Pitjev 2018 の原表そのものは CITATION_ONLY。

### V-04 残余リング（36 点）の GM と配置

- 定義箇所: `lab/nbody/precision/planet_physics.py`
  （`RING_GM_EACH_AU`、`RING_N = 36`、`RING_R_AU = 44.0`、`ring_state()`）。
- GM: 各点 5.522769971698821e-13 AU³/day² = 247.688422 km³/s²、
  36 点合計 8916.78318624035 km³/s²。
  来歴: DE440 header.440 の `kbo_ring_gm_au3_day2`（MA8201〜MA8236、
  全点同値）。`planet_de440_header_constants.json` に転記。
- 配置（プロジェクト側の再構成パラメータ）: 半径 44 AU、黄道面内、
  等間隔 36 点、初期位相 0 から等間隔、速度は内側全質量に対する
  円軌道速度。DE440 はリング点の初期状態を公表していないため、
  位相は設計上の選択（`planet_physics.ring_state` の docstring に明記）。
- Ver1 での扱い: GM は公表値固定。ただし段階B の適合では共通尺度
  `ring_scale` を動かした（V-15）。
- 検証区分: TEXT_VERIFIED。ただし文書上の「総質量 0.03 M_earth」は
  実値と合わない（§6 の I-7）。

### V-05 地球の重力場係数（非正規化 C, S、次数 4 まで全項）

- 定義箇所: `src/.../ephemeris/dynamics2.py` の `EARTH_COEFFS_UNNORM`。
  基準半径 `EARTH_AE_KM = 6378.1363` km（IERS TN36、EGM96 ファイルと同値）。
- 来歴: IERS Conventions 2010 (TN36) Table 6.2 推奨セットを
  (2,0) (3,0) (4,0) (2,2) に優先し、残りは EGM96 で補う
  （`PROVENANCE.md` §2.4、`inputs_v2/DATA_NOTES.md` §2）。
  GMAT `.cof` の完全正規化値から IERS TN36 式 (6.3) の N_nm で
  非正規化へ換算したもの。
- 値（(n,m): (C, S)）:
  (2,0): (−1.0826358699107248e-03, 0)
  (2,1): (−2.414000000001367e-10, 1.5431000000044758e-09)
  (2,2): (1.5746153429685825e-06, −9.038727867053735e-07)
  (3,0): (2.532410499800157e-06, 0)
  (3,1): (2.1926385291685853e-06, 2.6842489029677887e-07)
  (3,2): (3.0898920688051086e-07, −2.1143761243734292e-07)
  (3,3): (1.0054877806438434e-07, 1.972225590059065e-07)
  (4,0): (1.6198977e-06, 0)
  (4,1): (−5.087993604038327e-07, −4.491448728393361e-07)
  (4,2): (7.841758598437623e-08, 1.4817786829561232e-07)
  (4,3): (5.9209940262913216e-08, −1.2007766763362668e-08)
  (4,4): (−3.984074117662744e-09, 6.525714253704298e-09)
- Ver1 での扱い: 全項を固定値として使用（地球は zonal-only ではない）。
- 検証区分: 値は TEXT_VERIFIED（コード直読）。上流ファイル
  （EGM96.cof 等）との全件照合は未実施のため来歴は CITATION_ONLY（§5 U-11）。

### V-06 地球係数の永年変化率（C20/C30/C40）

- 定義箇所: `dynamics2.py` の `EARTH_COEFF_RATES_UNNORM_PER_YEAR`。
  単位: /年（非正規化値へ換算済み）。適用は `C(t) = C0 + rate × (年数)`、
  年数は (JD − 元期)/365.25 で数える。
- 値: (2,0): 2.5938388538997563e-11 / (3,0): 1.2964181424216494e-11 /
  (4,0): 1.4099999999999998e-11。
- 来歴: IERS TN36 Table 6.2 の永年変化率。検証区分: TEXT_VERIFIED（値）、
  来歴 CITATION_ONLY。

### V-07 月の重力場係数（非正規化 C, S、次数 4 まで）

- 定義箇所: `dynamics2.py` の `MOON_COEFFS_UNNORM`。
  基準半径 `MOON_AE_KM = 1738.0` km（GRGM900C 基準半径）。
- 来歴: GRGM900C（GRAIL、GMAT リポジトリの `grgm900c.cof` から転記）。
  `inputs_v2/gravity.json` の検算値（月 J2 = 0.00020322865242890958）と
  (2,0) 係数の絶対値が一致することを本棚卸しで確認。
- 値（(n,m): (C, S)）:
  (2,0): (−2.0322865242890958e-04, 0)
  (2,1): (−2.516914045131489e-10, 1.3856663491519669e-09)
  (2,2): (2.2381540911723932e-05, 7.041382504599142e-11)
  (3,0): (−8.459400788520972e-06, 0)
  (3,1): (2.8480712749187343e-05, 5.8915887303990525e-06)
  (3,2): (4.8405066688374205e-06, 1.6661554986120541e-06)
  (3,3): (1.7117206310192537e-06, −2.4739424776913646e-07)
  (4,0): (9.704368681998451e-06, 0)
  (4,1): (−5.704874119191715e-06, 1.5789248532019865e-06)
  (4,2): (−1.5912262444834951e-06, −1.5153875701437006e-06)
  (4,3): (−8.067406268756344e-08, −8.034918648973909e-07)
  (4,4): (−1.269207509863437e-07, 8.296359813456144e-08)
- **Ver1 での実効構成**: 最終構成では帯状項（m=0）のみを使う
  （`ModelConfig.moon_zonal_only = True` が既定、rhs_jit でも
  ビルド時にフィルタ）。実効値は (2,0) (3,0) (4,0) の C のみ 3 値。
  経度依存項は IAU 運動学姿勢では DE440 の秤動位相を再現できず、
  実測で誤差が増えたため除外された（`dynamics2.py` 冒頭・
  `MODEL_SPEC.md` §3 に経緯）。
- 検証区分: TEXT_VERIFIED。

### V-08 地球潮汐の時間遅れ τ_E

- 記号: τ_E。値: **641.6 秒**。定義箇所: `lab/nbody/final/final_run.py`
  の `TAU_E = 641.6`、`CFG = ModelConfig(tau_e_seconds=TAU_E)`。
  Ver1 生成（v6）もこの CFG を使う（`planet_physics.CFG = final_run.CFG`）。
- 性質: **公表定数ではなくプロジェクト由来の較正値**。月の平均黄経の
  潮汐加速度アンカー ṅ = −25.82 ″/cy²（C-09）へ合うよう、τ_E = 0 と
  200 秒の 2 本の積分から線形に解き、2 反復で実測 ṅ_tidal =
  −25.8196 ″/cy² を確認した（較正手順: `lab/nbody/calibrate_tau.py`、
  経緯: `MODEL_SPEC.md` §3、`PROVENANCE.md` §2.6）。
  アンカー不確かさの感度換算による参考不確かさ σ_τ ≈ 3.23 秒。
- 適用条件（条件が変われば値も変わる）: 次数2固体潮汐、k2 = 0.29525
  （V-10）、周波数依存なしの定時間遅れ、海洋潮汐なし、τ_M = 0。
- 適合での変動: 段階B の B4 で自由パラメータとして動かし、
  短弧で 613.5 秒、長弧で 652.4 秒が得られたが、いずれも保留弧が
  悪化し**製品には未採用**（`fit/STAGE_B_REPORT.md` §3 B4）。
- 検証区分: TEXT_VERIFIED。

### V-09 月潮汐の時間遅れ τ_M

- 値: **0 秒**（散逸なし）。定義箇所: `dynamics2.ModelConfig` の
  `tau_m_seconds: float = 0.0`（既定値のまま全生成で使用）。
- 来歴: 公表された単独の定数は存在しない（プロジェクト資料自体が
  UNRESOLVED と明記、`PROVENANCE.md` §2.6、`inputs_v2/tides.json`）。
- 実験での変動: precision レーン M2 で、LLR の Q = 38（月次周期）から
  換算した τ_M ≈ 9971 秒（`moon_m2_taum.py` の `TAU_M_Q38`、
  Q = 41 では約 9239 秒）を試験したが、τ_E との二重吸収になるため
  不採用（M2 の結論）。製品には未採用。
- 検証区分: TEXT_VERIFIED（値と不採用の経緯）。公表値の不在は §5 U-4。

### V-10 地球の Love 数 k2

- 値: **0.29525**（実数）。定義箇所: `dynamics2.py` の `EARTH_K2`。
- 来歴: IERS TN36 Table 6.3 公称値（m=0、実数部）。複素 k の虚部は
  使わない（二重計上回避、`inputs_v2/tides.json` の設計判断）。
- 検証区分: TEXT_VERIFIED。

### V-11 月の Love 数 k2

- 値: **0.024116**。定義箇所: `dynamics2.py` の `MOON_K2`。
- 来歴: GRGM900C 付随の `grgm900c.tide` ファイル値（GMAT、Apache-2.0）。
  公表範囲 0.0227±0.0025 〜 0.026±0.003 の内側（`PROVENANCE.md` §2.6）。
- 検証区分: TEXT_VERIFIED（値）、範囲の原典は CITATION_ONLY。

### V-12 太陽 J2（Ver1 で追加）

- 値: **J2_sun = 2.1961391516529825e-07**、基準半径 R_sun = 696000 km。
  定義箇所: `lab/nbody/precision/planet_physics.py` の `SUN_J2` /
  `SUN_R_KM`（入力は `planet_de440_header_constants.json` の
  `sun.J2SUN` / `sun.ASUN`）。
- 極軸: IAU WGCCRE 公表値 α0 = 286.13°、δ0 = +63.87°（C-13）から
  ICRF 単位ベクトルを構成（同ファイルの `SUN_AXIS`）。
- 来歴: J2 と半径は DE440 header.440 の一組。検証区分: TEXT_VERIFIED。
  ※ 文書側の「1.0e-7 (IERS 2010)」とは別物（§6 の I-2）。

### V-13 太陽 Lense–Thirring の角運動量構成値（Ver1 で追加）

- 定義箇所: `planet_physics.py` の `sun_lt_acc()`。
  コードは S そのものではなく **G·S = GM_sun × MOISUN × R_sun² × Ω_sun**
  を構成して使う。構成値: `SUN_MOI = 0.06884`（慣性モーメント係数）、
  `SUN_OMG_RAD_DAY = 0.24756443290699712` rad/day、いずれも
  DE440 header.440 の MOISUN / OMGSUN。
- 文書値 S_sun = 1.92e41 kg m²/s（`PROVENANCE_V6.md`、`MODEL_SPEC.md` §3）
  はコードでは直接使われない。検証区分: 構成値は TEXT_VERIFIED、
  SI 換算値は CITATION_ONLY（§5 U-9）。

### V-14 初期状態（元期 J2000.0 の状態ベクトル）

- 変数の性格: 積分の出発点であり、適合（段階B／D）ではこの一部が
  自由パラメータになった（V-15）。値そのものは巨大な数値表のため
  ここには転記せず、所在のみ記す。
- 主天体 11: JPL DE440 `de440.bsp` から元期 JD 2451545.0 TDB の
  SSB 状態を取得し、質量重み付き平均を差し引いて重心静止系へ
  再センタリング（`moon_common.load_initial_state()`、
  `final/final_run.load_y0()`）。ファイルの版・SHA-256 は
  `PROVENANCE.md` §2.1。
- 小惑星 24: SBDB 接線要素（元期 JD 2461200.5）から状態を導出し、
  本モデルの重力場で J2000 へ逆伝播（`final/asteroid_ic.py`、
  結果は `final/asteroid_ic_j2000.npz`）。
- KBO 10: JPL Horizons の軌道解（J2000、SSB、ICRF）を逆伝播で取得
  （`precision/planet_kbo_ic.npz`、取得記録は `precision/inputs/`）。
- リング 36: V-04 の再構成（位相 0・円軌道）。
- 検証区分: 手順と所在は TEXT_VERIFIED。数値表の全件照合は対象外。

### V-15 適合（段階B／D）で実際に動かしたパラメータ

製品には**全て未採用**。定義箇所は `lab/nbody/fit/stage_b_common.py`
（`yb_param_defs`、`ring_param_def`、`tau_param_def`）と
`stage_d_common.py`（`em_param_defs`）。

| 実験 | 動かしたもの | 結果（要約） |
|---|---|---|
| B1 | 冥王星の元期 6 状態（位置・速度） | 短弧では分岐改善、長弧では保留悪化 |
| B2 | 冥王星 6 状態 + リング質量尺度 ring_scale | 尺度は短弧 0.9695／長弧 1.0723 と弧で符号反転＝未同定 |
| B3 | 月の地球相対 6 状態 | 両保留とも悪化（過適合／位相ドリフト） |
| B4 | 月相対 6 状態 + τ_E | τ_E は V-08 参照。保留悪化 |
| 段階D | 地球‐月重心 6 状態 + 月相対 6 状態 + 火星 6 状態（計 18） | 短弧適合は 3 構成とも保留悪化。長弧は構成 B でのみ両保留改善（`fit/STAGE_D_EM_REPORT.md`） |

- パラメータの刻み（推定器の数値条件）: 状態の pos_scale / vel_scale は
  天体ごとに 1e-7〜1e-8 AU / 1e-9〜1e-10 AU/day 級、ring_scale の
  scale = 0.01、τ_E の scale = 1.0 秒（`stage_b_common.py`）。
- 段階A は推定器そのものの検証（合成データからのパラメータ回収
  3 件成功）であり、実データの適合ではない。
- 段階B／D の適合系は変種C（ast24c、81 天体、太陽 J2／LT オン）で、
  段階D は小惑星構成 A／B／C の 3 構成で同じ 18 パラメータを動かした。
- 検証区分: TEXT_VERIFIED（定義コードと報告書を直読）。

### V-16 実験変種でのみ使われた追加 GM（製品不採用）

- 除外 6 天体（製品では GM 文献値なしとして不採用だったもの）:
  段階D の変種 A／B とフェーズ4 実験でのみ、DE430/431 公表採用値と
  される GM を使用。値（km³/s²、`precision/asteroid_ic_ext_j2000.npz`
  の `gm6_km3_s2`）: 5 Astraea 0.168126 / 12 Victoria 0.086637 /
  13 Egeria 0.805931 / 14 Irene 0.493624 / 45 Eugenia 0.37788 /
  48 Doris 1.135159。検証区分: 値は TEXT_VERIFIED（npz 直読）、
  「DE430/431 由来」の来歴は CITATION_ONLY（§5 U-6）。
- 小惑星プール 34 天体（変種 B = ast64 の追加分）: 候補プール 71 天体
  （`precision/asteroid_pool.py` が SBDB／Baer & Chesley 2017／
  Carry 2012 から構築、GM 下限 0.30 km³/s²）から感度上位 34 を選択。
  個別値は `precision/asteroid_ic_ext_j2000.npz` の `pool_gm_km3_s2` と
  `asteroid_pool.json` に格納。本棚卸しでは個別値を開いていない
  （一括 CITATION_ONLY、§5 U-10）。
- M3 実験の重力場拡張係数（次数 5・6）: `precision/moon_m3_coeffs.json`
  に地球・月の拡張係数を格納し、次数 6 対応 JIT で試験した。
  結論は「高次場は月の残差の主因ではない」で不採用。

---

## 2. 関数（力モデル・力学の実装）

実装の正本は `src/.../ephemeris/dynamics2.py`（純 Python）と、その
演算順序・定数をそのまま写した Numba 版 `lab/nbody/rhs_jit/rhs_jit.py`。
生成は JIT 版を使う。Ver1 では更に `precision/planet_physics.py` の
太陽 J2／LT を加える（`v6_run.py` の `make_rhs_b(gm, j2_on=True, lt_on=True)`）。

### F-01 ニュートン全ペア重力

- 実装: `dynamics2.eih_accelerations()` 内のニュートン部、および
  `rhs_jit._eih_accelerations()`／`_newton_accelerations()`。
- 形: a_i = −Σ_{j≠i} μ_j · r_ij / |r_ij|³（r_ij = x_i − x_j）。
  全天体ペア（小惑星同士・KBO・リング点を含む）に適用し、反作用は
  対称に厳密に入る。ポテンシャル U_i = Σ μ_k/r_ik も同時に計算し
  F-03 が使う。
- 検証区分: TEXT_VERIFIED。

### F-02 簡約 1PN（v1 物理、現行生成では不使用）

- 実装: `src/.../ephemeris/dynamics.py` の `accelerations()`、
  原型は `lab/nbody/nbody_core.py`。
- 形: 各ペアについて相手質量 μ_j を支配源とするテスト粒子 1PN
  a_i += μ_j/(c²|r|³) · [ (4μ_j/|r| − v²) r + 4 (r·v) v ]。
- 扱い: v2（F-03）の導入で置き換えられた。`dynamics2` の
  `cfg.eih=False` 経路のフォールバックとして残るが、rhs_jit の
  ビルダは eih=False の場合「簡約 1PN でなくニュートンになる」と
  明記しており、生成では eih=True のみ使用。
- 検証区分: TEXT_VERIFIED。

### F-03 完全 EIH 1PN

- 実装: `dynamics2.eih_accelerations()`、`rhs_jit._eih_accelerations()`。
- 形（コード冒頭の記号定義どおり）:
  a_i = −Σ_j μ_j n_ij/r_ij² · [1 + S_ij/c²]
        + (1/c²) Σ_j μ_j/r_ij² · [n_ij·(4v_i − 3v_j)] (v_i − v_j)
        + (7/2c²) Σ_j μ_j a_j^N / r_ij、
  S_ij = v_i² + 2v_j² − 4 v_i·v_j − (3/2)(n_ij·v_j)²
         − 4U_i − U_j + (1/2)(x_j − x_i)·a_j^N。
  右辺の他天体加速度 a_j にはニュートン加速度 a^N を代入（誤差 O(c⁻⁴)）。
- 来歴: Standish & Williams, "Orbital Ephemerides of the Sun, Moon,
  and Planets"（Explanatory Supplement to the Astronomical Almanac,
  ch. 8）の重心系・調和座標の標準形。原典は Einstein, Infeld &
  Hoffmann 1938, Ann. Math. 39:65。
- 検証区分: 実装は TEXT_VERIFIED。原典との式の照合は文書の
  引用に基づくため CITATION_ONLY。

### F-04 球面調和重力場（地球・月）

- 実装: `dynamics2.harmonic_acceleration()` /
  `harmonic_potential()`、`rhs_jit._harmonic_acceleration()`。
  非正規化ルジャンドル関数 P_nm の次数 4 までの明示式
  （`_legendre_p_and_dpdu()`）を使う。
- 形: U = (μ/r) Σ_n (ae/r)ⁿ Σ_m P_nm(sinφ) [C_nm cos mλ + S_nm sin mλ]、
  加速度は +∇U。係数は V-05／V-06／V-07。
- 適用: 地球場 → 月と太陽へ（反作用は地球へ質量比で）。
  月場 → 地球へ（反作用は月へ）。月の姿勢は F-06、地球の姿勢は F-05。
- 実験拡張: precision の M3 では次数 6 まで拡張した JIT
  （`moon_m3_jit.py`、係数は V-16）を試験し不採用。
- 検証区分: TEXT_VERIFIED。

### F-05 地球の姿勢（歳差 + 地球回転角）

- 実装: `dynamics2.precession_matrix_np()` /
  `earth_rotation_matrix()`、rhs_jit の `_precession_matrix()` /
  `_earth_rotation_matrix()`。
- 構成: IAU 2006 (P03) Fukushima–Williams 角度（γ̄, φ̄, ψ̄, ε_A の
  6 次多項式、C-12）で CIP 方向を決め、子午線は地球回転角 ERA
  （C-10）で測る。UT1 は F-11 の ΔT 近似で代用。極運動・章動は
  含まない（平均極近似）。
- 検証区分: TEXT_VERIFIED。

### F-06 月の姿勢（IAU WGCCRE 回転要素）

- 実装: `dynamics2.moon_rotation_elements()` /
  `moon_rotation_matrix()`、rhs_jit の `_moon_rotation_matrix()`。
- 構成: α0 = 269.9949 − 0.0031T + Σ a_k sin(E_k)、
  δ0 = 66.5392 + 0.0130T + Σ b_k cos(E_k)、
  W = 38.3213 + 13.17635815 d + Σ w_k sin(E_k)（度）。
  周期項は 13 項（E1〜E13、`_MOON_E_TERMS` と各係数表）。
- 来歴: Archinal et al. 2011, Celest. Mech. Dyn. Astr. 109:101
  （IAU WGCCRE 2009 報告 Table 3）。平均回転系の運動学的モデルで、
  DE440 の積分された秤動とは一致しない。GRGM900C 係数の主軸系との
  差（分角級）は近似誤差として残る（`dynamics2.py` 冒頭に明記）。
- 検証区分: 実装は TEXT_VERIFIED、原典は CITATION_ONLY。
  ※ 文書側の「DE440 PA 姿勢を使う」という記述との関係は §6 の I-6。

### F-07 地球の固体潮汐（次数 2、定時間遅れ）

- 実装: `dynamics2._earth_tide_accelerations()` /
  `_tide_bulge_acceleration()`、rhs_jit の `_tide_bulge()` と潮汐部。
- 形: 起潮天体（月・太陽）の方向へ、遅延評価した方向 d_ret を使い
  U = k2 · μ_b · ae⁵ / (|d|³ |r|³) · P2(cosγ) の勾配を取る。
  遅延は固定系での見かけ速度で d_bf − v_bf · τ_E と線形に評価する。
  被作用天体は月と太陽、反作用は地球へ質量比で入れる。
- パラメータ: k2 = V-10、τ_E = V-08。
- 検証区分: TEXT_VERIFIED。

### F-08 月の潮汐（地球起潮）

- 実装: `dynamics2._moon_tide_accelerations()`、rhs_jit の月潮汐部。
- 形: F-07 と同じ膨らみポテンシャルの勾配。起潮天体は地球、
  被作用は地球自身（月の膨らみが地球を引く）と月への反作用。
  τ_M = 0 のため遅延評価は恒等（コードは τ_M ≠ 0 の経路も持つ）。
- パラメータ: k2 = V-11、τ_M = V-09。
- 検証区分: TEXT_VERIFIED。

### F-09 太陽 J2（Ver1 で追加）

- 実装: `precision/planet_physics.py` の `sun_j2_acc()`。
- 形: 扁平体の標準式。r を太陽からの相対位置、s = (r·軸)/|r| として
  a = coef·[ (3/2)(5s² − 1) r − 3 s |r| 軸 ]、
  coef = μ_sun · J2 · R² / |r|⁵。反作用は太陽へ正確に対称に入れる。
- パラメータ: V-12。検証区分: TEXT_VERIFIED。

### F-10 太陽 Lense–Thirring（Ver1 で追加）

- 実装: `planet_physics.py` の `sun_lt_acc()`。
- 形: a = (2 / (c² r³)) [ 3 (s·r̂)(r̂×v) − s×v ]、ただし
  s = G·S ベクトル（`svec = gs × 単位軸`、gs = GM_sun × MOISUN
  × R_sun² × Ω_sun）。**式の訂正（EVP/1-20261209-285-R §3）**:
  スピンの大きさを括弧の外へ出す書き方では括弧内は単位軸を
  使わなければならず、初版の混在した書き方は誤り。コードは
  括弧内で s ベクトルをそのまま使う。またコードコメントの
  G·S の単位（AU³/day）は、構成（GM × 無次元慣性係数 × R² × ω）
  からは **AU⁵/day³** が正しい（コメントへの指摘であり、力の
  実装を変更する根拠にはならない）。
  太陽自身には入れない（スピンを固定した外部場として扱う、
  DE440 型の取扱いと docstring に明記）。点質量 EIH にスピン項は
  含まれないため二重計上はない（同 docstring で確認済みとされる）。
- パラメータ: V-13。検証区分: TEXT_VERIFIED。

### F-11 ΔT の長期放物線近似

- 実装: `dynamics2._delta_t_parabola_seconds()`。
- 形: ΔT = −20 + 32·u² [秒]、u = (年 − 1820)/100
  （Morrison & Stephenson の二次式）。ERA の引数 UT1 の代用にのみ
  使われ、帯状項には影響せず扇状項への影響は係数比の水準で
  無視できると文書化されている。
- 検証区分: TEXT_VERIFIED。

### F-12 地球‐月相対座標への定式化変換

- 実装: `planet_physics.make_rhs_b()` / `to_b_state()`、
  rhs_jit の `_rhs_b_jit()`、v6 の `b_to_ssb_state()`。
- 内容: 積分変数を「地球‐月重心の SSB 状態」と「月の地球相対状態
  (r, u)」に組み替える。他天体は SSB 状態のまま。力の評価は元の
  配置へ復元してから行うため、力モデル自体は変えない
  （変換は誤差制御の掛かり方だけを変える）。
  復元: 地球 = 重心 − fm·r、月 = 重心 + fe·r
  （fe, fm は地球・月の質量分率）。
- 検証区分: TEXT_VERIFIED。v6 世代にあった復元の誤記は §6 の I-9。

### F-13 エネルギー診断（力学ではなく保存量の監視）

- 実装: `dynamics.total_energy()`、`v6_run.newton_energy()`。
  ニュートン全エネルギー（運動＋ポテンシャル）を生成の前後で
  比較し、相対ドリフトを記録する診断関数。力には影響しない。
  **注記（EVP/1-20261209-285-R §3）**: この診断量はニュートン
  重力のみのエネルギーであり、1PN・潮汐・重力場を含む完全な
  実装系の保存量を表すものではない。
- 検証区分: TEXT_VERIFIED。Ver1 の記録値の扱いは §6 の I-9。

### F-14 小惑星初期状態の導出（ケプラー要素 → 状態ベクトル）

- 実装: `final/asteroid_ic.py`、KBO は `precision/planet_kbo_fetch.py` 系。
- 内容: 接線要素からケプラー方程式を解いて状態ベクトル化し、
  黄道→赤道回転（ε_A(J2000)、C-08）と太陽の SSB 状態で重心系へ移し、
  主天体と一緒に本モデルの重力場で元期から J2000 へ逆伝播する。
  逆伝播の往復閉合誤差は最大 0.0004 km（`PROVENANCE.md` §2.5）。
- 検証区分: 手順は TEXT_VERIFIED。

---

## 3. 定数

### C-01 天文単位 AU

- 値: **149597870.7 km**（正確値）。定義箇所: `model.py` の `AU_KM`。
- 来歴: IAU 2012 で定義された正確値。検証区分: TEXT_VERIFIED。

### C-02 光速 c

- 値: **299792.458 km/s**（SI 定義値）。コードでは AU/day へ換算した
  `C_AU_DAY = 299792.458 × 86400.0 / 149597870.7 = 173.1446326742403`
  AU/day を使う。定義箇所: `src/.../ephemeris/dynamics.py` の
  `C_AU_DAY`（nbody_core.py にも同式）。EIH・簡約 1PN・LT の
  c² の分母は全てこの値。
- 検証区分: TEXT_VERIFIED。

### C-03 1 日の秒数

- 値: 86400.0 秒。定義箇所: `model.py` の `DAY_S`。GM の単位換算
  （§4）と τ（秒→日換算）に使う。検証区分: TEXT_VERIFIED。

### C-04 万有引力定数 G

- **力学の本体では使われていない。** モデルは全て GM（μ）の形で
  扱い、G と質量を分離しない。これは暦計算の標準的な作法どおり。
- 唯一の出現: `lab/nbody/precision/asteroid_pool.py` の
  `G_KM = 6.67428e-20` km³ kg⁻¹ s⁻²。Carry 2012 の
  質量（kg）から GM へ換算するためだけに使い、フェーズ3 の候補
  プール構築（実験系）に限る。Ver1 の製品経路には入らない。
  **帰属の訂正（EVP/1-20261209-285-R §3）**: この値は CODATA 2006
  の推奨値（6.67428(67)e-11 m³ kg⁻¹ s⁻²）と一致する。初版の
  「CODATA 2010」の帰属は誤り。`asteroid_pool.py` への実際の
  採用元（どの資料から転記したか）は追えず **UNKNOWN**。
- 検証区分: TEXT_VERIFIED。

### C-05 ガウス重力定数 k

- **不使用。** リポジトリ全体（生成系・製品側）を検索し、
  0.01720209895 の出現は無いことを確認した。検証区分: TEXT_VERIFIED
  （不存在の確認）。

### C-06 元期 J2000.0

- 値: JD 2451545.0 TDB（= 2000-01-01 12:00 TDB）。
  定義箇所: `model.py` の `EPOCH_JD_TDB`。積分はこの元期から
  順・逆の両方向へ、方向ごとに再開なしの連続積分。
- 検証区分: TEXT_VERIFIED。

### C-07 収録範囲と正式検証期間

- 係数データの収録範囲: JD 2378497.0 〜 2597649.0 TDB
  （1800-01-01 12:00 〜 2400-01-08 12:00、`model.py` の
  `RANGE_START_JD_TDB` / `RANGE_END_JD_TDB`）。
- Ver1 の製品検証で使った正式期間は別に [JD 2378496.5, JD 2597641.5)
  = [1800-01-01, 2400-01-01) TDB（暦日境界 calendar-regions/1、
  `fit/calendar_regions.py`）。両者は別の量なので混同しないこと。
- 検証区分: TEXT_VERIFIED。

### C-08 J2000.0 の平均黄道傾斜角 ε_A

- 値: **84381.406 秒角**。定義箇所: `model.py` の
  `OBLIQUITY_J2000_ARCSEC`。来歴: IAU 2006。
  用途: 提供側の黄経・黄緯への回転、小惑星要素の黄道→赤道回転、
  リング状態の黄道→赤道回転。
- 検証区分: TEXT_VERIFIED。

### C-09 ṅ アンカー（較正の目標値）

- 値: **−25.82 ± 0.13 ″/cy²**（月の平均黄経の潮汐加速度）。
  定義箇所: `dynamics2.py` の `NDOT_ANCHOR_ARCSEC_PER_CY2` /
  `NDOT_ANCHOR_SIGMA`。
- 来歴: Williams, Turyshev & Boggs 2014（LLR 43 年・DE430 解）。
  τ_E（V-08）の較正はこの値への一致で決まる。
- 検証区分: 値は TEXT_VERIFIED、原典は CITATION_ONLY。

### C-10 地球回転角 ERA の係数と地球自転角速度

- ERA = 2π × (0.7790572732640 + 1.00273781191135448 × d)
  （d は UT1 の J2000 からの日数）。定義箇所: `dynamics2.py` の
  `earth_rotation_matrix()`、rhs_jit の `_earth_rotation_matrix()`。
- 地球自転角速度: `EARTH_SPIN_RAD_PER_DAY = 2π × 1.00273781191135448`
  rad/day（潮汐の固定系見かけ速度に使用）。
- 来歴: IAU 2006 の ERA 定義式。検証区分: TEXT_VERIFIED（値）、
  来歴 CITATION_ONLY。

### C-11 月回転要素の基礎値（WGCCRE）

- α0 基礎値 269.9949°、変化率 −0.0031°/世紀。
  δ0 基礎値 66.5392°、変化率 +0.0130°/世紀。
  W 基礎値 38.3213°、変化率 13.17635815°/日
  （`MOON_W_RATE_RAD_PER_DAY` としても保持）。
  周期項 13 項の振幅表は F-06 の実装内に固定値として格納。
- 来歴: Archinal et al. 2011 Table 3。検証区分: TEXT_VERIFIED（値）、
  来歴 CITATION_ONLY。

### C-12 IAU 2006 歳差多項式係数（Fukushima–Williams）

- 定義箇所: `dynamics2.py` の `_FW_GAMMA` / `_FW_PHI` / `_FW_PSI` /
  `_EPSA`（各 6 係数、秒角、引数はユリウス世紀）。
  γ̄: (−0.052928, 10.556378, 0.4932044, −0.00031238, −0.000002788, 0.0000000260)
  φ̄: (84381.412819, −46.811016, 0.0511268, 0.00053289, −0.000000440, −0.0000000176)
  ψ̄: (−0.041775, 5038.481484, 1.5584175, −0.00018522, −0.000026452, −0.0000000148)
  ε_A: (84381.406, −46.836769, −0.0001831, 0.00200340, −0.000000576, −0.0000000434)
- 来歴: IAU 2006 (P03)、SOFA `iauPfw06` と同一（コード注記）。
  `frames/precession.py` の係数と同一であることもコード注記で担保。
- 検証区分: TEXT_VERIFIED（値）。

### C-13 太陽の極軸方向

- 値: α0 = 286.13°、δ0 = +63.87°。定義箇所: `planet_physics.py`
  の `SUN_AXIS` 構成部。来歴: IAU WGCCRE 公表値。
  太陽 J2（F-09）と LT（F-10）の軸として使う。
- 検証区分: TEXT_VERIFIED（値）、来歴 CITATION_ONLY。

### C-14 角度換算係数（診断用）

- 値: 206264.80624709636 秒角/rad。出現箇所: `calibrate_tau.py`、
  `diag_ndot_residual.py`、各 `build_product*.py`、検証系。
  物理モデルではなく測定・診断の換算にのみ使う。
- 検証区分: TEXT_VERIFIED。

### C-15 時間の数え方の換算値

- ユリウス世紀 = 36525 日（歳差・月要素の多項式引数）。
- 年 = 365.25 日（係数変化率の適用年数、ΔT 近似の年換算）。
- いずれも暦の規約値で、力学の定数ではないが固定値として
  コード各所に現れるためここに置く。検証区分: TEXT_VERIFIED。

### C-16 数値条件（物理定数ではないが仕様として固定された値）

- 積分器: DOP853、**条件A: rtol = 3e-14 / atol = 1e-15**
  （`model.py` の `INTEGRATOR_RTOL` / `INTEGRATOR_ATOL`、
  生成系の各所で同一値）。方向ごとに再開なし連続積分が必須条件。
- Chebyshev 次数: 13（`model.py` の `CHEBYSHEV_DEGREE`）。
- 区間長（Ver1 の正本は `v6_run.py` の `SEGMENT_DAYS_V6`）:
  太陽 32 日 / 水星 2 日 / 金星 8 日 / 地球 8 日 / 月 4 日 /
  火星系重心 16 日 / 木星 64 日 / 土星 96 日 / 天王星 128 日 /
  海王星 192 日 / 冥王星系重心 128 日。
- 補間誤差の作業予算（Ver1）: 惑星 0.001 秒角 / 月 0.1 秒角
  （EVP-242 の目標設定。実測は未達の天体があり実測値のまま公表済み）。
- 検証区分: TEXT_VERIFIED。`model.py` 側の区間長が古い件は §6 の I-8。

---

## 4. 単位系と変換

- **力学の単位系**: 長さ AU、時間 日、GM は AU³/day²。
  座標は太陽系重心（SSB）原点の ICRF（J2000 赤道座標）、時刻は TDB。
  積分変数だけ地球‐月部分を重心＋相対に組み替える（F-12）。
- **GM の換算点**: 格納値（km³/s²）→ 積分値（AU³/day²）の換算は
  `× DAY_S² / AU_KM³` で行う。出現箇所:
  `moon_common.load_gm()`、`v5_system.CONV`、
  `final/asteroid_ic.py` 系。リングと KBO の npz は最初から
  AU³/day² で格納されている（V-03／V-04）。
- **状態の換算点**: DE440・Horizons の状態（km、km/s）は
  AU_KM で割って AU、AU/day へ換算（`moon_common.load_initial_state()`、
  KBO 取得系）。速度の換算は明示すると
  **v[AU/day] = v[km/s] × 86400 / AU_KM**
  （EVP/1-20261209-285-R §3 の明記）。小惑星の接線要素は太陽中心・黄道 J2000 から
  ε_A 回転で赤道系へ移す（F-14）。
- **τ の換算**: τ_E／τ_M は秒で保持し、右辺では /86400 で日へ
  換算（rhs_jit ビルダの `tau_e_seconds / 86400.0`）。
- **重力場係数の換算**: GMAT `.cof` の完全正規化係数 → 非正規化は
  IERS TN36 式 (6.3) の N_nm（`inputs_v2/gravity.json` の
  `normalization` に式と検算値を記録）。コード内では非正規化値のみ使う。
- **時刻系の同一視**: 提供側の入力は TT（jd_tt）だが、|TT − TDB| ≦
  約 1.7 ms で黄経への影響が 0.001 秒角未満のため、仕様として
  同一視する（`MODEL_SPEC.md` §4）。光行差・章動・歳差は提供側では
  適用しない（frame = `j2000_mean_ecliptic`、幾何学位置）。
- **質量の換算（実験系のみ）**: Carry 2012 の質量（kg）→ GM は
  C-04 の G_KM で換算。Pitjeva & Pitjev 2018 の地球質量単位 → km³/s²
  は地球 GM 398600.435507 km³/s² で換算（V-03）。
- 検証区分: TEXT_VERIFIED。

---

## 5. UNKNOWN・未確認の一覧

| # | 項目 | 状態 |
|---|---|---|
| U-1 | 文書上の潮汐「実効パラメータ」k2⊕=0.299、Δt⊕=638.6 s、k2M=0.02416、τM=73.37 s の出所 | コード・較正記録・notes のどこにも対応物が無く**来歴 UNKNOWN**（§6 I-1） |
| U-2 | 文書上の太陽 J2 = 1.0e-7「IERS 2010」の原典 | コード値（header.440 の 2.196e-7）とは別物。1.0e-7 の原典照合は未実施で **UNVERIFIED**（§6 I-2） |
| U-3 | リング総質量「0.03 M_earth」の算出根拠 | 実値合計は 0.0224 M_earth（地球 GM 398600.435507 で換算）。0.03 の由来は資料で辿れず **UNKNOWN**（§6 I-7） |
| U-4 | τ_M の公表値 | 単独の公表定数は存在しないことをプロジェクト資料が明記（UNRESOLVED）。τ_M = 0 はプロジェクトの選択 |
| U-5 | 地球潮汐の時間遅れの公表値（単一定数として） | JPL の DE 解は帯域別 3 個の遅れを解く方式で単独定数は公表されていない（UNRESOLVED、`tides.json`） |
| U-6 | 除外 6 天体の GM「DE430/431 公表採用値」の転記元 | 値自体は npz で確認済みだが、原典ファイルとの直接照合は未実施（CITATION_ONLY） |
| U-7 | Ver1 生成ラン（Titan 実行）の実コードとリポジトリ内コードの同一性 | 4 日間スモークでの標本一致は記録されているが、生成ラン自体のコードハッシュ記録は無く **UNVERIFIED**。§6 の各不整合の「どちらが実態か」の判定はこの点に依存する |
| U-8 | 月姿勢の供給元（文書: DE440 PA／コード: IAU 要素） | U-7 と同じ理由で生成の実態は **UNVERIFIED**（§6 I-6） |
| U-9 | S_sun = 1.92e41 kg m²/s（文書値） | コードは MOISUN／OMGSUN から G·S を構成しており、SI 値そのものの原典照合は未実施（CITATION_ONLY） |
| U-10 | 小惑星プール 34 天体の個別 GM | `asteroid_pool.json` 等に格納されているが本棚卸しでは個別値を開いていない（一括 CITATION_ONLY） |
| U-11 | 地球重力場係数の全件照合 | dynamics2 の転記値と EGM96／IERS の原ファイルとの全件照合は未実施。月の (2,0) は gravity.json の検算値と一致を確認済み。地球 (2,0) は IERS 優先のため EGM96 由来値と異なることが文書化済み |

---

## 6. 気づいた不整合

いずれも「コード（一次資料）」と「文書」の食い違いである。
生成の実態がどちらかは U-7 の制約つきで、コードと生成メタデータ
（`generation_v6.json` の rhs 記録）と出荷文書 `SOURCES.md` が
互いに一致している側を、本棚卸しでは実態に近いと扱う。
**（証拠範囲の訂正、EVP/1-20261209-285-R §1）**: ただし生成
メタデータと出荷文書が数値を明記している範囲は項目ごとに異なる。
特に潮汐については τ_E = 641.6 s のみが明記であり、他の値まで
「メタデータで裏取りできた」とは扱わない（I-1 の訂正を参照）。

### I-1 潮汐パラメータ（文書 2 件が孤立）

- `MODEL_SPEC.md` §3 の Ver1 差分と `PROVENANCE_V6.md` の力モデル
  記述は、潮汐を「k2⊕=0.299、Δt⊕=638.6 s、k2M=0.02416、τM=73.37 s の
  現行較正値」とする。
- しかし生成コードの実値は k2⊕=0.29525（V-10）、τ_E=641.6 s（V-08）、
  k2M=0.024116（V-11）、τ_M=0（V-09）である。638.6／73.37／
  0.299／0.02416 の 4 値は、リポジトリ全体（コード・較正記録・
  notes）を検索してもこの 2 文書以外に出現しない（§5 U-1）。
- **証拠範囲の訂正（EVP/1-20261209-285-R §1）**: 初版の「出荷文書
  `SOURCES.md` と `generation_v6.json` の記録もコード側と一致する」
  は範囲を取りすぎていた。生成メタデータ（meta.physics）と
  SOURCES.md が数値を明記するのは、この 4 値のうち **τ_E = 641.6 s
  のみ**。残る 3 値（k2⊕、k2M、τ_M）の根拠はコード直読のみであり、
  生成メタデータによる裏付けはない。

### I-2 太陽 J2 の値

- `MODEL_SPEC.md` §3 と `PROVENANCE.md` §5 は「太陽 J2（1.0e-7、
  IERS 2010）」とするが、コードの実値は DE440 header.440 の
  2.1961391516529825e-07（V-12）で、`SOURCES.md` もコード側。
  1.0e-7 は桁は合うが値が約 2.2 倍違う。

### I-3 重力場の構成の記述

- `PROVENANCE_V6.md` は「地球 J2–J4・C22/S22 + 月 J2・C22」とするが、
  コードの実態は、地球 = 次数 4 までの**全項**（V-05）、
  月 = **帯状項のみ**（V-07）であり、月の C22 は zonal-only
  フィルタで除外されている。両方とも記述と実装が食い違う。

### I-4 実装されていない「月の永年加速度（ṅ 二次項）」

- `PROVENANCE_V6.md` の力モデル列挙には「月の永年加速度（ṅ 二次項）」
  が含まれるが、生成 RHS（dynamics2／rhs_jit／planet_physics）の
  どこにも明示の ṅ 項は実装されていない。二次の永年項は段階B で
  「残差に残る成分」として観測された量であり、力モデルの項ではない。

### I-5 max_step の記述

- `PROVENANCE_V6.md` は積分条件に「max_step=2 日」と記すが、
  `v6_run.py` の DOP853 生成に max_step の指定は無い
  （rtol／atol のみ）。他世代の生成コードには max_step を使う
  実験系があるが、v6 生成そのものには無い。

### I-6 月姿勢の供給元

- `MODEL_SPEC.md` §6 と `SOURCES.md` は「月の重力場と潮汐の評価では
  全評価時刻で DE440 の姿勢（PA 系）を使う」とするが、生成コードの
  姿勢は IAU WGCCRE 運動学要素（F-06）であり、DE440 PA 姿勢は
  実験2（`moon_diag/exp2_attitude.py`）で差し替え実験に使われた
  だけである。文書の記述は実験系の話を生成系へ混同した形に
  なっている（実態の最終判定は U-7／U-8）。

### I-7 リング総質量の表記

- 文書各所（`MODEL_SPEC.md` §2、`PROVENANCE_V6.md`、
  `PROVENANCE.md` §5）の「リング総質量 0.03 M_earth」は、
  header 実値の合計 8916.783 km³/s² = 0.0224 M_earth と一致しない。
  なお DE440 の KBO 総量（個別 30 + リング 36）は 0.0282 M_earth で
  あり、0.03 はこちらの丸めの可能性があるが、資料に算出根拠の
  記録は無い（§5 U-3）。

### I-8 model.py の区間長が v4 のまま

- `model.py` の `SEGMENT_DAYS` は v4 の値（水星 8 日・金星 16 日・
  地球 16 日・月 8 日・火星 32 日）のままだが、同ファイルの
  `MODEL_ID` は `nbody-cheb/6.0` になっている。Ver1 の区間長の
  正本は `v6_run.py` の `SEGMENT_DAYS_V6` と `generation_v6.json`
  の meta（C-16）。model.py の docstring も v4 の記述のまま。

### I-9 状態復元関数の誤記（解決済み・記録として残す）

- `v6_run.py` の `b_to_ssb_state()` で地球の速度の復元第 1 項が
  位置（pos_b）になっていた誤記が v6 世代にのみ存在した。
  2026-12-09 に修正済み。位置標本と製品データには影響なし。
  ただし生成記録の `newton_energy_rel_drift_diag`（44.29／43.10）は
  この誤りの下で計算された値で**無効**。各 JSON へ errata 注記が
  追記され、再計算は `v6/errata_energy_recompute.py` で実施済み
  （詳細は `PROVENANCE_V6.md` の訂正節）。

### I-10 EIH の適用範囲の表現

- `PROVENANCE_V6.md` は「完全 EIH 1PN（主天体間）」とするが、
  コードは EIH を全天体ペア（小惑星・KBO・リング点を含む）に
  適用する（`MODEL_SPEC.md` §3 の「全ペア」の記述が正確）。
  軽微な表現の不一致。

---

## 棚卸しの範囲外・限界

- 本目録は N 体生成系と製品暦モデルの物理に限る。占術側の計算
  （フレーム変換・歳差章動の提供側利用、ハウス計算等）や
  提供側プロバイダの内部（Chebyshev 評価＝Clenshaw 法など、
  力学ではない数値処理）は対象外とした。
- GM・係数の個別値のうち、原典ファイル（gm_de440.tpc、
  EGM96.cof、grgm900c.cof、header.440）とのバイトレベルの
  全件照合は行っていない。照合した範囲は各項目の検証区分に明記した。
- 段階B／D の適合結果の数値は各報告書（`fit/STAGE_B_REPORT.md`、
  `fit/STAGE_D_EM_REPORT.md`）からの引用であり、本棚卸しで
  再計算はしていない。
