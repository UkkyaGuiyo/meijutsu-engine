"""自前天文暦モデル (N 体積分 + Chebyshev 係数化) の固定仕様パラメータ。

v4 (nbody-cheb/4.0): v3 (nbody-cheb/3.0) と力モデル・初期条件・
定式化 (地球‐月相対座標版) は完全に同一で、生成積分の許容誤差を
条件A (rtol=3e-14 / atol=1e-15) に締めたもの。根拠は実験5・
実験6 (lab/nbody/moon_diag/REPORT_EXP5.md / REPORT_EXP6.md):
rtol=1e-13 では月の 600 年誤差の大半が積分器の数値ドリフト
だったことが解同士の差で確定し、条件Aでは順方向最大 14.90 秒角 /
逆方向 1800 年代最大 14.24 秒角で 600 年ゲート (最大 60 秒角
以下) を全面合格したため、v4 から月も製品データに収録する。
仕様の文章は MODEL_SPEC.md、データ来歴は PROVENANCE.md、
検証結果は lab/nbody/v4/validation_v4.json と
lab/nbody/v4/validation_product_v4.json を参照。

要点:
- 物理は dynamics2.py の構成: 完全な EIH 1PN、地球・月の重力場
  (次数 4、月は帯状項のみ)、地球・月の潮汐 (τ_E = 641.6 秒は
  ṅ = −25.82 "/cy² アンカーへの較正値)、小惑星 24 天体 (点質量)。
  周波数依存潮汐 (モデルF) は実験6 で改善が検出できず不採用。
- 火星・外惑星・冥王星は系重心を 1 点質量として積分し、GM は系重心の
  値 (系全体の GM) を使う。地球と月は分離し、個別 GM の合計が
  地球・月系重心 GM と正確に一致することを確認済み (監査の未解決
  事項 U-04 への回答。MODEL_SPEC.md §2)。
- 月は 600 年ゲート合格のため v4 から製品データに含める
  (MODEL_SPEC.md §9)。
"""
from __future__ import annotations

MODEL_ID = "nbody-cheb/4.0"

# 元期と収録範囲 (いずれも TDB のユリウス日)。
EPOCH_JD_TDB = 2451545.0        # J2000.0 = 2000-01-01 12:00 TDB
RANGE_START_JD_TDB = 2378497.0  # 1800-01-01 12:00 TDB
RANGE_END_JD_TDB = 2597649.0    # 2400-01-08 12:00 TDB (1800〜2399 年を全て含む)

AU_KM = 149597870.7             # IAU 2012 で定義された正確値
DAY_S = 86400.0

# 積分する 11 天体。(内部キー, SPICE 対象 ID, GM の ID)
# GM は gm_de440.tpc の値 (km^3/s^2)。系重心には系重心の GM を使う。
INTEGRATION_BODIES: tuple[tuple[str, int, int], ...] = (
    ("sun", 10, 10),
    ("mercury", 199, 199),
    ("venus", 299, 299),
    ("earth", 399, 399),
    ("moon", 301, 301),
    ("mars_barycenter", 4, 4),
    ("jupiter_barycenter", 5, 5),
    ("saturn_barycenter", 6, 6),
    ("uranus_barycenter", 7, 7),
    ("neptune_barycenter", 8, 8),
    ("pluto_barycenter", 9, 9),
)

# gm_de440.tpc から転記した GM (km^3/s^2)。出典の詳細は PROVENANCE.md。
GM_KM3_S2: dict[int, float] = {
    10: 1.3271244004127942e11,
    199: 2.2031868551400003e04,
    299: 3.2485859200000000e05,
    399: 3.9860043550702266e05,
    301: 4.9028001184575496e03,
    4: 4.2828375815756102e04,
    5: 1.2671276409999998e08,
    6: 3.7940584841799997e07,
    7: 5.7945563999999985e06,
    8: 6.8365271005803989e06,
    9: 9.7550000000000000e02,
}

# 製品データに収録する天体 (月は v4 から収録する)。
PRODUCT_BODIES: tuple[str, ...] = (
    "sun",
    "mercury",
    "venus",
    "earth",
    "moon",
    "mars_barycenter",
    "jupiter_barycenter",
    "saturn_barycenter",
    "uranus_barycenter",
    "neptune_barycenter",
    "pluto_barycenter",
)

# Chebyshev 区間の長さ (日) と次数。天体ごとに固定。
SEGMENT_DAYS: dict[str, float] = {
    "sun": 32.0,
    "mercury": 8.0,
    "venus": 16.0,
    "earth": 16.0,
    "moon": 8.0,
    "mars_barycenter": 32.0,
    "jupiter_barycenter": 64.0,
    "saturn_barycenter": 96.0,
    "uranus_barycenter": 128.0,
    "neptune_barycenter": 192.0,
    "pluto_barycenter": 128.0,
}
CHEBYSHEV_DEGREE = 13

# 補間誤差の予算: 精度目標 (黄経 1 秒角) の 10 分の 1 (監査 #21 の条件)。
INTERPOLATION_BUDGET_ARCSEC = 0.1

# 積分する小惑星 (GM のある 24 天体)。(番号, 名前, GM km^3/s^2)
# 軌道要素と GM の出典は lab/nbody/inputs_v2/asteroids.json と
# DATA_NOTES.md。GM の無い 6 天体 (5 Astraea, 12 Victoria,
# 13 Egeria, 14 Irene, 45 Eugenia, 48 Doris) は質量を推測で
# 作らないため含めない。J2000 初期状態の導出は
# lab/nbody/final/asteroid_ic.py (元期 JD 2461200.5 の接線要素
# → 状態ベクトル → 主天体の重力場中で J2000 へ逆伝播)。
ASTEROID_GM_KM3_S2: tuple[tuple[int, str, float], ...] = (
    (1, "Ceres", 62.6284),
    (2, "Pallas", 13.63),
    (3, "Juno", 1.920570700202589),
    (4, "Vesta", 17.2882844),
    (6, "Hebe", 0.940931199892671),
    (7, "Iris", 1.1398723232184107),
    (8, "Flora", 0.6303840901960772),
    (9, "Metis", 0.5189056405614025),
    (10, "Hygiea", 5.625147645385229),
    (11, "Parthenope", 0.31850985609907057),
    (15, "Eunomia", 2.0230209871098284),
    (16, "Psyche", 1.601),
    (20, "Massalia", 0.32912685130237296),
    (29, "Amphitrite", 0.9250057070877176),
    (31, "Euphrosyne", 1.079371457703356),
    (52, "Europa", 2.6830359242821795),
    (65, "Cybele", 0.9381057563915913),
    (87, "Sylvia", 2.168232073699691),
    (88, "Thisbe", 1.1898077088121908),
    (107, "Camilla", 0.7475),
    (324, "Bamberga", 0.7989288890485021),
    (511, "Davida", 3.8944831481705644),
    (532, "Herculina", 2.282653968710006),
    (704, "Interamnia", 2.830409639329985),
)

# 積分器の設定 (MODEL_SPEC.md §5)。方向ごとに再開なしの連続
# 積分とする (第2段の測定で rtol=1e-12 は月に不足し、ブロック
# 再開は位相キックを注入することが判明したため)。v2・v3 は
# rtol=1e-13 / atol=1e-14 で生成したが、実験4〜6 で
# rtol=1e-13 では月の 600 年誤差の大半が積分器の数値ドリフト
# になることが分かり、v4 の生成 (lab/nbody/v4/v4_run.py) から
# 条件A (rtol=3e-14 / atol=1e-15) を生成条件とする。積分変数
# として地球‐月重心 + 相対状態を使う (定式化の詳細は
# MODEL_SPEC.md §5)。
INTEGRATOR_METHOD = "DOP853"
INTEGRATOR_RTOL = 3e-14
INTEGRATOR_ATOL = 1e-15

# 黄経・黄緯への回転に使う J2000.0 の平均黄道傾斜角 (IAU 2006)。
OBLIQUITY_J2000_ARCSEC = 84381.406
