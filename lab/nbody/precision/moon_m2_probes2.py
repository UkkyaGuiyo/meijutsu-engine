"""M2 補助プローブ: τ_E=0 基準 run (PZ) と、ȧ/ė 診断の是正。

- PZ (τ_E=0, τ_M=0) を積分し、本セットアップでの潮汐合計
  ṅ_tidal(τ_E, τ_M) = ṅ(τ_E, τ_M) - ṅ(PZ) を確定する。
- ȧ/ė はオスキュレーティング要素の日次値が月周期のエイリアシングを
  受けるため、近点月 (27.5546 日) ブロック平均した要素で測り直す。
  診断法自体は DE440 の相対状態に同じ処理をして検証する
  (期待値: ȧ ≒ +38.08 mm/yr、ė ≒ +1.9e-11/yr、Williams et al. 2014)。
- P0/PM を日次状態つきで再積分し (決定的に同一軌道を再現)、
  是正した診断で寄与を測る。

出力: moon_m2_probes2.json
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(LAB))

import moon_common as mc  # noqa: E402
from moon_run_lib import (EARTH_I, MOON_I, orbital_diagnostics,  # noqa: E402
                          run_moon_series)
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    AU_KM, EPOCH_JD_TDB as EPOCH)

TAU_M = 9971.112090897583
SPAN = 36525.0
BLOCK = 27.554549878  # 近点月 [日]


def elements(jd_daily, rel_pos, rel_vel, gm):
    mu = gm[EARTH_I] + gm[MOON_I]
    r = np.linalg.norm(rel_pos, axis=1)
    v2 = np.einsum('ij,ij->i', rel_vel, rel_vel)
    a = 1.0 / (2.0 / r - v2 / mu)
    h = np.cross(rel_pos, rel_vel)
    evec = np.cross(rel_vel, h) / mu - rel_pos / r[:, None]
    return a, np.linalg.norm(evec, axis=1)


def block_rates(jd_daily, a, ecc):
    """近点月ブロック平均した a, e の線形トレンドを返す。"""
    t_day = jd_daily - EPOCH
    bid = np.floor(t_day / BLOCK).astype(int)
    tc, am, em = [], [], []
    for b in np.unique(bid):
        sel = bid == b
        if sel.sum() >= 20:
            tc.append(t_day[sel].mean())
            am.append(a[sel].mean())
            em.append(ecc[sel].mean())
    tc = np.array(tc) / 365.25
    am, em = np.array(am), np.array(em)
    return {"adot_mm_per_yr": float(np.polyfit(tc, am, 1)[0]
                                    * AU_KM * 1e6),
            "edot_per_yr": float(np.polyfit(tc, em, 1)[0]),
            "a_mean_AU": float(am.mean()), "e_mean": float(em.mean()),
            "n_blocks": int(len(tc))}


def _state_ssb_array(kernel, chain, target, jd):
    pos = None
    vel = None
    cur = target
    while cur != 0:
        seg = kernel[chain[cur], cur]
        p, v = seg.compute_and_differentiate(np.asarray(jd), 0.0)
        pos = p if pos is None else pos + p
        vel = v if vel is None else vel + v
        cur = chain[cur]
    return pos, vel  # (3, S) km, km/day


def de440_reference_diag(gm):
    from jplephem.spk import SPK
    kernel = SPK.open(str(mc.CACHE / "de440.bsp"))
    chain = {s.target: s.center for s in kernel.segments}
    jd = EPOCH + np.arange(0.0, SPAN + 1.0, 1.0)
    pe, ve = _state_ssb_array(kernel, chain, 399, jd)
    pm, vm = _state_ssb_array(kernel, chain, 301, jd)
    rel_pos = (pm - pe).T / AU_KM
    rel_vel = (vm - ve).T / AU_KM
    a, ecc = elements(jd, rel_pos, rel_vel, gm)
    return block_rates(jd, a, ecc)


def run(tag, tau_e, tau_m):
    r = run_moon_series(tau_e=tau_e, tau_m=tau_m, sign=+1,
                        span_days=SPAN, grid=1.0)
    diag = orbital_diagnostics(r["jd_daily"], r["rel_pos"],
                                r["rel_vel"], r["gm"])
    a, ecc = elements(r["jd_daily"], r["rel_pos"], r["rel_vel"],
                      r["gm"])
    rates = block_rates(r["jd_daily"], a, ecc)
    out = {"tag": tag, "tau_e": tau_e, "tau_m": tau_m,
           "ndot_total_fit": diag["ndot_arcsec_per_cy2"],
           **rates, "steps": r["steps"],
           "seconds": round(r["seconds"], 1)}
    print(json.dumps(out, ensure_ascii=False), flush=True)
    return out


def main():
    # gm は run_moon_series と同じもの (final 系) を使う
    import final_run
    _y0, gm, _eph = final_run.load_y0()
    out = {}
    out["DE440_reference_block_diag"] = de440_reference_diag(gm)
    print("DE440 ref:", json.dumps(out["DE440_reference_block_diag"]),
          flush=True)
    pz = run("PZ_zero", 0.0, 0.0)
    p0 = run("P0_base", 641.6, 0.0)
    pm = run("PM_taum", 641.6, TAU_M)
    out["PZ"] = pz
    out["P0"] = p0
    out["PM"] = pm
    ndot = {k: v["ndot_total_fit"] for k, v in
            (("PZ", pz), ("P0", p0), ("PM", pm))}
    out["tidal_totals"] = {
        "P0_tidal_total": ndot["P0"] - ndot["PZ"],
        "PM_tidal_total": ndot["PM"] - ndot["PZ"],
        "anchor": -25.82,
        "P0_minus_anchor": (ndot["P0"] - ndot["PZ"]) + 25.82,
    }
    out["moon_tide_contributions"] = {
        "d_ndot": ndot["PM"] - ndot["P0"],
        "d_adot_mm_per_yr": pm["adot_mm_per_yr"]
        - p0["adot_mm_per_yr"],
        "d_edot_per_yr": pm["edot_per_yr"] - p0["edot_per_yr"],
    }
    (HERE / "moon_m2_probes2.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1))
    print(json.dumps(out, ensure_ascii=False, indent=1), flush=True)


if __name__ == "__main__":
    main()
