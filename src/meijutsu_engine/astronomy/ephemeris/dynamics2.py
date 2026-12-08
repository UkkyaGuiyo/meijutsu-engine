"""N 体積分の右辺 v2 ― 月の物理モデル増強版 (生成時にのみ使う)。

v1 (`dynamics.py`、MODEL_SPEC.md §3 の「全ペアのニュートン重力 +
簡約 1PN」) の再現性は壊さず、本モジュールを別途追加する。v2 の物理:

1. 完全な EIH (Einstein–Infeld–Hoffmann) 1PN 方程式。
   式は Standish & Williams, "Orbital Ephemerides of the Sun, Moon,
   and Planets" (Explanatory Supplement to the Astronomical Almanac,
   ch. 8) に掲載された重心系・調和座標の標準形 (原典: Einstein,
   Infeld & Hoffmann 1938, Ann. Math. 39:65)。右辺に現れる他天体の
   加速度 a_B にはニュートン加速度を代入する (同書の実務上の扱い。
   誤差は O(c^-4))。簡約 1PN (v1) は本式のテスト粒子極限と一致する。
2. 地球の重力場 (次数 4 まで): 係数は `lab/nbody/inputs_v2/gravity.json`
   の IERS Conventions 2010 (TN36) Table 6.2 推奨セットを優先し、
   IERS が値を持たない (n,m) は同ファイルの EGM96 係数で補う
   (いずれも非正規化値、C20/C30/C40 には IERS Table 6.2 の永年
   変化率を適用)。自転軸は IAU 2006 歳差による CIP 方向、経度依存項
   の位相は地球回転角 ERA (UT1 は ΔT の長期放物線近似で代用する。
   ERA の絶対位相誤差は相対幾何で相殺され、帯状項には無関係で、
   扇状項への影響は係数比の水準で無視できる ― VALIDATION 参照)。
3. 月の重力場 (次数 4 まで): GRGM900C 低次係数 (gravity.json)。
   月の姿勢は IAU WGCCRE の月回転要素 (Archinal et al. 2011,
   Celest. Mech. Dyn. Astr. 109:101, Table 3: 極の赤経・赤緯と
   本初子午線角 W、E1〜E13 周期項つき) で近似する。これは平均
   赤道・平均回転系 (mean Earth / mean rotation frame) の運動学的
   モデルであり、DE440 の積分された秤動とは一致しない。また
   GRGM900C 係数は主軸 (principal axis) 系で与えられており、
   IAU 系との差 (分角級) は本近似の誤差として残る。
   【最終構成での扱い】経度依存項 (m>0) の位相は物理秤動で
   決まるが、上記の運動学モデルでは DE440 の秤動位相を再現
   できず、実測では含めると誤差が増えた (次数 2 全項で
   50 年最大 6.6→15.0 秒角。定数 W オフセット ±0.25〜1.0 度の
   走査でも改善せず)。このため最終構成では帯状項 (m=0、
   極方向のみに依存し秤動位相に依らない) のみを使う
   (ModelConfig.moon_zonal_only、既定 True。実測根拠は
   lab/nbody/diag_moonfield.py と報告書)。
4. 潮汐: 地球の固体潮汐 (次数 2 のみ)。月と太陽が起こす起潮
   ポテンシャルに実数 Love 数 k2 = 0.29525 (IERS TN36 Table 6.3
   公称値 m=0) で応答し、散逸は定時間遅れ τ_E で表す (複素 k の
   虚部は使わない ― 二重計上回避、`inputs_v2/tides.json` の設計)。
   τ_E は公表定数ではなく、月の平均黄経の潮汐加速度
   ṅ = −25.82 "/cy² (Williams, Turyshev & Boggs 2014) に合うよう
   積分側で較正するプロジェクト由来パラメータ。
   月の潮汐: 地球が月に起こす潮汐に k2_moon = 0.024116
   (GRGM900C 付随 .tide ファイル値)、τ_M = 0 (散逸なし) で応答。
5. 太陽の J2 は含めない (影響は月の 600 年誤差予算に対して
   無視できる水準と判断。報告書に明記)。

単位: AU・日・AU^3/day^2。座標: 太陽系重心を原点とする ICRF
(J2000 赤道座標)。時刻引数 t は元期 J2000.0 (JD 2451545.0 TDB)
からの経過日数。
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .dynamics import C_AU_DAY
from .model import AU_KM, EPOCH_JD_TDB

# ---------------------------------------------------------------------------
# 重力場係数 (非正規化 C, S)。出典: lab/nbody/inputs_v2/gravity.json
# (転記元と権利は同ディレクトリの DATA_NOTES.md)。
# 地球: IERS TN36 Table 6.2 の (2,0) (3,0) (4,0) (2,2) を優先し、
# それ以外は EGM96 ファイルセットの値。
# ---------------------------------------------------------------------------
EARTH_COEFFS_UNNORM: dict[tuple[int, int], tuple[float, float]] = {
    (2, 0): (-0.0010826358699107248, 0.0),            # IERS (zero-tide)
    (2, 1): (-2.414000000001367e-10, 1.5431000000044758e-09),  # EGM96
    (2, 2): (1.5746153429685825e-06, -9.038727867053735e-07),  # IERS
    (3, 0): (2.532410499800157e-06, 0.0),              # IERS
    (3, 1): (2.1926385291685853e-06, 2.6842489029677887e-07),  # EGM96
    (3, 2): (3.0898920688051086e-07, -2.1143761243734292e-07),
    (3, 3): (1.0054877806438434e-07, 1.972225590059065e-07),
    (4, 0): (1.6198977e-06, 0.0),                      # IERS
    (4, 1): (-5.087993604038327e-07, -4.491448728393361e-07),
    (4, 2): (7.841758598437623e-08, 1.4817786829561232e-07),
    (4, 3): (5.9209940262913216e-08, -1.2007766763362668e-08),
    (4, 4): (-3.984074117662744e-09, 6.525714253704298e-09),
}
# IERS Table 6.2 の永年変化率 (非正規化値へ換算済み、/年)。
EARTH_COEFF_RATES_UNNORM_PER_YEAR: dict[tuple[int, int], float] = {
    (2, 0): 2.5938388538997563e-11,
    (3, 0): 1.2964181424216494e-11,
    (4, 0): 1.4099999999999998e-11,
}
EARTH_AE_KM = 6378.1363  # IERS TN36 (EGM96 ファイルと同値)

MOON_COEFFS_UNNORM: dict[tuple[int, int], tuple[float, float]] = {
    (2, 0): (-0.00020322865242890958, 0.0),
    (2, 1): (-2.516914045131489e-10, 1.3856663491519669e-09),
    (2, 2): (2.2381540911723932e-05, 7.041382504599142e-11),
    (3, 0): (-8.459400788520972e-06, 0.0),
    (3, 1): (2.8480712749187343e-05, 5.8915887303990525e-06),
    (3, 2): (4.8405066688374205e-06, 1.6661554986120541e-06),
    (3, 3): (1.7117206310192537e-06, -2.4739424776913646e-07),
    (4, 0): (9.704368681998451e-06, 0.0),
    (4, 1): (-5.704874119191715e-06, 1.5789248532019865e-06),
    (4, 2): (-1.5912262444834951e-06, -1.5153875701437006e-06),
    (4, 3): (-8.067406268756344e-08, -8.034918648973909e-07),
    (4, 4): (-1.269207509863437e-07, 8.296359813456144e-08),
}
MOON_AE_KM = 1738.0  # GRGM900C 基準半径

# 潮汐パラメータ (出典: lab/nbody/inputs_v2/tides.json)。
EARTH_K2 = 0.29525        # IERS TN36 Table 6.3 公称値 (m=0、実数部)
MOON_K2 = 0.024116        # GMAT grgm900c.tide (GRGM900C と対の値)
# 月の平均黄経の潮汐加速度アンカー (Williams, Turyshev & Boggs 2014)。
NDOT_ANCHOR_ARCSEC_PER_CY2 = -25.82
NDOT_ANCHOR_SIGMA = 0.13

EARTH_SPIN_RAD_PER_DAY = 2.0 * math.pi * 1.00273781191135448  # ERA 変化率
MOON_W_RATE_RAD_PER_DAY = math.radians(13.17635815)           # dW/dd


@dataclass(frozen=True)
class ModelConfig:
    """v2 物理モデルの構成スイッチ。既定は最終構成 (全項入り)。"""

    eih: bool = True                    # 完全 EIH (False で v1 簡約 1PN)
    earth_field_degree: int = 4         # 0 で地球重力場なし
    earth_zonal_only: bool = False      # True で m=0 のみ
    earth_j2_rate: bool = True          # C20/C30/C40 の永年変化率
    moon_field_degree: int = 4          # 0 で月の重力場なし
    # 月場は帯状項 (m=0) のみを既定とする: 経度依存項は位相が月の
    # 物理秤動で決まるが、IAU 運動学級数では DE440 の秤動位相を
    # 再現できず、含めると誤差が増えることを実測で確認した
    # (lab/nbody/diag_moonfield.py、報告書 VALIDATION_MOON_600Y.md)。
    moon_zonal_only: bool = True
    tides: bool = True                  # 地球・月の潮汐
    tau_e_seconds: float = 0.0          # 地球潮汐の定時間遅れ (較正値)
    tau_m_seconds: float = 0.0          # 月潮汐の定時間遅れ (既定 0)
    # INTEGRATION_BODIES 順のインデックス (sun, ..., earth, moon, ...)
    sun_index: int = 0
    earth_index: int = 3
    moon_index: int = 4


FINAL_CONFIG_HINT = (
    "tau_e_seconds は較正で決まる。calibrate_tau.py の結果を入れること"
)


# ---------------------------------------------------------------------------
# 球面調和重力場 (非正規化、次数 4 までの明示式)
# ---------------------------------------------------------------------------

def _legendre_p_and_dpdu(u: float, s: float, max_degree: int):
    """非正規化ルジャンドル関数 P_nm(u) と dP_nm/du を返す。

    u = sinφ、s = cosφ = sqrt(1-u^2)。戻り値は dict[(n,m)]。
    """
    p: dict[tuple[int, int], float] = {}
    d: dict[tuple[int, int], float] = {}
    p[(0, 0)] = 1.0
    d[(0, 0)] = 0.0
    if max_degree >= 1:
        p[(1, 0)] = u
        d[(1, 0)] = 1.0
        p[(1, 1)] = s
        d[(1, 1)] = -u / s if s > 0.0 else 0.0
    if max_degree >= 2:
        p[(2, 0)] = 0.5 * (3.0 * u * u - 1.0)
        d[(2, 0)] = 3.0 * u
        p[(2, 1)] = 3.0 * u * s
        d[(2, 1)] = 3.0 * (s - u * u / s) if s > 0.0 else 0.0
        p[(2, 2)] = 3.0 * s * s
        d[(2, 2)] = -6.0 * u
    if max_degree >= 3:
        p[(3, 0)] = 0.5 * (5.0 * u ** 3 - 3.0 * u)
        d[(3, 0)] = 0.5 * (15.0 * u * u - 3.0)
        p[(3, 1)] = 1.5 * (5.0 * u * u - 1.0) * s
        d[(3, 1)] = 1.5 * (10.0 * u * s - (5.0 * u * u - 1.0) * u / s) \
            if s > 0.0 else 0.0
        p[(3, 2)] = 15.0 * u * s * s
        d[(3, 2)] = 15.0 * (s * s - 2.0 * u * u)
        p[(3, 3)] = 15.0 * s ** 3
        d[(3, 3)] = -45.0 * s * u
    if max_degree >= 4:
        p[(4, 0)] = 0.125 * (35.0 * u ** 4 - 30.0 * u * u + 3.0)
        d[(4, 0)] = 0.125 * (140.0 * u ** 3 - 60.0 * u)
        p[(4, 1)] = 2.5 * (7.0 * u ** 3 - 3.0 * u) * s
        d[(4, 1)] = 2.5 * ((21.0 * u * u - 3.0) * s
                           - (7.0 * u ** 3 - 3.0 * u) * u / s) \
            if s > 0.0 else 0.0
        p[(4, 2)] = 7.5 * (7.0 * u * u - 1.0) * s * s
        d[(4, 2)] = 7.5 * (14.0 * u * s * s
                           - 2.0 * u * (7.0 * u * u - 1.0))
        p[(4, 3)] = 105.0 * u * s ** 3
        d[(4, 3)] = 105.0 * (s ** 3 - 3.0 * u * u * s)
        p[(4, 4)] = 105.0 * s ** 4
        d[(4, 4)] = -420.0 * u * s * s
    return p, d


def harmonic_potential(r_bf, gm, ae, coeffs, max_degree):
    """重力ポテンシャル U (単極子を除く次数 2 以上) を返す。

    r_bf: 天体固定系での位置 (AU)。gm: AU^3/day^2。ae: AU。
    加速度は +∇U (U は GM/r 型の正符号ポテンシャル)。
    """
    x, y, z = float(r_bf[0]), float(r_bf[1]), float(r_bf[2])
    r = math.sqrt(x * x + y * y + z * z)
    u = z / r
    s = math.sqrt(max(0.0, 1.0 - u * u))
    lam = math.atan2(y, x)
    p, _d = _legendre_p_and_dpdu(u, s, max_degree)
    total = 0.0
    for n in range(2, max_degree + 1):
        rn = (ae / r) ** n
        for m in range(0, n + 1):
            c, sv = coeffs.get((n, m), (0.0, 0.0))
            if c == 0.0 and sv == 0.0:
                continue
            total += rn * p[(n, m)] * (c * math.cos(m * lam)
                                        + sv * math.sin(m * lam))
    return gm / r * total


def harmonic_acceleration(r_bf, gm, ae, coeffs, max_degree):
    """天体固定系での調和加速度 ∇U (AU/day^2) を numpy 配列で返す。"""
    x, y, z = float(r_bf[0]), float(r_bf[1]), float(r_bf[2])
    r = math.sqrt(x * x + y * y + z * z)
    u = z / r
    s = math.sqrt(max(0.0, 1.0 - u * u))
    lam = math.atan2(y, x)
    p, dpdu = _legendre_p_and_dpdu(u, s, max_degree)
    du_dr = 0.0   # Σ (n+1)(ae/r)^n P [C cos + S sin]
    du_dphi = 0.0  # Σ (ae/r)^n (dP/dφ) [C cos + S sin]、dP/dφ = s*dP/du
    du_dlam = 0.0  # Σ (ae/r)^n P m [-C sin + S cos]
    for n in range(2, max_degree + 1):
        rn = (ae / r) ** n
        for m in range(0, n + 1):
            c, sv = coeffs.get((n, m), (0.0, 0.0))
            if c == 0.0 and sv == 0.0:
                continue
            cs = c * math.cos(m * lam) + sv * math.sin(m * lam)
            du_dr += (n + 1) * rn * p[(n, m)] * cs
            du_dphi += rn * (s * dpdu[(n, m)]) * cs
            if m:
                du_dlam += rn * p[(n, m)] * m * (
                    -c * math.sin(m * lam) + sv * math.cos(m * lam))
    # 球座標の単位ベクトル (φ は緯度)
    cf, sf = s, u
    cl, sl = math.cos(lam), math.sin(lam)
    r_hat = (cf * cl, cf * sl, sf)
    phi_hat = (-sf * cl, -sf * sl, cf)
    lam_hat = (-sl, cl, 0.0)
    a_r = -gm / (r * r) * du_dr
    a_phi = gm / (r * r) * du_dphi
    a_lam = gm / (r * r) * du_dlam / s if s > 1e-12 else 0.0
    return np.array([
        a_r * r_hat[0] + a_phi * phi_hat[0] + a_lam * lam_hat[0],
        a_r * r_hat[1] + a_phi * phi_hat[1] + a_lam * lam_hat[1],
        a_r * r_hat[2] + a_phi * phi_hat[2] + a_lam * lam_hat[2],
    ])


# ---------------------------------------------------------------------------
# 姿勢: 地球 (IAU 2006 歳差 + ERA) と月 (IAU WGCCRE 回転要素)
# 行列 M は「慣性系 (J2000) → 天体固定系」の回転で、行ベクトルが
# 天体固定系の基底ベクトル (慣性系成分) である。
# ---------------------------------------------------------------------------

# IAU 2006 (P03) Fukushima–Williams 角度の多項式係数 (秒角)。
# frames/precession.py の _FW_*_COEFFS と同一 (出典: SOFA iauPfw06)。
_FW_GAMMA = (-0.052928, 10.556378, 0.4932044, -0.00031238,
             -0.000002788, 0.0000000260)
_FW_PHI = (84381.412819, -46.811016, 0.0511268, 0.00053289,
           -0.000000440, -0.0000000176)
_FW_PSI = (-0.041775, 5038.481484, 1.5584175, -0.00018522,
           -0.000026452, -0.0000000148)
_EPSA = (84381.406, -46.836769, -0.0001831, 0.00200340,
         -0.000000576, -0.0000000434)
_DAS2R = math.pi / (180.0 * 3600.0)


def _poly(coeffs, t):
    v = 0.0
    for c in reversed(coeffs):
        v = v * t + c
    return v


def _rz_sofa(theta):
    c, s = math.cos(theta), math.sin(theta)
    return np.array([[c, s, 0.0], [-s, c, 0.0], [0.0, 0.0, 1.0]])


def _rx_sofa(theta):
    c, s = math.cos(theta), math.sin(theta)
    return np.array([[1.0, 0.0, 0.0], [0.0, c, s], [0.0, -s, c]])


def precession_matrix_np(jd_tdb):
    """IAU 2006 歳差行列 P (v_date = P · v_j2000) を numpy で返す。

    frames/precession.py の precession_matrix と同一構成
    (P = Rx(−ε_A)·Rz(−ψ̄)·Rx(φ̄)·Rz(γ̄))。単体テストで一致を照合する。
    """
    t = (jd_tdb - EPOCH_JD_TDB) / 36525.0
    gamma = _poly(_FW_GAMMA, t) * _DAS2R
    phi = _poly(_FW_PHI, t) * _DAS2R
    psi = _poly(_FW_PSI, t) * _DAS2R
    epsa = _poly(_EPSA, t) * _DAS2R
    return (_rx_sofa(-epsa) @ _rz_sofa(-psi)
            @ _rx_sofa(phi) @ _rz_sofa(gamma))


def _delta_t_parabola_seconds(jd_tdb):
    """ΔT の長期放物線近似 (Morrison & Stephenson の二次式)。

    ΔT = −20 + 32·u² [秒]、u = (年 − 1820)/100。1800〜2400 年で
    実値との差は最大でも数百秒級だが、ERA の絶対位相誤差は地球
    固定系の相対幾何 (潮汐・扇状項) では相殺され、帯状項には
    影響しないため、本モデルの誤差予算では許容できる。
    """
    year = 2000.0 + (jd_tdb - EPOCH_JD_TDB) / 365.25
    u = (year - 1820.0) / 100.0
    return -20.0 + 32.0 * u * u


def earth_rotation_matrix(jd_tdb):
    """慣性系 (J2000 平均赤道) → 地球固定系の回転行列 M_e を返す。

    構成: CIP 方向は IAU 2006 歳差行列の日付赤道 z 軸、子午線方向は
    地球回転角 ERA (IAU 2006 の定義式、引数 UT1 は ΔT 近似で代用)
    で日付赤道 x 軸から測る。極運動・章動は含まない (平均極近似)。
    """
    p_mat = precession_matrix_np(jd_tdb)
    pole = p_mat[2, :]                      # 日付赤道の北極 (J2000 成分)
    x_date = p_mat[0, :]                    # 日付赤道の x 軸方向
    jd_ut1 = jd_tdb - _delta_t_parabola_seconds(jd_tdb) / 86400.0
    d = jd_ut1 - EPOCH_JD_TDB
    era = 2.0 * math.pi * (0.7790572732640 + 1.00273781191135448 * d)
    y_date = np.cross(pole, x_date)
    greenwich = math.cos(era) * x_date + math.sin(era) * y_date
    y_bf = np.cross(pole, greenwich)
    return np.stack([greenwich, y_bf, pole])


# 月の IAU 回転要素 (Archinal et al. 2011, WGCCRE 2009 報告 Table 3)。
# α0 = 269.9949 − 0.0031T + Σ a_k sin(E_k)、
# δ0 = 66.5392 + 0.0130T + Σ b_k cos(E_k)、
# W  = 38.3213 + 13.17635815 d + Σ w_k sin(E_k)  [度]。
# E_k = e0_k + e1_k · d (d は J2000 からの日数、T はユリウス世紀)。
_MOON_E_TERMS = (  # (e0 [deg], e1 [deg/day])
    (125.045, -0.0529921), (250.089, -0.1059842), (260.008, 13.0120009),
    (176.625, 13.3407154), (357.529, 0.9856003), (311.589, 26.4057084),
    (134.963, 13.0649930), (276.617, 0.3287146), (34.226, 1.7484877),
    (15.134, 0.1589763), (119.743, 0.0036096), (239.961, 0.1643573),
    (25.053, 12.9590088),
)
_MOON_ALPHA_SIN = (-3.8787, -0.1204, 0.0700, -0.0172, 0.0, 0.0072,
                   0.0, 0.0, 0.0, -0.0052, 0.0, 0.0, 0.0043)
_MOON_DELTA_COS = (1.5419, 0.0239, -0.0278, 0.0068, 0.0, -0.0029,
                   0.0009, 0.0, 0.0, 0.0008, 0.0, 0.0, 0.0009)
_MOON_W_SIN = (3.5610, 0.1208, -0.0642, 0.0158, 0.0252, -0.0066,
               -0.0047, -0.0046, 0.0028, 0.0052, -0.0040, 0.0019, -0.0044)


def moon_rotation_elements(jd_tdb):
    """月の回転要素 (α0, δ0, W) をラジアンで返す。"""
    d = jd_tdb - EPOCH_JD_TDB
    t = d / 36525.0
    alpha = 269.9949 - 0.0031 * t
    delta = 66.5392 + 0.0130 * t
    w = 38.3213 + 13.17635815 * d
    for k, (e0, e1) in enumerate(_MOON_E_TERMS):
        e = math.radians(e0 + e1 * d)
        alpha += _MOON_ALPHA_SIN[k] * math.sin(e)
        delta += _MOON_DELTA_COS[k] * math.cos(e)
        w += _MOON_W_SIN[k] * math.sin(e)
    return math.radians(alpha), math.radians(delta), math.radians(w)


def moon_rotation_matrix(jd_tdb):
    """慣性系 (J2000) → 月固定系 (IAU 平均回転系) の回転行列 M_m。

    基底は IAU の定義どおり: z 軸 = 極方向 (α0, δ0)、x 軸 = 本初
    子午線方向 (黄道面との交点方向から W だけ極まわりに測る)。
    GRGM900C の主軸系との差は近似誤差として残る (モジュール冒頭)。
    """
    alpha, delta, w = moon_rotation_elements(jd_tdb)
    pole = np.array([math.cos(delta) * math.cos(alpha),
                     math.cos(delta) * math.sin(alpha),
                     math.sin(delta)])
    node = np.array([-math.sin(alpha), math.cos(alpha), 0.0])
    x_axis = math.cos(w) * node + math.sin(w) * np.cross(pole, node)
    y_axis = np.cross(pole, x_axis)
    return np.stack([x_axis, y_axis, pole])


# ---------------------------------------------------------------------------
# EIH 1PN (完全形)
# ---------------------------------------------------------------------------

def eih_accelerations(pos, vel, gm):
    """ニュートン + 完全 EIH 1PN 加速度 (AU/day^2)。

    記号: r_ij = x_i − x_j、n_ij = r_ij/|r_ij|、U_i = Σ_{k≠i} μ_k/r_ik。
    a_i = −Σ_j μ_j n_ij/r_ij² · [1 + S_ij/c²]
          + (1/c²) Σ_j μ_j/r_ij² · [n_ij·(4v_i − 3v_j)] (v_i − v_j)
          + (7/2c²) Σ_j μ_j a_j^N / r_ij
    S_ij = v_i² + 2v_j² − 4 v_i·v_j − (3/2)(n_ij·v_j)²
           − 4U_i − U_j + (1/2)(x_j − x_i)·a_j^N
    a^N はニュートン加速度 (右辺の a_j への代入、Standish & Williams)。
    """
    n = len(gm)
    r = pos[:, None, :] - pos[None, :, :]           # r[i,j] = x_i - x_j
    dist2 = np.einsum('ijk,ijk->ij', r, r)
    np.fill_diagonal(dist2, np.inf)
    dist = np.sqrt(dist2)
    inv_r = 1.0 / dist
    inv_r3 = inv_r / dist2
    n_hat = r * inv_r[:, :, None]

    # ニュートン加速度とポテンシャル U_i
    a_newton = -np.einsum('j,ij,ijk->ik', gm, inv_r3, r)
    pot = np.einsum('j,ij->i', gm, inv_r)           # U_i (対角は 0)

    v2 = np.einsum('ij,ij->i', vel, vel)
    vdot = vel @ vel.T                              # v_i · v_j
    ndotv_j = np.einsum('ijk,jk->ij', n_hat, vel)   # n_ij · v_j
    # (x_j - x_i) · a_j^N = -r_ij · a_j^N
    rdot_a_j = -np.einsum('ijk,jk->ij', r, a_newton)

    s_ij = (v2[:, None] + 2.0 * v2[None, :] - 4.0 * vdot
            - 1.5 * ndotv_j ** 2
            - 4.0 * pot[:, None] - pot[None, :]
            + 0.5 * rdot_a_j)
    c2 = C_AU_DAY ** 2
    # 方向項: −Σ_j μ_j n_ij/r_ij² · S_ij / c² (n_BA = −n_ij の向きに注意)
    acc = a_newton - np.einsum('j,ij,ij,ijk->ik', gm, inv_r / dist, s_ij,
                               n_hat) / c2
    # 速度結合項: (μ_j / r²) [n·(4v_i − 3v_j)] (v_i − v_j)
    w = 4.0 * vel[:, None, :] - 3.0 * vel[None, :, :]
    ndotw = np.einsum('ijk,ijk->ij', n_hat, w)
    vdiff = vel[:, None, :] - vel[None, :, :]
    acc += np.einsum('j,ij,ij,ijk->ik', gm, inv_r / dist, ndotw,
                     vdiff) / c2
    # (7/2c²) Σ_j μ_j a_j^N / r_ij
    acc += (3.5 / c2) * np.einsum('j,ij,jk->ik', gm, inv_r, a_newton)
    return acc


# ---------------------------------------------------------------------------
# 潮汐 (次数 2、定時間遅れ)
# ---------------------------------------------------------------------------

def _tide_bulge_acceleration(r_field_bf, d_ret_bf, gm_raiser, ae, k2):
    """膨らみポテンシャルの勾配 (天体固定系、AU/day^2)。

    U = k2 · μ_b · ae^5 / (|d|^3 |r|^3) · P2(cosγ)、
    cosγ = r̂ · d̂ (d は遅延評価した起潮天体の方向)。
    """
    r = float(np.linalg.norm(r_field_bf))
    d = float(np.linalg.norm(d_ret_bf))
    r_hat = r_field_bf / r
    d_hat = d_ret_bf / d
    cosg = float(r_hat @ d_hat)
    p2 = 1.5 * cosg * cosg - 0.5
    coef = k2 * gm_raiser * ae ** 5 / (d ** 3)
    # ∇U = coef · [ −3 r̂/r⁴ · P2 + (3 cosγ /r³) · (d̂ − cosγ r̂)/r ]
    grad = coef * (-3.0 * p2 * r_hat / r ** 4
                   + 3.0 * cosg * (d_hat - cosg * r_hat) / r ** 4)
    return grad


def _earth_tide_accelerations(pos, vel, gm, cfg: ModelConfig, jd_tdb,
                              m_e=None):
    """地球潮汐による加速度の寄与 (辞書: 天体 index → 加速度)。"""
    e, m, s = cfg.earth_index, cfg.moon_index, cfg.sun_index
    if m_e is None:
        m_e = earth_rotation_matrix(jd_tdb)
    ae = EARTH_AE_KM / AU_KM
    tau_days = cfg.tau_e_seconds / 86400.0
    out: dict[int, np.ndarray] = {}
    spin = np.array([0.0, 0.0, EARTH_SPIN_RAD_PER_DAY])
    for raiser in (m, s):
        d_in = pos[raiser] - pos[e]
        v_in = vel[raiser] - vel[e]
        d_bf = m_e @ d_in
        # 固定系での見かけ速度 (自転の寄与を差し引く)
        v_bf = m_e @ v_in - np.cross(spin, d_bf)
        d_ret = d_bf - v_bf * tau_days
        for field_body in (m, s):
            r_in = pos[field_body] - pos[e]
            r_bf = m_e @ r_in
            a_bf = _tide_bulge_acceleration(r_bf, d_ret, gm[raiser],
                                            ae, EARTH_K2)
            a_in = m_e.T @ a_bf
            out[field_body] = out.get(field_body, 0.0) + a_in
            # 反作用 (膨らみが起潮・被作用天体から受ける力の反対)
            out[e] = out.get(e, 0.0) - (gm[field_body] / gm[e]) * a_in
    return out


def _moon_tide_accelerations(pos, vel, gm, cfg: ModelConfig, jd_tdb,
                             m_m=None):
    """月の潮汐 (地球起潮) による加速度の寄与。τ_M = 0 が既定。"""
    e, m = cfg.earth_index, cfg.moon_index
    if m_m is None:
        m_m = moon_rotation_matrix(jd_tdb)
    ae = MOON_AE_KM / AU_KM
    tau_days = cfg.tau_m_seconds / 86400.0
    d_in = pos[e] - pos[m]
    v_in = vel[e] - vel[m]
    d_pa = m_m @ d_in
    if tau_days != 0.0:
        spin = np.array([0.0, 0.0, MOON_W_RATE_RAD_PER_DAY])
        v_pa = m_m @ v_in - np.cross(spin, d_pa)
        d_ret = d_pa - v_pa * tau_days
    else:
        d_ret = d_pa
    a_pa = _tide_bulge_acceleration(d_pa, d_ret, gm[e], ae, MOON_K2)
    a_in = m_m.T @ a_pa
    return {e: a_in, m: -(gm[e] / gm[m]) * a_in}


# ---------------------------------------------------------------------------
# 統合 RHS
# ---------------------------------------------------------------------------

def accelerations2(pos, vel, gm, jd_tdb, cfg: ModelConfig):
    """v2 加速度 (AU/day^2)。pos, vel: (N, 3)、gm: (N,)。"""
    if cfg.eih:
        acc = eih_accelerations(pos, vel, gm)
    else:
        from .dynamics import accelerations as _v1
        acc = _v1(pos, vel, gm, pn=True)

    e, m, s = cfg.earth_index, cfg.moon_index, cfg.sun_index
    need_earth_mat = cfg.earth_field_degree >= 2 or cfg.tides
    need_moon_mat = cfg.moon_field_degree >= 2 or cfg.tides
    m_e = earth_rotation_matrix(jd_tdb) if need_earth_mat else None
    m_m = moon_rotation_matrix(jd_tdb) if need_moon_mat else None

    # 地球の重力場 → 月 (と太陽) へ、反作用は地球へ
    if cfg.earth_field_degree >= 2:
        coeffs = dict(EARTH_COEFFS_UNNORM)
        if cfg.earth_zonal_only:
            coeffs = {k: v for k, v in coeffs.items() if k[1] == 0}
        if cfg.earth_j2_rate:
            years = (jd_tdb - EPOCH_JD_TDB) / 365.25
            for key, rate in EARTH_COEFF_RATES_UNNORM_PER_YEAR.items():
                if key in coeffs:
                    c, sv = coeffs[key]
                    coeffs[key] = (c + rate * years, sv)
        ae = EARTH_AE_KM / AU_KM
        for target in (m, s):
            r_in = pos[target] - pos[e]
            a_bf = harmonic_acceleration(m_e @ r_in, gm[e], ae, coeffs,
                                         cfg.earth_field_degree)
            a_in = m_e.T @ a_bf
            acc[target] += a_in
            acc[e] -= (gm[target] / gm[e]) * a_in

    # 月の重力場 → 地球へ、反作用は月へ
    if cfg.moon_field_degree >= 2:
        ae_m = MOON_AE_KM / AU_KM
        moon_coeffs = MOON_COEFFS_UNNORM
        if cfg.moon_zonal_only:
            moon_coeffs = {k: v for k, v in moon_coeffs.items()
                           if k[1] == 0}
        r_in = pos[e] - pos[m]
        a_pa = harmonic_acceleration(m_m @ r_in, gm[m], ae_m,
                                     moon_coeffs,
                                     cfg.moon_field_degree)
        a_in = m_m.T @ a_pa
        acc[e] += a_in
        acc[m] -= (gm[e] / gm[m]) * a_in

    # 潮汐
    if cfg.tides:
        for idx, a in _earth_tide_accelerations(
                pos, vel, gm, cfg, jd_tdb, m_e).items():
            acc[idx] += a
        for idx, a in _moon_tide_accelerations(
                pos, vel, gm, cfg, jd_tdb, m_m).items():
            acc[idx] += a
    return acc


def rhs2(t, y, gm, cfg: ModelConfig):
    """solve_ivp 用の右辺。t は J2000.0 からの経過日数 (TDB)。"""
    n = len(gm)
    pos = y[:3 * n].reshape(n, 3)
    vel = y[3 * n:].reshape(n, 3)
    acc = accelerations2(pos, vel, gm, EPOCH_JD_TDB + t, cfg)
    return np.concatenate([vel.ravel(), acc.ravel()])
