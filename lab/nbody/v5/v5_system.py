"""フェーズ4 (製品再判定) の系の構築。

採用モデル (フェーズ2・3 の推奨に基づく):
- 基礎: 現行製品 v4 の 35 天体 (主天体 11 + 小惑星 24、
  final_run.load_y0)
- KBO: 個別 10 天体 + 残余リング 36 点 (planet_physics の構成を
  そのまま使う。planet_kbo_ic.npz + ring_state)
- 太陽 J2 + Lense-Thirring (planet_physics のフラグで常時オン)
- 小惑星の変種:
  A (ast30): 24 + 除外6 (DE430/431 公表 GM) = 小惑星 30、総計 87 天体
  B (ast64): 24 + 除外6 + 感度上位34 (asteroid_ranking.json の
             selected_top64_additions) = 小惑星 64、総計 121 天体
  C (ast24c): 小惑星は現行 v4 の 24 のみ (追加なし)、総計 81 天体。
             フェーズ4 フォローアップのハイブリッド変種で、A で観測
             された火星・地球‐火星距離・月の悪化が ast30 化 (除外6の
             追加) に由来するかを切り分けるための構成。
- 月の物理は現行のまま (M1〜M3 の結論により変更なし、τ_M は
  入れない)。これは CFG (final_run.CFG、tau_e=641.6 s) と
  dynamics2 系の力モデルが担う。

追加の各段で重心静止系へ再センタリングする (asteroid_run._append /
planet_physics.build_system と同じ作法)。
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
ROOT = LAB.parents[1]
for p in (str(LAB), str(LAB / "final"), str(LAB / "precision"),
          str(LAB / "rhs_jit"), str(ROOT / "src")):
    sys.path.insert(0, p)

import final_run  # noqa: E402
import planet_physics as pp  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    AU_KM, DAY_S)

CONV = DAY_S ** 2 / AU_KM ** 3  # km^3/s^2 -> AU^3/day^2
PREC = LAB / "precision"
EXT = np.load(PREC / "asteroid_ic_ext_j2000.npz")
RANKING = json.loads((PREC / "asteroid_ranking.json").read_text())
POOL_NUMS = [int(x) for x in EXT["pool_numbers"]]
TOP34_NUMBERS = [int(x) for x in RANKING["selected_top64_additions"]]
assert len(TOP34_NUMBERS) == 34

VARIANTS = ("ast30", "ast64", "ast24c")


def _append(y0, gm, states6, gm_au):
    """(k, 6) の [pos(AU), vel(AU/day)] 行と GM (AU^3/day^2) を追加し
    重心静止系へ再センタリングする。"""
    n = len(gm)
    pos = y0[:3 * n].reshape(n, 3)
    vel = y0[3 * n:].reshape(n, 3)
    pos = np.vstack([pos, states6[:, :3]])
    vel = np.vstack([vel, states6[:, 3:]])
    gm2 = np.concatenate([gm, np.asarray(gm_au, dtype=float)])
    mtot = gm2.sum()
    pos = pos - (gm2[:, None] * pos).sum(axis=0) / mtot
    vel = vel - (gm2[:, None] * vel).sum(axis=0) / mtot
    return np.concatenate([pos.ravel(), vel.ravel()]), gm2


def build_system(variant):
    """(y0, gm, names) を返す。names は来歴記録用。"""
    if variant not in VARIANTS:
        raise ValueError(variant)
    y0, gm, _eph = final_run.load_y0()
    names = [f"main:{k}" for k in final_run.MAIN_KEYS]
    z35 = np.load(LAB / "final" / "asteroid_ic_j2000.npz",
                  allow_pickle=True)
    names += [f"ast24:{s}" for s in z35["names"]]

    # 除外6 (DE430/431 公表採用 GM)。変種 C (ast24c) は追加しない
    # (小惑星は現行 24 のまま)。
    if variant != "ast24c":
        y0, gm = _append(y0, gm, EXT["y6"],
                         EXT["gm6_km3_s2"].astype(float) * CONV)
        names += [f"ast6:{s}" for s in EXT["names6"]]

    if variant == "ast64":
        idx = [POOL_NUMS.index(num) for num in TOP34_NUMBERS]
        y0, gm = _append(y0, gm, EXT["pool_y"][idx],
                         EXT["pool_gm_km3_s2"][idx].astype(float) * CONV)
        names += [f"ast34:{EXT['pool_names'][j]}" for j in idx]

    # 個別 KBO 10 天体 (planet_physics と同一の入力)
    zk = np.load(PREC / "planet_kbo_ic.npz")
    k = len(zk["gm"])
    states_k = np.hstack([zk["y"][:3 * k].reshape(k, 3),
                          zk["y"][3 * k:].reshape(k, 3)])
    y0, gm = _append(y0, gm, states_k, zk["gm"].astype(float))
    names += [f"kbo:{s}" for s in zk["names"]]

    # 残余リング 36 点 (44 au)。内側質量はここまでの全質量
    # (planet レーンは 35+KBO 時点の合計を使った。小惑星分の差は
    # 相対 1e-9 級でリング速度への影響は無視できる)。
    rp, rv = pp.ring_state(float(gm.sum()))
    states_r = np.hstack([rp, rv])
    y0, gm = _append(y0, gm, states_r,
                     np.full(pp.RING_N, pp.RING_GM_EACH_AU))
    names += [f"ring:{i}" for i in range(pp.RING_N)]

    assert len(names) == len(gm)
    return y0, gm, names


if __name__ == "__main__":
    for v in VARIANTS:
        y0, gm, names = build_system(v)
        print(v, "n =", len(gm), "gm_total =", float(gm.sum()))
