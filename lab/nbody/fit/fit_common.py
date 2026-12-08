"""逆算構築 (軌道決定) レーンの共通基盤。

設計の正本は notes/inverse_construction_elis_2026-12-07.md
(EVP/1-20261207-214 への E.L.I.S. の回答の要点):

- 推定器は現行の積分器 (条件A + JIT 右辺) をそのまま前方モデルに使う。
- 残差は観測量の単位で作る。DE 擬似観測は 3 成分位置 (月は地球相対
  位置)。地心黄経は製品の合否専用で、推定の残差には使わない。
- 共通並進・速度、座標軸・時刻・単位の規約は固定し、推定対象に
  しない。月の適合には相対状態を使う。

対象系は planet レーンの "kbo_ring" 構成 (主天体 11 + 小惑星 24 +
残余リング 36 点 = 71 天体、太陽 J2 / LT はオフ)。元期状態は
planet_physics.build_system が返す SSB 状態を、積分変数である
地球‐月相対座標版 (b 状態) へ変換したものを使う。b 状態では
月のスロットが地球相対状態 (r, u) そのもので、冥王星など他の
天体のスロットは SSB 状態と同一である。

JIT 右辺 (rhs_jit.build_rhs_b_jit) は gm 配列を実行時引数として
カーネルへ渡すため、作業配列 gm_work への in-place 更新がそのまま
右辺に反映される (この前提は self_check() で検証する)。推定器は
再コンパイルなしに gm を書き換えて前方計算できる。
"""
import sys
from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp

LAB = Path(__file__).resolve().parents[1]
ROOT = LAB.parents[1]
HERE = Path(__file__).resolve().parent
for _p in (str(LAB), str(LAB / "final"), str(LAB / "moon_diag"),
           str(LAB / "precision"), str(LAB / "rhs_jit"), str(ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import final_run  # noqa: E402
import planet_physics as pp  # noqa: E402
from rhs_jit import build_rhs_b_jit  # noqa: E402

from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    AU_KM, EPOCH_JD_TDB as EPOCH)

EARTH_I = 3
MOON_I = 4
NEPTUNE_I = 9
PLUTO_I = 10
N_BASE = 35                    # 主天体 11 + 小惑星 24
RING_I0 = N_BASE               # リング点の開始インデックス
RING_N = pp.RING_N             # 36

RTOL, ATOL = 3e-14, 1e-15      # 条件A (生成条件と同一)


class FitSystem:
    """推定対象の系一式 (元期 b 状態・gm・JIT 右辺)。"""

    def __init__(self):
        y0, gm, names = pp.build_system("kbo_ring")
        self.names = names
        self.n = len(gm)
        assert self.n == N_BASE + RING_N
        self.gm_base = np.array(gm, dtype=float)
        self.yb_base = pp.to_b_state(y0, self.gm_base)
        # gm_work は右辺が参照する作業配列。forward のたびに
        # gm_base から復元し、パラメータ分だけ in-place で書き換える。
        self.gm_work = self.gm_base.copy()
        self.rhs = build_rhs_b_jit(self.gm_work, final_run.CFG)
        gm_e, gm_m = self.gm_base[EARTH_I], self.gm_base[MOON_I]
        self.fe = gm_e / (gm_e + gm_m)   # 地球の質量分率 (SSB 復元用)
        self.fm = gm_m / (gm_e + gm_m)   # 月の質量分率

    def self_check(self):
        """前提の検証:
        (1) gm_work への in-place 更新が右辺に反映され、新しい gm で
            新規構築した右辺と一致すること (リング 1 点の GM 変化は
            加速度全体から見れば 1e-14 級なので、効果の有無ではなく
            新規構築との一致で判定する)。
        (2) gm を戻せば右辺も完全に戻ること。
        (3) JIT 右辺が planet_physics.make_rhs_b (J2/LT オフ) と
            一致すること。"""
        yb = self.yb_base
        dy0 = self.rhs(0.0, yb)
        saved = self.gm_work[RING_I0]
        self.gm_work[RING_I0] = saved * 1.5
        dy1 = self.rhs(0.0, yb)
        gm_new = self.gm_base.copy()
        gm_new[RING_I0] *= 1.5
        dy1_fresh = build_rhs_b_jit(gm_new, final_run.CFG)(0.0, yb)
        self.gm_work[RING_I0] = saved
        dy2 = self.rhs(0.0, yb)
        rhs_ref = pp.make_rhs_b(self.gm_base, j2_on=False, lt_on=False)
        dy_ref = rhs_ref(0.0, yb)
        rel = np.max(np.abs(dy0 - dy_ref)) / np.max(np.abs(dy_ref))
        return {
            "gm_change_effect_max_abs": float(np.max(np.abs(dy1 - dy0))),
            "inplace_vs_fresh_max_abs": float(np.max(np.abs(dy1 - dy1_fresh))),
            "restored_exact": bool(np.array_equal(dy0, dy2)),
            "rhs_vs_planet_physics_rel": float(rel),
        }


def integrate_series(rhs, yb0, offsets):
    """元期 (J2000) から offsets (日、符号つき) の各時刻の b 状態を返す。

    順方向・逆方向を分けて積分する (元期を跨ぐ連続積分はしない、
    生成系と同じ作法)。戻り値は offsets の入力順に整列した
    (S, 6n) 配列。
    """
    offsets = np.asarray(offsets, dtype=float)
    out = np.empty((len(offsets), len(yb0)))
    for sign in (1.0, -1.0):
        idx = np.where(offsets * sign > 0)[0]
        if sign > 0:
            idx0 = np.where(offsets == 0.0)[0]
            idx = np.concatenate([idx0, idx])
        if len(idx) == 0:
            continue
        off = offsets[idx]                     # 符号方向に単調
        order = np.argsort(-off) if sign < 0 else np.argsort(off)
        idx_s, off_s = idx[order], off[order]
        sol = solve_ivp(rhs, (0.0, float(off_s[-1])), yb0, method="DOP853",
                        rtol=RTOL, atol=ATOL, t_eval=off_s)
        assert sol.success, sol.message
        out[idx_s] = sol.y.T
    return out


def b_positions(yb_series, system):
    """b 状態系列 (S, 6n) から b 座標の位置 (S, n, 3) を返す。"""
    n = system.n
    return yb_series[:, :3 * n].reshape(-1, n, 3)


def ssb_positions(yb_series, system):
    """b 状態系列から SSB 位置 (S, n, 3) へ復元する。

    地球 = 重心 − fm・r、月 = 重心 + fe・r。他天体は b 座標と同一。
    """
    pos_b = b_positions(yb_series, system)
    pos = pos_b.copy()
    r = pos_b[:, MOON_I]
    pos[:, EARTH_I] = pos_b[:, EARTH_I] - system.fm * r
    pos[:, MOON_I] = pos_b[:, EARTH_I] + system.fe * r
    return pos


def extract_obs(yb_series, system, spec):
    """観測ベクトルを作る。spec は (天体インデックス, モード) の列。

    モード:
      "ssb"  SSB 位置そのもの
      "geo"  地心位置 (SSB 位置 − 地球 SSB 位置)
      "rel"  b 座標の位置スロット (月なら地球相対位置そのもの)
    戻り値は時刻優先の平坦化 (S * 3 * len(spec),)。
    """
    pos_b = b_positions(yb_series, system)
    pos_s = ssb_positions(yb_series, system)
    cols = []
    for body, mode in spec:
        if mode == "ssb":
            cols.append(pos_s[:, body])
        elif mode == "geo":
            cols.append(pos_s[:, body] - pos_s[:, EARTH_I])
        elif mode == "rel":
            cols.append(pos_b[:, body])
        else:
            raise ValueError(mode)
    return np.stack(cols, axis=1).reshape(len(yb_series), -1).ravel()


def make_offsets(half_years, step_days):
    """元期対称の観測オフセット (日) を作る。0 を 1 回だけ含む。"""
    h = half_years * 365.25
    pos = np.arange(0.0, h + 1e-9, step_days)
    neg = -pos[1:][::-1]
    return np.concatenate([neg, pos])
