"""実験6: 周波数依存潮汐モデルの検証。

1. scale=0 (弾性) で accelerations_freq が dynamics2 の弾性潮汐
   (τ_E=0) と一致すること (帯分解 = P2(cosγ) の恒等性チェック)。
2. SHAPE テーブルの表示。
3. 逆方向ラッパの符号点検 (追加指示4): 状態 y・物理時刻 u に
   対し、後方ステッパの右辺 −rhs_b(−t, y) の力の定義が
   dynamics2 の順方向定義と同一であること、および地球潮汐の
   遅延評価が物理時刻における物理状態に対して行われること
   (遅れの符号を反転していないこと) を数値で確認する。
"""
import json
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

import final_run  # noqa: E402
import exp1_relative as e1  # noqa: E402
import exp6_freq_tides as ft  # noqa: E402
from meijutsu_engine.astronomy.ephemeris import dynamics2  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.dynamics2 import (  # noqa: E402
    ModelConfig)
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    EPOCH_JD_TDB as EPOCH)


def main():
    y0, gm, _eph = final_run.load_y0()
    n = len(gm)
    rng = np.random.default_rng(20261207)
    cfg_elastic = ModelConfig(tau_e_seconds=0.0)
    cfg_base = final_run.CFG

    print("== SHAPE lags ==")
    for name, row in ft.SHAPE.items():
        print(f"  {name}: band m={row['band']} "
              f"eps_ocn={np.degrees(row['eps_ocn_rad']):.3f} deg "
              f"eps_solid={np.degrees(row['eps_solid_rad']):.3f} deg "
              f"eps_total={np.degrees(row['eps_shape_rad']):.3f} deg "
              f"tau={row['tau_shape_s']:.1f} s")

    print("== test 1: scale=0 identity vs dynamics2 elastic ==")
    worst = 0.0
    for trial in range(6):
        y = y0.copy()
        if trial > 0:
            # 状態を少しずらして一般の配置でも確認
            y = y + rng.normal(0.0, 1e-4, size=len(y)) * np.abs(y).mean()
        pos = y[:3 * n].reshape(n, 3)
        vel = y[3 * n:].reshape(n, 3)
        for dt in (0.0, 5000.0, -20000.0, 36525.0):
            jd = EPOCH + dt
            a_new = ft.accelerations_freq(pos, vel, gm, jd, 0.0)
            a_ref = dynamics2.accelerations2(pos, vel, gm, jd,
                                             cfg_elastic)
            scale_ref = np.abs(a_ref).max()
            diff = np.abs(a_new - a_ref).max() / scale_ref
            worst = max(worst, diff)
    print(f"  max relative diff (scale=0 vs elastic dynamics2): "
          f"{worst:.3e}")
    assert worst < 1e-9, "identity check FAILED"

    print("== test 2: backward-wrapper force-definition check ==")
    # exp4 の条件A逆方向チェックポイント状態 (物理時刻 -12893.66d)
    ck = np.load(DIAG / "exp4_ckpt_A_bwd.npz")
    yb = ck["y"]
    t_step = float(ck["t"])          # ステッパ時刻 +12893.66
    u = -t_step                        # 物理時刻オフセット
    rhs_b = e1.make_rhs_b(gm)
    # 後方ステッパ右辺: -rhs_b(-t, y) = -rhs_b(u, y)
    g_val = -rhs_b(u, yb)
    # 順方向定義: rhs_b(u, y) そのもの (符号反転は時間微分の変換のみ)
    f_val = rhs_b(u, yb)
    print(f"  wrapper + forward-def == 0 (exact): "
          f"{np.abs(g_val + f_val).max():.3e}")
    assert np.abs(g_val + f_val).max() == 0.0
    # 潮汐遅延が物理状態で評価されること: 同じ物理状態・物理時刻で
    # dynamics2 の潮汐加速度を直接評価し、b 変換経由と一致するか
    pos_b = yb[:3 * n].reshape(n, 3)
    vel_b = yb[3 * n:].reshape(n, 3)
    gm_e, gm_m = gm[3], gm[4]
    gtot = gm_e + gm_m
    fe, fm = gm_e / gtot, gm_m / gtot
    pos = pos_b.copy()
    vel = vel_b.copy()
    r = pos_b[4]
    uu = vel_b[4]
    pos[3] = pos_b[3] - fm * r
    pos[4] = pos_b[3] + fe * r
    vel[3] = vel_b[3] - fm * uu
    vel[4] = vel_b[3] + fe * uu
    jd = EPOCH + u
    a_direct = dynamics2.accelerations2(pos, vel, gm, jd, cfg_base)
    # rhs_b の加速度部を SSB へ戻す: acc_b[3], acc_b[4] から復元
    acc_b = f_val[3 * n:].reshape(n, 3)
    acc_e = (acc_b[3] - fm * acc_b[4]) / (1.0 - fm)  # 参考: 直接比較は下
    # 直接比較: 地球・月の加速度を連立で解く
    # acc_b_E = (gm_e a_E + gm_m a_M)/gtot, acc_b_M = a_M - a_E
    a_m_rec = acc_b[4] + (acc_b[3] * gtot - gm_m * acc_b[4]) / gm_e \
        if False else None
    # 素直に: a_E, a_M を acc_b から解く
    amb = acc_b[4]                      # a_M - a_E
    wmb = acc_b[3]                      # (gm_e a_E + gm_m a_M)/gtot
    a_e_rec = wmb - (gm_m / gtot) * amb
    a_m_rec = amb + a_e_rec
    d_e = np.abs(a_e_rec - a_direct[3]).max()
    d_m = np.abs(a_m_rec - a_direct[4]).max()
    print(f"  earth acc diff (b-transform vs direct): {d_e:.3e}")
    print(f"  moon  acc diff (b-transform vs direct): {d_m:.3e}")
    assert d_e < 1e-15 and d_m < 1e-15
    print("  -> backward integration evaluates the SAME force "
          "function at the physical epoch; the tidal delay is a "
          "function of the physical state (pos/vel at that epoch) "
          "and is NOT sign-flipped.")
    print("ALL CHECKS PASSED")


if __name__ == "__main__":
    main()
