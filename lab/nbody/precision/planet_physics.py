"""フェーズ2 (惑星側) の物理拡張と系の構築。

現行モデル (dynamics2 + rhs_jit、35 天体) に対して、切替え可能な
追加項を加える:

- 太陽 J2: 極軸は IAU WGCCRE 公表値 (α0=286.13°, δ0=+63.87°)、
  基準半径と J2 は DE440 header.440 の一組 (ASUN=696000 km,
  J2SUN=2.1961391516529825e-07)。加速度は扁平体の標準式で、
  反作用は太陽へ正確に対称に入れる (ポテンシャルが相対位置のみに
  依存するため対称が厳密)。
- 太陽 Lense-Thirring: 角運動量は header.440 の MOISUN=0.06884,
  OMGSUN=0.24756443290699712 rad/day から S = MOISUN*M*R^2*Ω で
  構成する (G*S = GM_sun * MOISUN * R^2 * Ω)。式は
  a = (2GS/(c^2 r^3)) [ 3 (S·r̂)(r̂×v) - (S×v) ]。
  点質量 EIH (dynamics2.eih_accelerations) にスピン項は含まれない
  ため二重計上はない (ソース確認済み)。太陽への反作用はスピンを
  固定した外部場として扱い入れない (DE440 型の取扱い。惑星質量比
  の分だけ重心保存が崩れるが a_LT 自体が微小で無視できる)。

単位は dynamics2 と同じ AU・日・AU^3/day^2、座標は SSB 原点の
ICRF (J2000 赤道)。

系のバリエーション (全て J2000 の同一主天体状態から出発):
  base     35 天体 (現行モデルそのもの)
  kbo_ind  + 個別 KBO 10 天体 (planet_kbo_ic.npz)
  kbo_ring + 残余リング 36 点 (44 au、黄道面、等質量、等間隔)
  kbo_both 両方
J2 / LT は系とは直交するフラグ。
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
ROOT = LAB.parents[1]
sys.path.insert(0, str(LAB))
sys.path.insert(0, str(LAB / "final"))
sys.path.insert(0, str(LAB / "rhs_jit"))
sys.path.insert(0, str(ROOT / "src"))

import final_run  # noqa: E402
from rhs_jit import build_accelerations2_jit  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.dynamics import C_AU_DAY  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.model import AU_KM  # noqa: E402

CFG = final_run.CFG
RTOL_A, ATOL_A = 3e-14, 1e-15  # 条件A

_hdr = json.loads((HERE / "planet_de440_header_constants.json").read_text())
_sun = _hdr["sun"]
SUN_R_KM = float(_sun["ASUN"])                    # 696000 km
SUN_J2 = float(_sun["J2SUN"])                     # 2.1961391516529825e-07
SUN_MOI = float(_sun["MOISUN"])                   # 0.06884
SUN_OMG_RAD_DAY = float(_sun["OMGSUN"])           # 0.24756443290699712 rad/day
# header の GM は AU^3/day^2 単位 (リング各点の値)
RING_GM_EACH_AU = float(next(iter(_hdr["kbo_ring_gm_au3_day2"].values())))
RING_N = len(_hdr["kbo_ring_gm_au3_day2"])
RING_R_AU = 44.0

# 太陽極軸 (IAU WGCCRE): α0=286.13°, δ0=+63.87° を ICRF 単位ベクトルへ
_a, _d = np.radians(286.13), np.radians(63.87)
SUN_AXIS = np.array([np.cos(_d) * np.cos(_a),
                     np.cos(_d) * np.sin(_a), np.sin(_d)])
SUN_R_AU = SUN_R_KM / AU_KM

DAY_S = 86400.0


def sun_j2_acc(pos, gm):
    """太陽 J2 による加速度 (n,3)。i≠0 の全天体 + 太陽への反作用。"""
    n = len(gm)
    acc = np.zeros((n, 3))
    r = pos[1:] - pos[0]
    r2 = np.einsum("ij,ij->i", r, r)
    rn = np.sqrt(r2)
    s = (r @ SUN_AXIS) / rn
    coef = gm[0] * SUN_J2 * SUN_R_AU ** 2 / rn ** 5
    a = (coef * 1.5 * (5.0 * s ** 2 - 1.0))[:, None] * r \
        - (coef * 3.0 * s * rn)[:, None] * SUN_AXIS[None, :]
    acc[1:] = a
    acc[0] = -(gm[1:, None] * a).sum(axis=0) / gm[0]
    return acc


def sun_lt_acc(pos, vel, gm):
    """太陽スピンの Lense-Thirring 加速度 (n,3)。太陽自身には入れない。"""
    n = len(gm)
    acc = np.zeros((n, 3))
    gs = gm[0] * SUN_MOI * SUN_R_AU ** 2 * SUN_OMG_RAD_DAY  # G*S (AU^3/day)
    svec = gs * SUN_AXIS
    r = pos[1:] - pos[0]
    v = vel[1:] - vel[0]
    r2 = np.einsum("ij,ij->i", r, r)
    rn = np.sqrt(r2)
    rhat = r / rn[:, None]
    s_dot_rhat = rhat @ svec
    term = 3.0 * s_dot_rhat[:, None] * np.cross(rhat, v) \
        - np.cross(np.broadcast_to(svec, v.shape), v)
    acc[1:] = (2.0 / (C_AU_DAY ** 2 * rn ** 3))[:, None] * term
    return acc


def make_acc_aug(gm, j2_on=False, lt_on=False):
    """JIT 版 accelerations2 + 追加項の加速度関数 (pos, vel, jd) -> acc。"""
    acc_jit = build_accelerations2_jit(gm, CFG)

    def acc_aug(pos, vel, jd_tdb):
        acc = acc_jit(pos, vel, jd_tdb)
        if j2_on:
            acc = acc + sun_j2_acc(pos, gm)
        if lt_on:
            acc = acc + sun_lt_acc(pos, vel, gm)
        return acc

    return acc_aug


def make_rhs_b(gm, j2_on=False, lt_on=False):
    """exp1_relative.make_rhs_b と同じ相対座標変換 + 拡張加速度。"""
    e_i, m_i = CFG.earth_index, CFG.moon_index
    gm_e, gm_m = gm[e_i], gm[m_i]
    gtot = gm_e + gm_m
    fe, fm = gm_e / gtot, gm_m / gtot
    n = len(gm)
    acc_aug = make_acc_aug(gm, j2_on, lt_on)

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
        from meijutsu_engine.astronomy.ephemeris.model import (
            EPOCH_JD_TDB as EPOCH)
        acc = acc_aug(pos, vel, EPOCH + t)
        dy = np.empty_like(yb)
        dy[:3 * n] = vel_b.ravel()
        acc_b = acc.copy()
        acc_b[e_i] = (gm_e * acc[e_i] + gm_m * acc[m_i]) / gtot
        acc_b[m_i] = acc[m_i] - acc[e_i]
        dy[3 * n:] = acc_b.ravel()
        return dy

    return rhs_b


def to_b_state(y0, gm):
    e_i, m_i = CFG.earth_index, CFG.moon_index
    n = len(gm)
    gm_e, gm_m = gm[e_i], gm[m_i]
    gtot = gm_e + gm_m
    yb = y0.copy()
    pos = y0[:3 * n].reshape(n, 3)
    vel = y0[3 * n:].reshape(n, 3)
    pos_b = pos.copy()
    vel_b = vel.copy()
    pos_b[e_i] = (gm_e * pos[e_i] + gm_m * pos[m_i]) / gtot
    pos_b[m_i] = pos[m_i] - pos[e_i]
    vel_b[e_i] = (gm_e * vel[e_i] + gm_m * vel[m_i]) / gtot
    vel_b[m_i] = vel[m_i] - vel[e_i]
    yb[:3 * n] = pos_b.ravel()
    yb[3 * n:] = vel_b.ravel()
    return yb


def from_b_series(y_series, gm):
    """(6n, S) の b 状態系列から (S, n, 3) の SSB 位置系列へ。"""
    e_i, m_i = CFG.earth_index, CFG.moon_index
    n = len(gm)
    gm_e, gm_m = gm[e_i], gm[m_i]
    gtot = gm_e + gm_m
    fe, fm = gm_e / gtot, gm_m / gtot
    pos_b = y_series[:3 * n].T.reshape(-1, n, 3)
    pos = pos_b.copy()
    r = pos_b[:, m_i]
    pos[:, e_i] = pos_b[:, e_i] - fm * r
    pos[:, m_i] = pos_b[:, e_i] + fe * r
    return pos


def ring_state(gm_interior):
    """44 au 黄道面・等間隔 36 点の円軌道状態 (SSB 近似、黄道→赤道回転)。

    速度は内側全質量 (gm_interior) に対する円軌道速度。DE440 は
    リング点の初期位相を公表していないため位相 0 から等間隔に置く
    (等間隔リングの摂動は位相に依らないのが設計意図。再構成上の
    選択として報告書に明記する)。
    """
    eps = np.radians(84381.406 / 3600.0)
    ce, se = np.cos(eps), np.sin(eps)
    lon = 2.0 * np.pi * np.arange(RING_N) / RING_N
    pos_e = np.zeros((RING_N, 3))
    pos_e[:, 0] = RING_R_AU * np.cos(lon)
    pos_e[:, 1] = RING_R_AU * np.sin(lon)
    vmag = np.sqrt(gm_interior / RING_R_AU)
    vel_e = np.zeros((RING_N, 3))
    vel_e[:, 0] = -vmag * np.sin(lon)
    vel_e[:, 1] = vmag * np.cos(lon)

    def to_eq(v):
        out = v.copy()
        out[:, 1] = ce * v[:, 1] - se * v[:, 2]
        out[:, 2] = se * v[:, 1] + ce * v[:, 2]
        return out

    return to_eq(pos_e), to_eq(vel_e)


def build_system(variant):
    """variant 名から (y0, gm, names) を返す。重心静止系へ再センタリング。"""
    y0_35, gm35, _eph = final_run.load_y0()
    n35 = len(gm35)
    pos = [y0_35[:3 * n35].reshape(n35, 3)]
    vel = [y0_35[3 * n35:].reshape(n35, 3)]
    gms = [gm35]
    names = [f"main{i}" for i in range(n35)]
    if variant in ("kbo_ind", "kbo_both"):
        z = np.load(HERE / "planet_kbo_ic.npz")
        k = len(z["gm"])
        pos.append(z["y"][:3 * k].reshape(k, 3))
        vel.append(z["y"][3 * k:].reshape(k, 3))
        gms.append(z["gm"])
        names += [f"kbo_{s}" for s in z["names"]]
    gm = np.concatenate(gms)
    if variant in ("kbo_ring", "kbo_both"):
        gm_ring_each = RING_GM_EACH_AU
        rp, rv = ring_state(float(gm.sum()))
        pos.append(rp)
        vel.append(rv)
        gm = np.concatenate([gm, np.full(RING_N, gm_ring_each)])
        names += [f"ring{i}" for i in range(RING_N)]
    pos = np.concatenate(pos)
    vel = np.concatenate(vel)
    mtot = gm.sum()
    pos = pos - (gm[:, None] * pos).sum(axis=0) / mtot
    vel = vel - (gm[:, None] * vel).sum(axis=0) / mtot
    y0 = np.concatenate([pos.ravel(), vel.ravel()])
    return y0, gm, names


VARIANTS = {
    "base":     dict(system="base", j2=False, lt=False),
    "kbo_ind":  dict(system="kbo_ind", j2=False, lt=False),
    "kbo_ring": dict(system="kbo_ring", j2=False, lt=False),
    "kbo_both": dict(system="kbo_both", j2=False, lt=False),
    "j2":       dict(system="base", j2=True, lt=False),
    "lt":       dict(system="base", j2=False, lt=True),
    "j2lt":     dict(system="base", j2=True, lt=True),
    "all":      dict(system="kbo_both", j2=True, lt=True),
}
