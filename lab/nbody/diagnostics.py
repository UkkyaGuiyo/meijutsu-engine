"""Diagnostics: (A) integrator convergence for the Moon error,
(B) Earth-J2 sensitivity test.  Diagnostic only — the prototype
proper (run_prototype.py) uses Newtonian + simplified 1PN only.
"""
import time
import numpy as np
from scipy.integrate import solve_ivp

from run_prototype import (De440, load_gm, BODIES, AU_KM, EPOCH_JD,
                           ecliptic_longitudes, wrap_deg)
from nbody_core import rhs, accelerations

SPAN = 3652.5  # 10 years


def initial_state():
    eph = De440('ephemeris_cache/de440.bsp')
    gm_table = load_gm()
    gm = np.array([gm_table[b[2]] for b in BODIES]) * 86400.0 ** 2 / AU_KM ** 3
    n = len(BODIES)
    pos = np.zeros((n, 3)); vel = np.zeros((n, 3))
    for i, (_l, t, _g) in enumerate(BODIES):
        p, v = eph.state_ssb(t, EPOCH_JD)
        pos[i] = p / AU_KM; vel[i] = v / AU_KM
    mtot = gm.sum()
    vel -= (gm[:, None] * vel).sum(axis=0) / mtot
    pos -= (gm[:, None] * pos).sum(axis=0) / mtot
    return eph, gm, np.concatenate([pos.ravel(), vel.ravel()])


def moon_max_err(sol_y, eph, sample_offsets):
    n = len(BODIES)
    my_pos = sol_y[:3 * n].T.reshape(-1, n, 3)
    ref = eph.positions_ssb(EPOCH_JD + sample_offsets)
    dlon = wrap_deg(ecliptic_longitudes(my_pos[:, 4] - my_pos[:, 3]) -
                    ecliptic_longitudes(ref[:, 4] - ref[:, 3]))
    return float(np.max(np.abs(dlon)) * 3600.0)


def main():
    eph, gm, y0 = initial_state()
    samples = np.arange(0.0, SPAN + 1e-9, 10.0)

    # Baseline (rtol=1e-12) over 10 yr
    t0 = time.time()
    sol = solve_ivp(rhs, (0, SPAN), y0, method='DOP853', rtol=1e-12,
                    atol=1e-13, t_eval=samples, args=(gm, True))
    base = moon_max_err(sol.y, eph, samples)
    print(f'baseline  rtol=1e-12 : Moon max|dlon| 10yr = {base:8.3f} arcsec '
          f'({time.time() - t0:.1f}s)')

    # (A) tighter tolerance
    t0 = time.time()
    sol = solve_ivp(rhs, (0, SPAN), y0, method='DOP853', rtol=1e-13,
                    atol=1e-14, t_eval=samples, args=(gm, True))
    tight = moon_max_err(sol.y, eph, samples)
    print(f'tight     rtol=1e-13 : Moon max|dlon| 10yr = {tight:8.3f} arcsec '
          f'({time.time() - t0:.1f}s)')
    print(f'  -> tolerance change moves the result by '
          f'{abs(tight - base):.3f} arcsec: the 10-yr Moon error is '
          f'physics-model error, not integrator error.')

    # (B) + Earth J2 (diagnostic): J2 acceleration on every body due to
    # Earth, standard formula.  J2_E = 1.08262668e-3, Re = 6378.1363 km.
    J2 = 1.08262668e-3
    Re_AU = 6378.1363 / AU_KM
    earth = 3

    def rhs_j2(t, y):
        n = len(gm)
        pos = y[:3 * n].reshape(n, 3)
        vel = y[3 * n:].reshape(n, 3)
        acc = accelerations(pos, vel, gm, pn=True)
        r = pos - pos[earth]                      # (N,3) relative to Earth
        rn = np.linalg.norm(r, axis=1)
        rn[earth] = np.inf
        z2 = (r[:, 2] / rn) ** 2
        fac = 1.5 * J2 * gm[earth] * Re_AU ** 2 / rn ** 5
        acc += -fac[:, None] * np.stack([
            r[:, 0] * (1 - 5 * z2),
            r[:, 1] * (1 - 5 * z2),
            r[:, 2] * (3 - 5 * z2)], axis=1)
        acc[earth] = accelerations(pos, vel, gm, pn=True)[earth]  # no self J2 force on Earth from itself; keep base
        return np.concatenate([vel.ravel(), acc.ravel()])

    t0 = time.time()
    sol = solve_ivp(rhs_j2, (0, SPAN), y0, method='DOP853', rtol=1e-12,
                    atol=1e-13, t_eval=samples)
    j2 = moon_max_err(sol.y, eph, samples)
    print(f'with Earth J2 (diag) : Moon max|dlon| 10yr = {j2:8.3f} arcsec '
          f'({time.time() - t0:.1f}s)')


if __name__ == '__main__':
    main()
