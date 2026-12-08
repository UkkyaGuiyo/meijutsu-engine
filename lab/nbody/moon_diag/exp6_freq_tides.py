"""実験6-2: 周波数依存潮汐の lab 版力モデル。

現行モデル (dynamics2) の地球固体潮汐は、実数 k2 = 0.29525 と
単一の定時間遅れ τ_E = 641.6s (LLR 公表アンカー ṅ = −25.82
"/cy² への較正値) で表される。本モジュールはこれを、DE440 の
公表モデル (Park et al. 2021, AJ 161:105, §3.3) の構造に沿って

- 帯の区別: 長周期 (m=0) / 日周 (m=1) / 半日周 (m=2) を
  地球固定系のフェーザで分離する (幾何は実位置から厳密に構成)。
- 分潮への分割: 各帯のフェーザを Doodson 分潮に配分する
  (相対位相は平均要素から厳密に、相対振幅は Doodson 展開の
  公表値を用いる)。月半日周 = M2 + N2 (Δ = −l)、太陽半日周 =
  S2 + K2 (Δ = +2h)、月日周 = O1 + K1 (Δ = +2s)、太陽日周 =
  P1 (帯全体)。
- 分潮ごとの位相遅れ ε_j: 海洋散逸の分潮別配分 (Wang et al.
  2012, Acta Oceanol. Sin. 31(4), T/P-J 高度計による全球散逸
  推定) から古典的関係 sin(2ε_j) ∝ D_j / (H_j² (Ω − ν_j)) で
  決める「形」に、IERS TN36 Table 6.3 の次数別非弾性 Love 数
  の虚部 (固体潮汐の遅れ) を加えたもの。全体の水準は単一の
  スケール係数 s で表し、s は LLR 公表アンカー ṅ のみに
  較正する (DE440 への直接フィットはしない)。
- 二遅延の分離: ε_j は「地球自転にかかる遅れ」と「起潮天体の
  軌道運動にかかる遅れ」の合成として解釈できる (報告書で
  DE440 形式への換算を示す)。実装は分潮ごとの ε_j を直接
  適用する形を取る。

振幅 |k2| は全分潮とも現行値 0.29525 に固定する (周波数依存性
の効果だけを分離するため)。m=0 帯は弾性 (遅れなし) とする
(帯状バルジは極軸まわりのトルクを持たず ṅ に寄与しない)。
月の潮汐は現行 (dynamics2、τ_M = 0) のまま。

単位と規約は dynamics2 と同一 (AU・日、ICRF、a = ∇U 規約)。
"""
import sys
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parents[1]
ROOT = LAB.parents[1]
DIAG = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))
sys.path.insert(0, str(LAB / "final"))
sys.path.insert(0, str(DIAG))
sys.path.insert(0, str(ROOT / "src"))

from meijutsu_engine.astronomy.ephemeris import dynamics2  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.dynamics2 import (  # noqa: E402
    EARTH_AE_KM, EARTH_K2, ModelConfig)
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    AU_KM, EPOCH_JD_TDB as EPOCH)

# ---------------------------------------------------------------------------
# 分潮テーブル
# H: Doodson 展開の振幅 (公表値、Cartwright-Tayler 系の相対振幅)
# D_TW: 海洋散逸 (Wang et al. 2012, TW)。8 分潮の合計 3.503 TW は
#       同論文の公表合計 3.5 TW と一致する。
# sigma: 地球固定系での角周波数 (rad/day)、period から算出。
# nu: バルジ図形の慣性系回転率 (rad/day)。m=2: Ω − σ/2、
#     m=1: Ω − σ (図形の慣性位相の進みから導出)。
# ---------------------------------------------------------------------------
OMEGA = 2.0 * np.pi * 1.00273781191135448  # 地球自転角速度 rad/day

CONSTITUENTS = {
    # name: (band m, raiser, H, D_TW, period_days)
    "M2": (2, "moon", 0.90800, 2.424, 0.5175250399),
    "N2": (2, "moon", 0.17388, 0.113, 0.5274310951),
    "S2": (2, "sun", 0.42239, 0.401, 0.5000000000),
    "K2": (2, "sun", 0.11493, 0.030, 0.4986342873),
    "O1": (1, "moon", 0.37689, 0.160, 1.0758059167),
    "K1": (1, "moon", 0.53055, 0.334, 0.9972695663),
    "P1": (1, "sun", 0.17545, 0.035, 1.0027379093),
}


def _sigma_nu(period_days, m):
    sigma = 2.0 * np.pi / period_days
    nu = OMEGA - sigma / 2.0 if m == 2 else OMEGA - sigma
    return sigma, nu


# IERS TN36 Table 6.3 非弾性 (k^(+)) の次数別虚部 → 固体の位相遅れ
SOLID_EPS_RAD = {
    1: np.arctan2(0.00144, 0.29830),   # m=1: 0.29830 − 0.00144i
    2: np.arctan2(0.00130, 0.30102),   # m=2: 0.30102 − 0.00130i
}


def shape_lags_rad():
    """分潮ごとの位相遅れの「形」ε_j^shape (rad) を返す。

    海洋部: sin(2ε_j) ∝ D_j / (H_j² (Ω − ν_j)) を M2 基準で
    相対化し、M2 の海洋遅れは現行モデル (τ_E = 641.6s) の
    M2 遅れ σ_M2·τ_E から固体部を差し引いた値に置く。
    固体部: IERS 次数別値を加える。全体の水準は較正スケール
    s (別途 ṅ アンカーで決定) を掛ける前の形である。
    """
    tau_e = 641.6
    eps_m2_total = _sigma_nu(CONSTITUENTS["M2"][4], 2)[0] * tau_e / 86400.0
    eps_m2_ocn = eps_m2_total - SOLID_EPS_RAD[2]
    sin2_m2 = np.sin(2.0 * eps_m2_ocn)
    ref = None
    vals = {}
    for name, (m, _r, h, d_tw, period) in CONSTITUENTS.items():
        sigma, nu = _sigma_nu(period, m)
        vals[name] = (m, sigma, nu, d_tw / (h * h * (OMEGA - nu)))
    ref = vals["M2"][3]
    out = {}
    for name, (m, sigma, nu, q) in vals.items():
        sin2 = sin2_m2 * (q / ref)
        eps_ocn = 0.5 * np.arcsin(np.clip(sin2, -1.0, 1.0))
        out[name] = {
            "band": m, "sigma_rad_day": sigma, "nu_rad_day": nu,
            "eps_ocn_rad": float(eps_ocn),
            "eps_solid_rad": float(SOLID_EPS_RAD[m]),
            "eps_shape_rad": float(eps_ocn + SOLID_EPS_RAD[m]),
            "tau_shape_s": float((eps_ocn + SOLID_EPS_RAD[m])
                                 / sigma * 86400.0),
        }
    return out


SHAPE = shape_lags_rad()


def mean_elements(jd_tdb):
    """平均要素 s (月の平均黄経), l (月の平均近点角), h (太陽の
    平均黄経) を返す (度)。Simon et al. / Meeus の多項式。
    分潮間の相対位相 Δ にのみ使う。"""
    T = (jd_tdb - EPOCH) / 36525.0
    s = (218.3164477 + 481267.88123421 * T - 0.0015786 * T ** 2
         + T ** 3 / 538841.0 - T ** 4 / 65194000.0)
    l = (134.9633964 + 477198.8675055 * T + 0.0087414 * T ** 2
         + T ** 3 / 69699.0 - T ** 4 / 14712000.0)
    h = (280.4664567 + 36000.76982779 * T + 0.0003032028 * T ** 2
         + T ** 3 / 58340288.0)
    return np.radians(s), np.radians(l), np.radians(h)


# 帯ごとの分潮分割: (基準分潮, [(分潮, Δ位相の種別)])
# Δ: N2 は M2 に対して −l、K2 は S2 に対して +2h、
# K1 は O1 に対して +2s (Doodson 引数の差から厳密)。
SPLITS = {
    ("moon", 2): ("M2", [("M2", "zero"), ("N2", "minus_l")]),
    ("sun", 2): ("S2", [("S2", "zero"), ("K2", "plus_2h")]),
    ("moon", 1): ("O1", [("O1", "zero"), ("K1", "plus_2s")]),
    ("sun", 1): ("P1", [("P1", "zero")]),
}


def _delta(kind, s, l, h):
    if kind == "zero":
        return 0.0
    if kind == "minus_l":
        return -l
    if kind == "plus_2h":
        return 2.0 * h
    if kind == "plus_2s":
        return 2.0 * s
    raise ValueError(kind)


def _band_response(g_phasor, raiser, m, jd_tdb, scale):
    """帯フェーザ G (複素) に分潮別遅れを適用した応答を返す。"""
    if m == 0 or scale == 0.0:
        # m=0 は弾性。scale=0 は全帯弾性 (較正の基準点)。
        if m == 0:
            return g_phasor
        # scale=0 でも分割はせず恒等 (弾性)
        return g_phasor
    key = (raiser, m)
    if key not in SPLITS:
        return g_phasor
    s, l, h = mean_elements(jd_tdb)
    _ref, members = SPLITS[key]
    # 符号規約: 本モジュールのフェーザ G ∝ e^{+imλ_b} は Doodson
    # 位相 θ_j に対して共役 (成分は e^{−iθ_j} で進む) ため、
    # 分割位相は e^{−iΔ_j}、遅れ因子は e^{+iε_j} となる
    # (遅延方向評価 d(t−τ) と等価であることは検証済み)。
    denom = 0.0 + 0.0j
    parts = []
    for name, dkind in members:
        w = CONSTITUENTS[name][2]
        ph = np.exp(-1j * _delta(dkind, s, l, h))
        denom += w * ph
        parts.append((name, w, ph))
    resp = 0.0 + 0.0j
    for name, w, ph in parts:
        a_j = g_phasor * (w * ph) / denom
        eps = scale * SHAPE[name]["eps_shape_rad"]
        resp += a_j * np.exp(1j * eps)
    return resp


def _p2m(m, sin_lat):
    """非正規化 P_2^m(sin δ)。"""
    c = np.sqrt(max(0.0, 1.0 - sin_lat * sin_lat))
    if m == 0:
        return 0.5 * (3.0 * sin_lat * sin_lat - 1.0)
    if m == 1:
        return 3.0 * sin_lat * c
    return 3.0 * c * c


def earth_tide_freq_accelerations(pos, vel, gm, cfg: ModelConfig,
                                  jd_tdb, scale, m_e=None):
    """周波数依存の地球潮汐による加速度 (辞書: index → 加速度)。

    構造は dynamics2._earth_tide_accelerations と同じ
    (起潮天体 moon/sun × 被作用天体 moon/sun + 地球への反作用)。
    scale は較正スケール (1.0 で形どおり、0 で弾性)。
    """
    e, m_, s_ = cfg.earth_index, cfg.moon_index, cfg.sun_index
    if m_e is None:
        m_e = dynamics2.earth_rotation_matrix(jd_tdb)
    ae = EARTH_AE_KM / AU_KM
    out: dict[int, np.ndarray] = {}
    for raiser, rname in ((m_, "moon"), (s_, "sun")):
        d_in = pos[raiser] - pos[e]
        d_bf = m_e @ d_in
        d = float(np.linalg.norm(d_bf))
        sin_lat = d_bf[2] / d
        lam = np.arctan2(d_bf[1], d_bf[0])
        amp = gm[raiser] / d ** 3
        # 応答テンソル Q (天体固定系): U = r^-5 x^T Q x
        q = np.zeros((3, 3))
        for m in (0, 1, 2):
            g_ph = _p2m(m, sin_lat) * np.exp(1j * m * lam) * amp
            r_ph = _band_response(g_ph, rname, m, jd_tdb, scale)
            w = EARTH_K2 * ae ** 5 * r_ph  # H_m (c_m は下で織り込む)
            if m == 0:
                w0 = float(np.real(w))  # c_0 = 1
                q += w0 * np.diag([-0.5, -0.5, 1.0])
            elif m == 1:
                a, b = float(np.real(w)), float(np.imag(w))
                # 3*c_1 = 1: Q_xz = a/2, Q_yz = b/2
                q[0, 2] += a / 2.0
                q[2, 0] += a / 2.0
                q[1, 2] += b / 2.0
                q[2, 1] += b / 2.0
            else:
                a, b = float(np.real(w)), float(np.imag(w))
                # 3*c_2 = 1/4
                q[0, 0] += a / 4.0
                q[1, 1] += -a / 4.0
                q[0, 1] += b / 4.0
                q[1, 0] += b / 4.0
        for field_body in (m_, s_):
            r_in = pos[field_body] - pos[e]
            r_bf = m_e @ r_in
            r = float(np.linalg.norm(r_bf))
            qr = q @ r_bf
            xtqx = float(r_bf @ qr)
            a_bf = (2.0 * qr / r ** 5
                    - 5.0 * xtqx * r_bf / r ** 7)
            a_in = m_e.T @ a_bf
            out[field_body] = out.get(field_body, 0.0) + a_in
            out[e] = out.get(e, 0.0) - (gm[field_body] / gm[e]) * a_in
    return out


# 潮汐なしの基本 cfg (地球・月の重力場と EIH は現行のまま)
BASE_CFG = ModelConfig(tides=False)


def accelerations_freq(pos, vel, gm, jd_tdb, scale):
    """dynamics2 (潮汐除く) + 周波数依存の地球潮汐 + 現行の月潮汐。"""
    acc = dynamics2.accelerations2(pos, vel, gm, jd_tdb, BASE_CFG)
    cfg = ModelConfig(tau_e_seconds=0.0)
    m_e = dynamics2.earth_rotation_matrix(jd_tdb)
    m_m = dynamics2.moon_rotation_matrix(jd_tdb)
    for idx, a in earth_tide_freq_accelerations(
            pos, vel, gm, cfg, jd_tdb, scale, m_e).items():
        acc[idx] += a
    for idx, a in dynamics2._moon_tide_accelerations(
            pos, vel, gm, cfg, jd_tdb, m_m).items():
        acc[idx] += a
    return acc


def rhs_freq(t, y, gm, scale):
    """solve_ivp / 相対座標ラッパ用の右辺 (SSB 形)。"""
    n = len(gm)
    pos = y[:3 * n].reshape(n, 3)
    vel = y[3 * n:].reshape(n, 3)
    acc = accelerations_freq(pos, vel, gm, EPOCH + t, scale)
    return np.concatenate([vel.ravel(), acc.ravel()])


def make_rhs_b_freq(gm, scale):
    """exp1_relative.make_rhs_b の周波数依存版 (相対座標)。"""
    e_i, m_i = 3, 4
    gm_e, gm_m = gm[e_i], gm[m_i]
    gtot = gm_e + gm_m
    fe, fm = gm_e / gtot, gm_m / gtot
    n = len(gm)

    def rhs_b(t, yb):
        pos_b = yb[:3 * n].reshape(n, 3)
        vel_b = yb[3 * n:].reshape(n, 3)
        pos = pos_b.copy()
        vel = vel_b.copy()
        r = pos_b[m_i]
        u = vel_b[m_i]
        pos[e_i] = pos_b[e_i] - fm * r
        pos[m_i] = pos_b[e_i] + fe * r
        vel[e_i] = vel_b[e_i] - fm * u
        vel[m_i] = vel_b[e_i] + fe * u
        acc = accelerations_freq(pos, vel, gm, EPOCH + t, scale)
        dy = np.empty_like(yb)
        dy[:3 * n] = vel_b.ravel()
        acc_b = acc.copy()
        acc_b[e_i] = (gm_e * acc[e_i] + gm_m * acc[m_i]) / gtot
        acc_b[m_i] = acc[m_i] - acc[e_i]
        dy[3 * n:] = acc_b.ravel()
        return dy

    return rhs_b
