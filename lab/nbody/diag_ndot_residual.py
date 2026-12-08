"""診断: 最終モデルの Δλ(t) 符号付き系列と2次係数 (δṅ) の測定。

2000〜2200 年を連続積分し、地心黄経差 Δλ(t) を 1 日間隔で保存、
2 次フィット係数からモデル全体の ṅ と DE440 の差 δṅ を読む。
潮汐較正 (ṅ_tidal) とは別に、重力側を含む総 ṅ のずれを見る。
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import moon_common as mc  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.dynamics2 import ModelConfig  # noqa: E402

TAU = 641.6
DAYS = 73050.0  # 200 年


def fit_ndot_cy2(t_days, lon_rad):
    """黄経 (rad, unwrap 済) の 2 次フィットから ṅ [\"/cy^2]。"""
    t_cy = t_days / 36525.0
    c = np.polyfit(t_cy, lon_rad, 2)
    return 2.0 * c[0] * 206264.80624709636


def main():
    rtol = float(sys.argv[1]) if len(sys.argv) > 1 else 1e-13
    suffix = sys.argv[2] if len(sys.argv) > 2 else ""
    cfg = ModelConfig(tau_e_seconds=TAU)
    eph = mc.De440(str(mc.CACHE / "de440.bsp"))
    gm = mc.load_gm()
    y0 = mc.load_initial_state(eph)
    offsets = np.arange(0.0, DAYS + 1.0, 1.0)
    jd = mc.EPOCH + offsets
    ref_e, ref_m = mc.de440_ssb(eph, "earth", jd), \
        mc.de440_ssb(eph, "moon", jd)
    ref = np.zeros((len(jd), len(gm), 3))
    ref[:, mc.EARTH_I] = ref_e
    ref[:, mc.MOON_I] = ref_m
    ref_lon = np.arctan2((ref_m - ref_e)[:, 1], (ref_m - ref_e)[:, 0])

    sol = mc.integrate_v2(y0, gm, cfg, 0.0, DAYS, offsets,
                          rtol=rtol, atol=rtol / 10.0)
    dlon, _, _ = mc.moon_dlon_arcsec(mc.sol_positions(sol), ref)
    np.savez(Path(__file__).resolve().parent /
             f"diag_ndot_residual{suffix}.npz",
             jd=jd, dlon_arcsec=dlon)
    # 自前 − DE440 の差系列の 2 次係数 = δṅ (モデル − DE440)
    dlon_rad_unwrapped = np.unwrap(np.radians(dlon / 3600.0))
    delta_ndot = fit_ndot_cy2(offsets, dlon_rad_unwrapped)
    print(f"max|dlon| 200yr = {np.abs(dlon).max():.2f} arcsec",
          flush=True)
    print(f"delta_ndot (model - DE440, from dlon fit) = "
          f"{delta_ndot:.2f} arcsec/cy^2", flush=True)
    # 参考: DE440 自身と自前それぞれの ṅ (同一サンプリング)
    my_pos = mc.sol_positions(sol)
    my_lon = np.unwrap(np.arctan2(
        (my_pos[:, mc.MOON_I] - my_pos[:, mc.EARTH_I])[:, 1],
        (my_pos[:, mc.MOON_I] - my_pos[:, mc.EARTH_I])[:, 0]))
    print(f"ndot model = {fit_ndot_cy2(offsets, my_lon):.2f}, "
          f"ndot DE440 = {fit_ndot_cy2(offsets, np.unwrap(ref_lon)):.2f}",
          flush=True)


if __name__ == "__main__":
    main()
