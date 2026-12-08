"""N-body integrator prototype (lab experiment, NOT product code).

Physics:
  - Newtonian gravity between all pairs.
  - Simplified 1PN (post-Newtonian) correction applied pairwise in the
    dominant-source form (the standard test-particle 1PN acceleration,
    applied symmetrically to each pair).  This is a reduced form of the
    EIH equations, sufficient to reproduce e.g. Mercury's perihelion
    advance to first order.

Units: AU, day, AU^3/day^2 for GM.  Frame: ICRF (J2000 equatorial),
solar-system barycentric, exactly as delivered by the SPICE kernel.

No IMCCE coefficient data (VSOP87 / ELP / TOP2013) is used anywhere.
Initial conditions and GM values come from JPL DE440 products
(see run_prototype.py for provenance).
"""

import numpy as np

C_AU_DAY = 299792.458 * 86400.0 / 149597870.7  # speed of light, AU/day


def accelerations(pos, vel, gm, pn=True):
    """Return accelerations (AU/day^2) for N bodies.

    pos, vel: (N, 3) arrays.  gm: (N,) array of GM in AU^3/day^2.
    """
    n = len(gm)
    acc = np.zeros_like(pos)
    # Pairwise vectors: r[i,j] = pos[i] - pos[j]
    r = pos[:, None, :] - pos[None, :, :]          # (N, N, 3)
    v = vel[:, None, :] - vel[None, :, :]          # (N, N, 3)
    dist2 = np.einsum('ijk,ijk->ij', r, r)
    np.fill_diagonal(dist2, np.inf)
    dist = np.sqrt(dist2)
    inv_r3 = 1.0 / (dist2 * dist)

    # Newtonian: a_i = -sum_j gm_j * r_ij / |r_ij|^3
    acc -= np.einsum('j,ij,ijk->ik', gm, inv_r3, r)

    if pn:
        # Simplified 1PN, pairwise dominant-source form.
        # For source j acting on i (r = x_i - x_j, v = v_i - v_j):
        #   a += gm_j/(c^2 |r|^3) * [ (4 gm_j/|r| - v^2) r + 4 (r.v) v ]
        v2 = np.einsum('ijk,ijk->ij', v, v)
        rdotv = np.einsum('ijk,ijk->ij', r, v)
        gm_j = gm[None, :]                                    # (1, N)
        coef = gm_j * inv_r3 / (C_AU_DAY ** 2)                # (N, N)
        bracket = (4.0 * gm_j / dist - v2)                    # (N, N)
        pn_acc = coef[:, :, None] * (
            bracket[:, :, None] * r + 4.0 * rdotv[:, :, None] * v
        )
        acc += pn_acc.sum(axis=1)
    return acc


def rhs(t, y, gm, pn=True):
    n = len(gm)
    pos = y[:3 * n].reshape(n, 3)
    vel = y[3 * n:].reshape(n, 3)
    acc = accelerations(pos, vel, gm, pn=pn)
    return np.concatenate([vel.ravel(), acc.ravel()])


def total_energy(y, gm):
    """Newtonian total energy per unit... (sum over bodies, AU^2/day^2 * gm units)."""
    n = len(gm)
    pos = y[:3 * n].reshape(n, 3)
    vel = y[3 * n:].reshape(n, 3)
    ke = 0.5 * np.sum(gm[:, None] * vel ** 2)
    pe = 0.0
    for i in range(n):
        for j in range(i + 1, n):
            d = np.linalg.norm(pos[i] - pos[j])
            pe -= gm[i] * gm[j] / d
    return ke + pe
