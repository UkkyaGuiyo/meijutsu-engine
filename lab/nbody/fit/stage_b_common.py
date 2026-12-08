"""逆算構築レーン 段階B の共通基盤。

設計の正本は notes/inverse_construction_elis_2026-12-07.md
(EVP/1-20261207-214)。ベースモデルはフェーズ4の変種C
(KBO 個別10 + 残余リング36、太陽 J2 + LT、小惑星は現行24、
月は現行物理、総計 81 天体)。製品コード・データは変更しない。

右辺は変種Cの生成系 (planet_physics.make_rhs_b, j2_on=lt_on=True)
と同一の物理を、J2/LT 項まで numba 化した JIT 複合右辺で実装する
(生成系との一致は verify_rhs_c() で機械精度を確認する)。
τ_E は ModelConfig の差し替えで RHS を組み直して切り替える
(τ_M は 0 のまま、k2 は固定 ― 彼女の識別可能性の指示どおり)。

推定の残差は観測量の単位 (3 成分位置、月は地球相対位置)。
地心黄経は合否測定専用で、推定には使わない。
"""
import dataclasses
import math
import sys
from pathlib import Path

import numpy as np
from numba import njit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fit_common as fc  # noqa: E402

LAB = fc.LAB
for _p in (str(LAB / "v5"),):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import moon_common as mc  # noqa: E402
import planet_physics as pp  # noqa: E402
import rhs_jit as rj  # noqa: E402
import v5_system  # noqa: E402
import estimator as est_mod  # noqa: E402
from meijutsu_engine.astronomy.ephemeris import dynamics2 as d2  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.dynamics import (  # noqa: E402
    C_AU_DAY)
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    AU_KM, EPOCH_JD_TDB as EPOCH)

EARTH_I = fc.EARTH_I            # 3
MOON_I = fc.MOON_I              # 4
PLUTO_I = fc.PLUTO_I            # 10
RING0_B = 45                    # 変種C: 基礎35 + KBO10 の次が リング
TAU_BASE = float(pp.CFG.tau_e_seconds)   # 641.6 s
YEAR = 365.25

_SUN_AXIS = np.asarray(pp.SUN_AXIS, dtype=np.float64)
_J2_FAC = pp.SUN_J2 * pp.SUN_R_AU ** 2            # gm0 に掛けて使う
_LT_FAC = pp.SUN_MOI * pp.SUN_R_AU ** 2 * pp.SUN_OMG_RAD_DAY
_C2 = C_AU_DAY ** 2


# ---------------------------------------------------------------------------
# JIT 複合右辺 (dynamics2 + 太陽 J2 + 太陽 LT)
# rhs_jit._rhs_b_jit の複製に J2/LT を SSB 加速度へ加えたもの。
# ---------------------------------------------------------------------------
@njit
def _rhs_b_c_jit(t, yb, gm, n, fe, fm,
                 sun_i, earth_i, moon_i,
                 eih_on, earth_deg, moon_deg, tides_on,
                 earth_c, earth_s, earth_rate, moon_c, moon_s,
                 earth_j2_rate_on, tau_e_days, tau_m_days,
                 earth_ae, moon_ae, earth_k2, moon_k2,
                 earth_spin, moon_w_rate, c2,
                 fw_gamma, fw_phi, fw_psi, epsa_c, das2r, epoch,
                 e_terms0, e_terms1, alpha_sin, delta_cos, w_sin,
                 sun_axis, j2_fac, lt_fac):
    pos = np.empty((n, 3))
    vel = np.empty((n, 3))
    for i in range(n):
        for a in range(3):
            pos[i, a] = yb[3 * i + a]
            vel[i, a] = yb[3 * n + 3 * i + a]
    r = np.empty(3)
    u = np.empty(3)
    for a in range(3):
        r[a] = pos[moon_i, a]
        u[a] = vel[moon_i, a]
    bary = np.empty(3)
    baryv = np.empty(3)
    for a in range(3):
        bary[a] = pos[earth_i, a]
        baryv[a] = vel[earth_i, a]
    for a in range(3):
        pos[earth_i, a] = bary[a] - fm * r[a]
        pos[moon_i, a] = bary[a] + fe * r[a]
        vel[earth_i, a] = baryv[a] - fm * u[a]
        vel[moon_i, a] = baryv[a] + fe * u[a]
    acc = rj._accelerations2_jit(pos, vel, gm, epoch + t, n,
                                 sun_i, earth_i, moon_i,
                                 eih_on, earth_deg, moon_deg, tides_on,
                                 earth_c, earth_s, earth_rate, moon_c,
                                 moon_s, earth_j2_rate_on, tau_e_days,
                                 tau_m_days, earth_ae, moon_ae, earth_k2,
                                 moon_k2, earth_spin, moon_w_rate, c2,
                                 fw_gamma, fw_phi, fw_psi, epsa_c, das2r,
                                 epoch, e_terms0, e_terms1, alpha_sin,
                                 delta_cos, w_sin)
    # --- 太陽 J2 (planet_physics.sun_j2_acc の numba 版) ---
    gm0 = gm[sun_i]
    ax = sun_axis[0]
    ay = sun_axis[1]
    az = sun_axis[2]
    coef0 = gm0 * j2_fac
    reac_x = 0.0
    reac_y = 0.0
    reac_z = 0.0
    for i in range(n):
        if i == sun_i:
            continue
        rx = pos[i, 0] - pos[sun_i, 0]
        ry = pos[i, 1] - pos[sun_i, 1]
        rz = pos[i, 2] - pos[sun_i, 2]
        r2 = rx * rx + ry * ry + rz * rz
        rn = math.sqrt(r2)
        s = (rx * ax + ry * ay + rz * az) / rn
        coef = coef0 / (rn ** 5)
        f1 = coef * 1.5 * (5.0 * s * s - 1.0)
        f2 = coef * 3.0 * s * rn
        a_x = f1 * rx - f2 * ax
        a_y = f1 * ry - f2 * ay
        a_z = f1 * rz - f2 * az
        acc[i, 0] += a_x
        acc[i, 1] += a_y
        acc[i, 2] += a_z
        reac_x += gm[i] * a_x
        reac_y += gm[i] * a_y
        reac_z += gm[i] * a_z
    acc[sun_i, 0] -= reac_x / gm0
    acc[sun_i, 1] -= reac_y / gm0
    acc[sun_i, 2] -= reac_z / gm0
    # --- 太陽 Lense-Thirring (planet_physics.sun_lt_acc の numba 版) ---
    gs = gm0 * lt_fac
    sv_x = gs * ax
    sv_y = gs * ay
    sv_z = gs * az
    for i in range(n):
        if i == sun_i:
            continue
        rx = pos[i, 0] - pos[sun_i, 0]
        ry = pos[i, 1] - pos[sun_i, 1]
        rz = pos[i, 2] - pos[sun_i, 2]
        vx = vel[i, 0] - vel[sun_i, 0]
        vy = vel[i, 1] - vel[sun_i, 1]
        vz = vel[i, 2] - vel[sun_i, 2]
        r2 = rx * rx + ry * ry + rz * rz
        rn = math.sqrt(r2)
        hx = rx / rn
        hy = ry / rn
        hz = rz / rn
        s_dot_h = hx * sv_x + hy * sv_y + hz * sv_z
        # rhat × v
        cx = hy * vz - hz * vy
        cy = hz * vx - hx * vz
        cz = hx * vy - hy * vx
        # S × v
        sx = sv_y * vz - sv_z * vy
        sy = sv_z * vx - sv_x * vz
        sz = sv_x * vy - sv_y * vx
        fac = 2.0 / (c2 * rn ** 3)
        acc[i, 0] += fac * (3.0 * s_dot_h * cx - sx)
        acc[i, 1] += fac * (3.0 * s_dot_h * cy - sy)
        acc[i, 2] += fac * (3.0 * s_dot_h * cz - sz)
    dy = np.empty(6 * n)
    for k in range(3 * n):
        dy[k] = yb[3 * n + k]
    acc_b_e = np.empty(3)
    acc_b_m = np.empty(3)
    gm_e = gm[earth_i]
    gm_m = gm[moon_i]
    gtot = gm_e + gm_m
    for a in range(3):
        acc_b_e[a] = (gm_e * acc[earth_i, a]
                      + gm_m * acc[moon_i, a]) / gtot
        acc_b_m[a] = acc[moon_i, a] - acc[earth_i, a]
    for i in range(n):
        for a in range(3):
            dy[3 * n + 3 * i + a] = acc[i, a]
    for a in range(3):
        dy[3 * n + 3 * earth_i + a] = acc_b_e[a]
        dy[3 * n + 3 * moon_i + a] = acc_b_m[a]
    return dy


def build_rhs_c(gm, cfg):
    """変種Cの JIT 複合右辺を返す。gm は呼び出し側の作業配列を
    そのまま参照する (in-place 更新が右辺に反映される)。"""
    gm = np.ascontiguousarray(gm, dtype=np.float64)
    n = len(gm)
    e_i, m_i, s_i = cfg.earth_index, cfg.moon_index, cfg.sun_index
    fe = gm[e_i] / (gm[e_i] + gm[m_i])
    fm = gm[m_i] / (gm[e_i] + gm[m_i])
    earth_c, earth_s = rj._coef_arrays(d2.EARTH_COEFFS_UNNORM,
                                       cfg.earth_zonal_only)
    moon_c, moon_s = rj._coef_arrays(d2.MOON_COEFFS_UNNORM,
                                     cfg.moon_zonal_only)
    earth_rate = np.zeros(rj._NCOEF)
    for k, (nn, mm) in enumerate(rj._NM):
        earth_rate[k] = d2.EARTH_COEFF_RATES_UNNORM_PER_YEAR.get(
            (nn, mm), 0.0)
    args = (
        gm, n, fe, fm, s_i, e_i, m_i,
        bool(cfg.eih), int(cfg.earth_field_degree),
        int(cfg.moon_field_degree), bool(cfg.tides),
        earth_c, earth_s, earth_rate, moon_c, moon_s,
        bool(cfg.earth_j2_rate), cfg.tau_e_seconds / 86400.0,
        cfg.tau_m_seconds / 86400.0,
        d2.EARTH_AE_KM / AU_KM, d2.MOON_AE_KM / AU_KM,
        d2.EARTH_K2, d2.MOON_K2,
        d2.EARTH_SPIN_RAD_PER_DAY, d2.MOON_W_RATE_RAD_PER_DAY,
        C_AU_DAY ** 2,
        np.array(d2._FW_GAMMA), np.array(d2._FW_PHI),
        np.array(d2._FW_PSI), np.array(d2._EPSA), d2._DAS2R,
        EPOCH,
        np.array([t[0] for t in d2._MOON_E_TERMS]),
        np.array([t[1] for t in d2._MOON_E_TERMS]),
        np.array(d2._MOON_ALPHA_SIN), np.array(d2._MOON_DELTA_COS),
        np.array(d2._MOON_W_SIN),
        _SUN_AXIS, _J2_FAC, _LT_FAC,
    )

    def rhs_c(t, yb):
        return _rhs_b_c_jit(t, np.ascontiguousarray(yb, dtype=np.float64),
                            *args)

    return rhs_c


# ---------------------------------------------------------------------------
# 変種C系
# ---------------------------------------------------------------------------
class V5CSystem:
    """段階Bの推定対象系 (変種C、81 天体)。"""

    def __init__(self):
        y0, gm, names = v5_system.build_system("ast24c")
        self.names = names
        self.n = len(gm)
        assert self.n == RING0_B + pp.RING_N
        self.gm_base = np.array(gm, dtype=float)
        self.yb_base = pp.to_b_state(y0, self.gm_base)
        self.gm_work = self.gm_base.copy()
        gm_e, gm_m = self.gm_base[EARTH_I], self.gm_base[MOON_I]
        self.fe = gm_e / (gm_e + gm_m)
        self.fm = gm_m / (gm_e + gm_m)
        self.tau_base = TAU_BASE
        self._rhs_cache = {}
        self.rhs = self.rhs_for(self.tau_base)

    def rhs_for(self, tau):
        tau = float(tau)
        if tau not in self._rhs_cache:
            cfg = pp.CFG if tau == self.tau_base else dataclasses.replace(
                pp.CFG, tau_e_seconds=tau)
            self._rhs_cache[tau] = build_rhs_c(self.gm_work, cfg)
        return self._rhs_cache[tau]

    def self_check(self):
        """前提の検証: (1) gm_work の in-place 更新が JIT 複合右辺に
        反映され新規構築と一致、(2) 戻せば完全に戻る、
        (3) τ_E を変えた右辺が実際に変わる。"""
        yb = self.yb_base
        dy0 = self.rhs(0.0, yb)
        saved = self.gm_work[RING0_B]
        self.gm_work[RING0_B] = saved * 1.5
        dy1 = self.rhs(0.0, yb)
        gm_fresh = self.gm_base.copy()
        gm_fresh[RING0_B] *= 1.5
        dy1_fresh = build_rhs_c(gm_fresh, pp.CFG)(0.0, yb)
        self.gm_work[RING0_B] = saved
        dy2 = self.rhs(0.0, yb)
        dy_tau = self.rhs_for(self.tau_base + 100.0)(0.0, yb)
        return {
            "inplace_vs_fresh_max_abs": float(np.max(np.abs(dy1 - dy1_fresh))),
            "restored_exact": bool(np.array_equal(dy0, dy2)),
            "tau_change_effect_max_abs": float(np.max(np.abs(dy_tau - dy0))),
        }


def verify_rhs_c(system, yb_list):
    """JIT 複合右辺と生成系 (planet_physics.make_rhs_b, J2/LT オン)
    の一致を、与えた状態列で確認する。τ_E 変更版も併せて確認。"""
    rhs_ref = pp.make_rhs_b(system.gm_work, j2_on=True, lt_on=True)
    out = {}
    for k, yb in enumerate(yb_list):
        d_new = system.rhs(0.0, yb)
        d_ref = rhs_ref(0.0, yb)
        out[f"base_state{k}"] = float(
            np.max(np.abs(d_new - d_ref)) / np.max(np.abs(d_ref)))
    tau2 = system.tau_base + 37.0
    cfg_old = pp.CFG
    pp.CFG = dataclasses.replace(cfg_old, tau_e_seconds=tau2)
    try:
        rhs_ref2 = pp.make_rhs_b(system.gm_work, j2_on=True, lt_on=True)
    finally:
        pp.CFG = cfg_old
    yb = yb_list[0]
    d_new = system.rhs_for(tau2)(0.0, yb)
    d_ref = rhs_ref2(0.0, yb)
    out["tau_shifted"] = float(
        np.max(np.abs(d_new - d_ref)) / np.max(np.abs(d_ref)))
    return out


# ---------------------------------------------------------------------------
# パラメータ定義 (辞書形式。ワーカーへそのまま渡せる)
# ---------------------------------------------------------------------------
def yb_param_defs(system, body_index, label, pos_scale, vel_scale,
                  fd_step=0.05):
    defs = []
    n = system.n
    for c in range(3):
        i = 3 * body_index + c
        defs.append(dict(name=f"{label}.pos[{c}]", kind="yb",
                         ref=float(system.yb_base[i]), scale=pos_scale,
                         fd_step=fd_step, index=i))
    for c in range(3):
        i = 3 * n + 3 * body_index + c
        defs.append(dict(name=f"{label}.vel[{c}]", kind="yb",
                         ref=float(system.yb_base[i]), scale=vel_scale,
                         fd_step=fd_step, index=i))
    return defs


def ring_param_def(fd_step=2.0):
    return dict(name="ring_scale", kind="ring", ref=1.0, scale=0.01,
                fd_step=fd_step, index=None)


def tau_param_def(fd_step=5.0):
    return dict(name="tau_e", kind="tau_e", ref=TAU_BASE, scale=1.0,
                fd_step=fd_step, index=None)


def apply_params(system, defs, x):
    """パラメータベクトル x を適用し (yb, tau_e) を返す。
    gm_work は gm_base から復元してから書き換える。"""
    yb = system.yb_base.copy()
    system.gm_work[:] = system.gm_base
    tau = system.tau_base
    for d, xi in zip(defs, x):
        v = d["ref"] + d["scale"] * float(xi)
        if d["kind"] == "yb":
            yb[d["index"]] = v
        elif d["kind"] == "ring":
            system.gm_work[RING0_B:] = system.gm_base[RING0_B:] * v
        elif d["kind"] == "tau_e":
            tau = v
        else:
            raise ValueError(d["kind"])
    return yb, tau


def forward_obs(system, defs, x, offsets, spec):
    """前方モデル: パラメータ x での観測ベクトル (重みなし、AU)。"""
    yb, tau = apply_params(system, defs, x)
    series = fc.integrate_series(system.rhs_for(tau), yb, offsets)
    return fc.extract_obs(series, system, spec)


# ---------------------------------------------------------------------------
# 推定器B (estimator.Estimator の前方モデル差し替え + 並列 Jacobian)
# ---------------------------------------------------------------------------
class EstimatorB(est_mod.Estimator):
    """前方計算の実行先 (runner) を差し替えられる推定器。

    runner は map_forward(tasks) / single_forward(task) を持つ
    オブジェクト (ローカルプールでも Modal でもよい)。runner が
    無ければ自プロセスで直列に計算する。
    """

    def __init__(self, system, defs, offsets, spec, target, weights=None,
                 runner=None):
        params = [est_mod.Parameter(d["name"], d["kind"], d["ref"],
                                    d["scale"], d["fd_step"],
                                    index=d["index"]) for d in defs]
        super().__init__(system, params, offsets, spec, target,
                         weights=weights)
        self.defs = list(defs)
        self.runner = runner

    def forward(self, x):
        if self.runner is not None:
            return self.runner.single_forward(
                (self.defs, np.asarray(x, dtype=float), self.offsets,
                 self.spec))
        return forward_obs(self.system, self.defs, x, self.offsets,
                           self.spec)

    def jacobian(self, x):
        x = np.asarray(x, dtype=float)
        if self.runner is None:
            cols = []
            for j, d in enumerate(self.defs):
                xp = x.copy(); xp[j] += d["fd_step"]
                xm = x.copy(); xm[j] -= d["fd_step"]
                fp = self.forward(xp)
                fm = self.forward(xm)
                cols.append((fp - fm) * self.w / (2.0 * d["fd_step"]))
            return np.stack(cols, axis=1)
        tasks = []
        for j, d in enumerate(self.defs):
            for sgn in (+1.0, -1.0):
                xx = x.copy(); xx[j] += sgn * d["fd_step"]
                tasks.append((self.defs, xx, self.offsets, self.spec))
        outs = self.runner.map_forward(tasks)
        cols = []
        for j, d in enumerate(self.defs):
            fp, fm = outs[2 * j], outs[2 * j + 1]
            cols.append((fp - fm) * self.w / (2.0 * d["fd_step"]))
        return np.stack(cols, axis=1)


class LocalRunner:
    """ProcessPoolExecutor によるローカル実行 (フォールバック)。"""

    def __init__(self, system, max_workers=2):
        from concurrent.futures import ProcessPoolExecutor
        self.system = system
        self.pool = ProcessPoolExecutor(
            max_workers=max_workers, initializer=_worker_init)

    def map_forward(self, tasks):
        return list(self.pool.map(_worker_forward, tasks))

    def map_eval(self, tasks):
        return list(self.pool.map(_worker_eval, tasks))

    def single_forward(self, task):
        defs, x, offsets, spec = task
        return forward_obs(self.system, defs, x, offsets, spec)

    def shutdown(self):
        self.pool.shutdown()


# ---------------------------------------------------------------------------
# プロセスプールのワーカー
# ---------------------------------------------------------------------------
_WSYS = None


def _worker_init():
    global _WSYS
    _WSYS = V5CSystem()
    _WSYS.rhs(0.0, _WSYS.yb_base)          # numba のコンパイルを済ませる
    _WSYS.rhs_for(_WSYS.tau_base + 5.0)(0.0, _WSYS.yb_base)


def _worker_forward(task):
    defs, x, offsets, spec = task
    return forward_obs(_WSYS, defs, np.asarray(x, dtype=float),
                       np.asarray(offsets, dtype=float), spec)


def _worker_eval(task):
    """全期間評価の片方向分: (defs, x, offsets) -> SSB 位置
    (S, 3, 3) [earth, moon, pluto]。"""
    defs, x, offsets = task
    yb, tau = apply_params(_WSYS, defs, x)
    series = fc.integrate_series(_WSYS.rhs_for(tau), yb,
                                 np.asarray(offsets, dtype=float))
    pos = fc.ssb_positions(series, _WSYS)
    return np.stack([pos[:, EARTH_I], pos[:, MOON_I], pos[:, PLUTO_I]],
                    axis=1)


# ---------------------------------------------------------------------------
# DE440 参照と黄経差の評価
# ---------------------------------------------------------------------------
def load_eph():
    return mc.De440(str(mc.CACHE / "de440.bsp"))


def de440_target(eph, kind, jd):
    """学習弧の擬似観測 (AU)。kind: 'pluto_ssb' | 'moon_rel'。"""
    if kind == "pluto_ssb":
        return mc.de440_ssb(eph, "pluto_barycenter", jd).ravel()
    if kind == "moon_rel":
        rel = (mc.de440_ssb(eph, "moon", jd)
               - mc.de440_ssb(eph, "earth", jd))
        return rel.ravel()
    raise ValueError(kind)


def dlon_series(pos_e, pos_m, pos_p, ref_e, ref_m, ref_p):
    """モデル SSB 位置と DE440 から、地心黄経差 (符号つき、秒) の
    系列を返す。戻り値: (dlon_moon, dlon_pluto)。"""
    out = []
    for model, ref in ((pos_m - pos_e, ref_m - ref_e),
                       (pos_p - pos_e, ref_p - ref_e)):
        lon_m, _ = mc.ecliptic_lonlat(model)
        lon_r, _ = mc.ecliptic_lonlat(ref)
        out.append(mc.wrap_deg(lon_m - lon_r) * 3600.0)
    return out[0], out[1]


def region_stats(jd, dlon, regions):
    """regions: {名前: (jd_lo, jd_hi)} に対する max/RMS (秒)。"""
    res = {}
    ad = np.abs(dlon)
    for name, (lo, hi) in regions.items():
        sel = (jd >= lo) & (jd < hi)
        if sel.any():
            res[name] = {
                "max_abs_arcsec": float(ad[sel].max()),
                "rms_arcsec": float(np.sqrt((dlon[sel] ** 2).mean())),
                "n": int(sel.sum()),
            }
    return res


CENTURY_REGIONS = {
    "1800s": (2378497.0, 2415021.0),
    "1900s": (2415021.0, 2451545.0),
    "2000s": (2451545.0, 2488070.0),
    "2100s": (2488070.0, 2524594.0),
    "2200s": (2524594.0, 2560118.0),
    "2300s": (2560118.0, 2597650.0),
}


def decompose_moon(years_from_epoch, dlon):
    """月の黄経差系列を 定数+一次+二次+周期成分 に分解する。

    years_from_epoch: 元期からの年数 (符号つき)。
    周期は月の代表周期 (日) と年周期・永年周期 (年) を基底に取る。
    戻り値: 係数・振幅・除去前後の RMS。
    """
    t = np.asarray(years_from_epoch, dtype=float)
    u = t / 100.0                       # 世紀単位
    cols = [np.ones_like(u), u, u ** 2]
    names = ["const", "linear_per_cy", "quadratic_per_cy2"]
    periods_d = [27.21222, 27.32166, 27.55455, 29.53059]
    periods_y = [1.0, 8.85, 18.61]
    for p in periods_d:
        w = 2.0 * np.pi * t * YEAR / p
        cols += [np.sin(w), np.cos(w)]
        names.append(f"period_{p}d")
    for p in periods_y:
        w = 2.0 * np.pi * t / p
        cols += [np.sin(w), np.cos(w)]
        names.append(f"period_{p}y")
    A = np.stack(cols, axis=1)
    coef, *_ = np.linalg.lstsq(A, dlon, rcond=None)
    resid = dlon - A @ coef
    out = {
        "rms_before_arcsec": float(np.sqrt((dlon ** 2).mean())),
        "rms_after_detrend_arcsec": float(np.sqrt((resid ** 2).mean())),
        "const_arcsec": float(coef[0]),
        "linear_arcsec_per_cy": float(coef[1]),
        "quadratic_arcsec_per_cy2": float(coef[2]),
        "amplitudes_arcsec": {},
    }
    k = 3
    for name in names[3:]:
        out["amplitudes_arcsec"][name] = float(
            np.hypot(coef[k], coef[k + 1]))
        k += 2
    return out
