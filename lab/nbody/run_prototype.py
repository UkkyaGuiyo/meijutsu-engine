"""Prototype driver: integrate Sun + 8 planets + Moon + Pluto from
JPL DE440 initial conditions (epoch J2000.0) with our own N-body
integrator, then compare against DE440 itself over 2000-2050.

Provenance
----------
- Initial conditions: JPL DE440 SPICE kernel (de440.bsp), barycentric
  ICRF state vectors at JD 2451545.0 TDB, read via jplephem.
  DE440 is used ONLY as the source of initial conditions and as the
  validation oracle, exactly the role E.L.I.S. research #19 confirmed
  as unproblematic.
  Source: Park et al. 2021, AJ 161:105 (doi:10.3847/1538-3881/abd414).
- GM values: NAIF PCK file gm_de440.tpc (DE440 values reset from the
  DE440 NAVIO "ASTRO-VALUES" file; provided by JPL/NAIF, 2022-11-28).
- No IMCCE coefficient data (VSOP87 / ELP / TOP2013) is used.

Bodies integrated (11): Sun, Mercury, Venus, Earth, Moon,
Mars barycenter, Jupiter barycenter, Saturn barycenter,
Uranus barycenter, Neptune barycenter, Pluto barycenter.
(DE440 itself represents Mars and the outer planets as system
barycenters; we integrate exactly those point masses with the
corresponding DE440 system GM values.  Earth and Moon are separate.)
"""

import json
import re
import time

import numpy as np
from jplephem.spk import SPK
from scipy.integrate import solve_ivp

from nbody_core import rhs, total_energy

AU_KM = 149597870.7  # exact, IAU 2012
DAY_S = 86400.0

CACHE = 'ephemeris_cache'

# (label, SPICE target id, GM source id in gm_de440.tpc)
BODIES = [
    ('Sun',              10,  10),
    ('Mercury',         199, 199),
    ('Venus',           299, 299),
    ('Earth',           399, 399),
    ('Moon',            301, 301),
    ('MarsBary',          4,   4),
    ('JupiterBary',       5,   5),
    ('SaturnBary',        6,   6),
    ('UranusBary',        7,   7),
    ('NeptuneBary',       8,   8),
    ('PlutoBary',         9,   9),
]

EPOCH_JD = 2451545.0          # J2000.0 (TDB)
SPAN_DAYS = 18263.0           # 2000-01-01 12:00 TDB -> 2050-01-01 12:00 TDB
SAMPLE_STEP_DAYS = 10.0


def load_gm():
    text = open(f'{CACHE}/gm_de440.tpc').read()
    gm = {}
    for m in re.finditer(r'BODY(\d+)_GM\s*=\s*\(\s*([0-9.EDed+-]+)\s*\)', text):
        gm[int(m.group(1))] = float(m.group(2).replace('D', 'E').replace('d', 'e'))
    return gm


class De440:
    """Minimal SSB-relative state reader over the DE440 SPICE kernel."""

    def __init__(self, path):
        self.kernel = SPK.open(path)
        self.chain = {}   # target -> center
        for s in self.kernel.segments:
            self.chain[s.target] = s.center

    def state_ssb(self, target, jd):
        """Position (km) and velocity (km/day) w.r.t. SSB at JD (TDB)."""
        pos = np.zeros(3)
        vel = np.zeros(3)
        cur = target
        while cur != 0:
            seg = self.kernel[self.chain[cur], cur]
            p, v = seg.compute_and_differentiate(jd, 0.0)
            pos = pos + p
            vel = vel + v
            cur = self.chain[cur]
        return pos, vel

    def positions_ssb(self, jd_array):
        """(S, N, 3) SSB-relative positions in AU for all BODIES."""
        out = np.zeros((len(jd_array), len(BODIES), 3))
        for k, jd in enumerate(jd_array):
            for i, (_l, target, _g) in enumerate(BODIES):
                p, _v = self.state_ssb(target, jd)
                out[k, i] = p / AU_KM
        return out


EPS0_RAD = np.radians(84381.448 / 3600.0)  # J2000 mean obliquity (IAU 1976)


def ecliptic_longitudes(pos_rel):
    """pos_rel: (..., 3) ICRF positions relative to Earth -> longitudes (deg)."""
    x, y, z = pos_rel[..., 0], pos_rel[..., 1], pos_rel[..., 2]
    ce, se = np.cos(EPS0_RAD), np.sin(EPS0_RAD)
    ye = ce * y + se * z
    return np.degrees(np.arctan2(ye, x)) % 360.0


def wrap_deg(d):
    return (d + 180.0) % 360.0 - 180.0


def main():
    eph = De440(f'{CACHE}/de440.bsp')

    gm_table = load_gm()
    gm_km = np.array([gm_table[g] for _l, _t, g in BODIES])
    gm = gm_km * DAY_S ** 2 / AU_KM ** 3  # AU^3/day^2

    n = len(BODIES)
    pos0 = np.zeros((n, 3))
    vel0 = np.zeros((n, 3))
    for i, (_l, target, _g) in enumerate(BODIES):
        p_km, v_km_day = eph.state_ssb(target, EPOCH_JD)
        pos0[i] = p_km / AU_KM
        vel0[i] = v_km_day / AU_KM
    # Enforce exact barycentric rest frame (removes sub-mm/s level
    # rounding residue from the kernel reads).
    mtot = gm.sum()
    vel0 -= (gm[:, None] * vel0).sum(axis=0) / mtot
    pos0 -= (gm[:, None] * pos0).sum(axis=0) / mtot

    y0 = np.concatenate([pos0.ravel(), vel0.ravel()])
    e0 = total_energy(y0, gm)

    sample_offsets = np.arange(0.0, SPAN_DAYS + 1e-9, SAMPLE_STEP_DAYS)
    t_eval = EPOCH_JD + sample_offsets

    print('integrating 2000-2050 (DOP853, rtol=1e-12, atol=1e-13, 1PN on) ...',
          flush=True)
    t_start = time.time()
    sol = solve_ivp(rhs, (0.0, SPAN_DAYS), y0, method='DOP853',
                    rtol=1e-12, atol=1e-13, t_eval=sample_offsets,
                    dense_output=True,
                    args=(gm, True))
    t_integration = time.time() - t_start
    assert sol.success, sol.message
    print(f'  done in {t_integration:.1f}s, rhs_evals={sol.nfev}', flush=True)

    my_pos = sol.y[:3 * n].T.reshape(-1, n, 3)      # (S, N, 3) SSB-relative
    e1 = total_energy(sol.y[:, -1], gm)
    energy_rel_drift = abs((e1 - e0) / e0)

    print('querying DE440 at sample epochs ...', flush=True)
    ref_pos = eph.positions_ssb(t_eval)

    earth_idx = 3
    results = {'bodies': {}, 'meta': {
        'integration_seconds': t_integration,
        'rhs_evals': int(sol.nfev),
        'accepted_steps': int(len(sol.t)),
        'energy_rel_drift': energy_rel_drift,
        'n_samples': int(len(sample_offsets)),
        'span_days': SPAN_DAYS,
    }}

    for i, (label, _t, _g) in enumerate(BODIES):
        if label == 'Earth':
            continue
        my_rel = my_pos[:, i] - my_pos[:, earth_idx]
        ref_rel = ref_pos[:, i] - ref_pos[:, earth_idx]
        dlon = wrap_deg(ecliptic_longitudes(my_rel) -
                        ecliptic_longitudes(ref_rel))
        arcsec = np.abs(dlon) * 3600.0
        dist_km = np.linalg.norm(my_rel - ref_rel, axis=1) * AU_KM
        # Error growth profile: max within each decade of the span.
        decades = {}
        for d in range(5):
            sel = slice(d * 365, (d + 1) * 366)
            decades[f'{2000 + d * 10}s'] = float(arcsec[sel].max())
        results['bodies'][label] = {
            'max_abs_dlon_arcsec': float(arcsec.max()),
            'rms_dlon_arcsec': float(np.sqrt((arcsec ** 2).mean())),
            'final_abs_dlon_arcsec': float(arcsec[-1]),
            'max_pos_diff_km': float(dist_km.max()),
            'max_by_decade_arcsec': decades,
        }
        print(f'  {label:12s} max|dlon| = {arcsec.max():10.3f} arcsec   '
              f'rms = {results["bodies"][label]["rms_dlon_arcsec"]:8.3f}   '
              f'max|dpos| = {dist_km.max():12.1f} km', flush=True)

    # Earth itself: compare SSB-relative (barycentric) longitude is
    # meaningless geocentrically; report position difference instead.
    dist_e = np.linalg.norm(my_pos[:, 3] - ref_pos[:, 3], axis=1) * AU_KM
    results['bodies']['Earth'] = {
        'max_pos_diff_km_ssb': float(dist_e.max()),
        'final_pos_diff_km_ssb': float(dist_e[-1]),
    }
    print(f'  Earth (SSB)  max|dpos| = {dist_e.max():12.1f} km', flush=True)

    # ---- Chebyshev fit feasibility demo ---------------------------------
    # Fit the integrated Moon geocentric position and Mars-barycenter SSB
    # position over short segments; report the fit residual.  This tests
    # the productisation path: integrate once, then ship our own
    # Chebyshev coefficient files (the same production method DE uses).
    from numpy.polynomial import chebyshev as C
    dense = sol.sol
    cheb = {}
    for label, idx, seg_days, deg in [('Moon', 4, 8.0, 12),
                                      ('MarsBary', 5, 32.0, 14)]:
        t0 = 9000.0  # arbitrary offset inside the span (~2024-08)
        tt = np.linspace(t0, t0 + seg_days, 400)
        yy = dense(tt)
        pp = yy[:3 * n].reshape(n, 3, -1)
        if label == 'Moon':
            series = pp[idx] - pp[earth_idx]     # geocentric, (3, S)
        else:
            series = pp[idx]                     # SSB, (3, S)
        fits = [C.Chebyshev.fit(tt - t0, series[c], deg) for c in range(3)]
        fit_pos = np.array([f(tt - t0) for f in fits]).T     # (S, 3)
        pos_err_km = float(np.max(np.linalg.norm(fit_pos - series.T, axis=1))
                           * AU_KM)
        entry = {'segment_days': seg_days, 'degree': deg,
                 'max_pos_fit_err_km': pos_err_km}
        if label == 'Moon':
            dlon = wrap_deg(ecliptic_longitudes(fit_pos) -
                            ecliptic_longitudes(series.T))
            entry['max_lon_fit_err_arcsec'] = float(np.max(np.abs(dlon))
                                                    * 3600.0)
        cheb[label] = entry
        print(f'  chebyshev {label}: seg={seg_days}d deg={deg} '
              f'max pos err={pos_err_km:.4f} km', flush=True)
    results['chebyshev_demo'] = cheb

    with open('results.json', 'w') as f:
        json.dump(results, f, indent=2)
    print('wrote results.json', flush=True)


if __name__ == '__main__':
    main()
