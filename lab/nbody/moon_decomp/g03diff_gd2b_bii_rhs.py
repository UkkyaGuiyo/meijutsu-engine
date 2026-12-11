"""G03-DIFF GD-2b B-ii dedicated precision-native right-hand sides
and precision-preserving conversion / reference entry points.

Authority: G03_DIFF_BII_FORMAL_SPEC_v6.md (B-ii formal time
integration specification v6), sections 1.2, 1.4 and 1.7, accepted
with conditions by verdict EVP/1-20261211-438. This module is a
NEW file created under the creation-preparation permission of
specification section 8 step (2). It is subject to E.L.I.S.'s
source audit together with the runner
(g03diff_gd2b_bii_run.py); nothing in this module has been
executed under the formal integration, and importing it performs
no integration.

Contents (specification v6 section 1.2): the five precision-native
routes, every one of which REQUIRES a forcing term a_p (passing
None raises; the B-ii routes are never used without forcing):

  RHS-1  method (1) (12-dim coupled nonlinear difference) + a_p,
         longdouble                                  -> A1 main
  RHS-2  method (2) (12-dim coupled variational) + a_p,
         longdouble                                  -> A1 main
  RHS-3  method (1) + a_p, mpf (caller's dps; the runner uses
         dps 50)                                     -> A2 control
  RHS-4  method (2) + a_p, mpf                       -> A2 control
  RHS-5  perturbed single arm (6-dim) + a_p, longdouble
                                                       -> restoration

No route performs a float() downgrade conversion anywhere: the
formulas are the core module's formulas (spec v2 section 3.1
stabilised difference identity, section 3.5 analytic Jacobian)
written out in the working arithmetic, mirroring the accepted
precedents (g03diff_gd2b_r4._rhs_ld for method (1) in longdouble,
g03diff_gd2b_gate2._rhs2_ld / _rhs2_mp for method (2), and
g03diff_bii_audit._delta_accel_mp for the mpf difference
acceleration). The float64 core functions
(g03diff_gd2b_core.make_rhs_*) are NOT used as right-hand sides
here (specification section 1.2).

Section 1.7 exact conversion: longdouble_to_mpf_exact is THE
single longdouble -> mpf conversion of this integration. It
decomposes the longdouble into sign, INTEGER mantissa and
power-of-two exponent from the raw 80-bit extended
representation, and constructs the mpf from that decomposition
(mpmath.libmp.from_man_exp), so the mpf value is mathematically
exactly the longdouble value at ANY working precision of the
caller (EVP-440 R1: the earlier float64 hi/lo split summed the
pair at the caller's mp.dps and lost the lo term at the default
dps 15; that construction is replaced, not patched). float()
is never applied to a longdouble on this path
(float(np.longdouble) would round to 53 bits). The variational reference entry point
(integrate_variational_exact) feeds the Taylor engine's series
machinery (g03diff_gd2b_taylor._var_coeffs / _tail3 / _eval3)
with exactly converted mpf inputs, mirroring the audited
construction of g03diff_bii_audit._integrate_variational_mpvec;
g03diff_gd2b_taylor.integrate_variational itself is NOT called,
because its internal _vec / _mpf conversions pass through
float64 (specification section 1.7). Reference (3) accepts
caller-prepared mpf vectors through
integrate_arms_mpvec_monotonic (EVP-444 R4-A): the frozen
engine's own integrate_arms_mpvec measures its cost cap on the
wall clock, so this module reproduces its stepping loop with
the same series machinery and the time management alone
unified to CLOCK_MONOTONIC; the frozen file is not modified.

Case-table decimals (specification sections 1.3 / 1.6 and the
EVP-434 implementation note): the case table is loaded a second
time with json parse_float=Decimal, so the stored decimal texts
-- basis.d_hat above all -- are the canonical values. d_hat is
NEVER recomputed from e_r / e_t and never renormalised. The
forcing vector a_p for A1 is built by forming the product
beta * g0 * d_hat in mpf at dps 80 from the Decimal definitions
and rounding ONCE to longdouble (round-to-nearest-even on the
integer mantissa, mpf_to_longdouble_rounded); this is the
construction whose bit-exactness the pre-start anchor of
specification section 1.3 (method A) verifies against an
independently built expectation. A2's inputs are the exact
conversions of A1's actual longdouble inputs (section 1.7 A2
input policy), never regenerated at higher precision.

Leaf discipline (specification section 5.3 item 7, method A):
this module creates no process, imports no process-creation
facility, and performs no file I/O beyond reading the case
table at import of the decimal copy. It is part of the child
side code of the runner's execution units.
"""

import json
import os
import sys
from decimal import Decimal

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))

CASES_PATH = os.path.join(HERE, "g03diff_gd2b_cases.json")

# dps at which the a_p product is formed before its single
# rounding to longdouble (specification section 1.3, method A:
# the expectation is built at dps 80 from the decimal definitions)
DPS_AP_BUILD = 80


# ----------------------------------------------------------------------
# case table, decimal-preserving copy
# ----------------------------------------------------------------------

def load_case_table_decimal():
    """The fixed case table parsed with parse_float=Decimal.

    Every JSON number that is written with a fractional/exponent
    part arrives as a Decimal holding the stored decimal text
    exactly; integers stay ints. The dynamical inputs of the
    B-ii integration (initial state, mu, g0, basis vectors,
    beta) are taken from THIS copy, never from a float64 parse
    (EVP-434 implementation note)."""
    with open(CASES_PATH, encoding="utf-8") as fh:
        return json.load(fh, parse_float=Decimal)


def decimal_to_longdouble(d):
    """Decimal -> longdouble by decimal-string parsing (numpy's
    strtold path is correctly rounded)."""
    return np.longdouble(str(d))


def decimal_to_mpf(d):
    """Decimal -> mpf, parsed at a fixed 80-digit working
    precision regardless of the caller's mp.dps (EVP-440 R1:
    the parse must not depend on the ambient precision). The
    stored decimals carry at most 18 significant digits, so the
    parse is correctly rounded far beyond the input's own
    precision and the stored value is the decimal's value to
    80 digits."""
    from mpmath import mp, mpf
    with mp.workdps(80):
        return mpf(str(d))


# ----------------------------------------------------------------------
# section 1.7: the single exact longdouble -> mpf conversion
# ----------------------------------------------------------------------

# The integer-mantissa decomposition below is defined for the
# 80-bit extended longdouble format (sign bit, 15-bit exponent
# with bias 16383, 64-bit mantissa with an explicit integer
# bit), identified by nmant == 63 and maxexp == 16384. On any
# other format the conversion refuses (fail closed) instead of
# silently producing an inexact value; the runner's environment
# record pins this format property at pre-start.
_LD_FORMAT_OK = (
    sys.byteorder == "little"
    and np.finfo(np.longdouble).nmant == 63
    and np.finfo(np.longdouble).maxexp == 16384
    and np.longdouble(1).itemsize >= 10)


def _decompose_longdouble(x):
    """Decompose a finite longdouble x into (sign, man, exp2)
    with x == (-1)**sign * man * 2**exp2 exactly, by extracting
    the integer mantissa from the raw representation (bytes
    0..7: the 64-bit mantissa, little-endian; bytes 8..9: sign
    and the 15-bit biased exponent). For a subnormal (exponent
    field 0) the effective unbiased exponent is -16382."""
    raw = np.array([x], dtype=np.longdouble).tobytes()
    man = int.from_bytes(raw[0:8], "little")
    se = int.from_bytes(raw[8:10], "little")
    sign = (se >> 15) & 1
    efield = se & 0x7FFF
    e_unbiased = -16382 if efield == 0 else efield - 16383
    return sign, man, e_unbiased - 63


def longdouble_to_mpf_exact(x):
    """Exact conversion of one longdouble value to mpf, by the
    integer-mantissa construction of specification section 1.7.

    The longdouble is decomposed into sign, integer mantissa
    and power-of-two exponent (_decompose_longdouble) and the
    mpf is built from that decomposition with
    mpmath.libmp.from_man_exp. The construction is carried out
    under a raised working precision (mp.workprec) because
    mpf() construction itself rounds to the ambient precision;
    at 200 bits the 64-bit mantissa is represented exactly, and
    the stored mpf value thereafter equals the longdouble value
    mathematically, WHATEVER the caller's mp.dps is -- in
    particular in a fresh process at the default dps 15
    (EVP-440 R1). No float() is applied anywhere on this path.
    """
    from mpmath import mp, mpf
    from mpmath.libmp import from_man_exp
    x = np.longdouble(x)
    if x == 0:
        return mpf(0)
    if not np.isfinite(x):
        raise ValueError("longdouble_to_mpf_exact: non-finite "
                         "input")
    if not _LD_FORMAT_OK:
        raise RuntimeError(
            "longdouble_to_mpf_exact: this platform's "
            "longdouble is not the 80-bit extended format the "
            "integer-mantissa decomposition is defined for; "
            "refusing an inexact conversion")
    sign, man, exp2 = _decompose_longdouble(x)
    with mp.workprec(200):
        return mpf(from_man_exp(-man if sign else man, exp2,
                                256, "n"))


def vec_longdouble_to_mpf(vec):
    """Exact conversion of a longdouble vector (list or ndarray)
    to a list of mpf, component by component."""
    return [longdouble_to_mpf_exact(v) for v in vec]


def mpf_to_longdouble_rounded(v):
    """Correctly rounded (nearest, ties to even) conversion of an
    mpf to longdouble, by integer-mantissa arithmetic.

    The mpf value is sign * man * 2**exp with man a nonnegative
    integer of bc bits (mpmath's internal representation). If
    bc > 64 the mantissa is shifted down with round-to-nearest-
    even on the dropped bits; the resulting 64-bit mantissa is
    exactly representable in longdouble, and np.ldexp applies
    the binary exponent exactly. Used for the single rounding
    of the a_p expectation (specification section 1.3, method A)
    and for returning multiprecision local propagations to the
    longdouble working arithmetic."""
    from mpmath import mpf
    if v == 0:
        return np.longdouble(0)
    sign, man, exp, bc = v._mpf_
    if bc > 64:
        shift = bc - 64
        dropped = man & ((1 << shift) - 1)
        man = man >> shift
        half = 1 << (shift - 1)
        if dropped > half or (dropped == half and (man & 1)):
            man += 1
        exp += shift
        if man == (1 << 64):
            man >>= 1
            exp += 1
    out = np.ldexp(np.longdouble(man), int(exp))
    return -out if sign else out


# ----------------------------------------------------------------------
# canonical dynamical inputs (Decimal definitions -> longdouble)
# ----------------------------------------------------------------------

def canonical_inputs_ld(dec_doc, case_dec):
    """The dynamical inputs of one B-ii case in longdouble,
    built from the Decimal case table only.

    Returns a dict with:
      r0, u0   initial state (case table initial_state)
      mu       gravitational parameter (case table constants)
      a_p      forcing vector, built by build_ap_longdouble
      beta     the case's beta as a Decimal (record)
    delta(0) = 0 for every B-ii case (case table definition),
    so the 12-component initial state is (r0, u0, 0, 0)."""
    init = dec_doc["initial_state"]
    r0 = np.array([decimal_to_longdouble(d) for d in init["r0"]],
                  dtype=np.longdouble)
    u0 = np.array([decimal_to_longdouble(d) for d in init["u0"]],
                  dtype=np.longdouble)
    mu = decimal_to_longdouble(dec_doc["constants"]["mu"])
    a_p = build_ap_longdouble(dec_doc, case_dec)
    return {"r0": r0, "u0": u0, "mu": mu, "a_p": a_p,
            "beta": case_dec["beta"]}


def build_ap_longdouble(dec_doc, case_dec):
    """a_p = beta * g0 * d_hat in longdouble, constructed by
    specification section 1.3 method A: the product is formed in
    mpf at dps 80 from the Decimal definitions (beta of the
    case, g0 of the orbit record, and the STORED d_hat of the
    basis record -- never recomputed from e_r / e_t, never
    renormalised) and rounded ONCE to longdouble."""
    from mpmath import mp
    old_dps = mp.dps
    mp.dps = DPS_AP_BUILD
    try:
        beta = decimal_to_mpf(case_dec["beta"])
        g0 = decimal_to_mpf(dec_doc["orbit"]["g0"])
        bg = beta * g0
        out = np.empty(3, dtype=np.longdouble)
        for i in range(3):
            d_i = decimal_to_mpf(dec_doc["basis"]["d_hat"][i])
            out[i] = mpf_to_longdouble_rounded(bg * d_i)
        return out
    finally:
        mp.dps = old_dps


def ap_expectation_mpf(dec_doc, case_dec):
    """The unrounded a_p expectation in mpf at dps 80, from the
    Decimal definitions (specification section 1.3 item 3 (a)).
    The runner's pre-start compares the production a_p against
    an independently built expectation; this function is the
    RHS-side record of the same mathematical definition, kept
    for the source audit."""
    from mpmath import mp
    old_dps = mp.dps
    mp.dps = DPS_AP_BUILD
    try:
        beta = decimal_to_mpf(case_dec["beta"])
        g0 = decimal_to_mpf(dec_doc["orbit"]["g0"])
        return [beta * g0 * decimal_to_mpf(d)
                for d in dec_doc["basis"]["d_hat"]]
    finally:
        mp.dps = old_dps


# ----------------------------------------------------------------------
# precision-native primitives: longdouble
# ----------------------------------------------------------------------

def _accel_ld(r, mu_ld):
    """Newton acceleration -mu * r / |r|^3 in longdouble."""
    r2 = r @ r
    return -mu_ld * r / (r2 * np.sqrt(r2))


def _delta_accel_ld(r, dr, mu_ld):
    """Exact difference of the Newton acceleration in longdouble
    (the stabilised expm1/log1p identity of spec v2 section 3.1,
    mirroring g03diff_gd2b_r4._rhs_ld without its float64-era
    context)."""
    r2 = r @ r
    q = (2 * (r @ dr) + (dr @ dr)) / r2
    inv_r3 = np.longdouble(1) / (r2 * np.sqrt(r2))
    efac = np.expm1(np.longdouble("-1.5") * np.log1p(q))
    return -mu_ld * (dr * inv_r3 + (r + dr) * inv_r3 * efac)


def _jacobian_ld(r, mu_ld):
    """Analytic Jacobian of the Newton acceleration in
    longdouble (spec v2 section 3.5)."""
    r2 = r @ r
    rn = np.sqrt(r2)
    return -(mu_ld / rn ** 3) * (np.eye(3, dtype=np.longdouble)
                                 - 3.0 * np.outer(r, r) / r2)


# ----------------------------------------------------------------------
# precision-native primitives: mpf
# ----------------------------------------------------------------------

def _accel_mp(r, mu_m):
    from mpmath import sqrt as msqrt
    r2 = sum(x * x for x in r)
    inv = 1 / (r2 * msqrt(r2))
    return [-mu_m * x * inv for x in r]


def _delta_accel_mp(r, dr, mu_m):
    """The stabilised difference acceleration in mpf (mirror of
    g03diff_bii_audit._delta_accel_mp)."""
    from mpmath import sqrt as msqrt, expm1, log1p, mpf
    r2 = sum(x * x for x in r)
    q = (2 * sum(r[i] * dr[i] for i in range(3))
         + sum(x * x for x in dr)) / r2
    inv_r3 = 1 / (r2 * msqrt(r2))
    efac = expm1(-(mpf(3) / 2) * log1p(q))
    return [-mu_m * (dr[i] * inv_r3
                     + (r[i] + dr[i]) * inv_r3 * efac)
            for i in range(3)]


def _jacobian_action_mp(r, zr, mu_m):
    """Jacobian times vector in mpf, in the factored form of
    g03diff_gd2b_gate2._rhs2_mp:
    A(r) z = -(mu/|r|^3) * (z - 3 r (r.z) / |r|^2)."""
    from mpmath import sqrt as msqrt
    r2 = sum(x * x for x in r)
    rn = msqrt(r2)
    fac = -(mu_m / rn ** 3)
    rz = sum(r[j] * zr[j] for j in range(3))
    return [fac * (zr[i] - 3 * r[i] * rz / r2) for i in range(3)]


# ----------------------------------------------------------------------
# the five routes (specification section 1.2). a_p is REQUIRED:
# every factory raises on a_p=None, so a B-ii route can never be
# silently used as an unforced (B-i) right-hand side.
# ----------------------------------------------------------------------

def _require_ap(a_p, route):
    if a_p is None:
        raise ValueError(route + ": the B-ii routes require the "
                         "forcing term a_p (specification v6 "
                         "section 1.2); a_p=None is refused")
    return a_p


def make_rhs1_ld(mu_ld, a_p):
    """RHS-1: method (1), 12-dim coupled nonlinear difference
    with forcing, longdouble (A1 main route).

    State z = (r, u, dr, du); the difference equation gains
    + a_p because the perturbed arm's right-hand side is
    a(r + dr) + a_p (spec v2 section 8.1)."""
    _require_ap(a_p, "RHS-1")
    ap = np.asarray(a_p, dtype=np.longdouble)

    def rhs(t, z):
        out = np.empty(12, dtype=np.longdouble)
        out[0:3] = z[3:6]
        out[3:6] = _accel_ld(z[0:3], mu_ld)
        out[6:9] = z[9:12]
        out[9:12] = _delta_accel_ld(z[0:3], z[6:9], mu_ld) + ap
        return out
    return rhs


def make_rhs2_ld(mu_ld, a_p):
    """RHS-2: method (2), 12-dim coupled variational equations
    with forcing g = a_p, longdouble (A1 main route).

    State z = (r, u, z_r, z_u); z_u' = A(r) z_r + a_p with the
    analytic Jacobian (spec v2 section 3.5)."""
    _require_ap(a_p, "RHS-2")
    ap = np.asarray(a_p, dtype=np.longdouble)

    def rhs(t, z):
        out = np.empty(12, dtype=np.longdouble)
        out[0:3] = z[3:6]
        out[3:6] = _accel_ld(z[0:3], mu_ld)
        out[6:9] = z[9:12]
        out[9:12] = _jacobian_ld(z[0:3], mu_ld) @ z[6:9] + ap
        return out
    return rhs


def make_rhs5_ld(mu_ld, a_p):
    """RHS-5: the perturbed single arm (6-dim) with forcing,
    longdouble (restoration direct arm, specification
    section 4.1 item 3)."""
    _require_ap(a_p, "RHS-5")
    ap = np.asarray(a_p, dtype=np.longdouble)

    def rhs(t, y):
        out = np.empty(6, dtype=np.longdouble)
        out[0:3] = y[3:6]
        out[3:6] = _accel_ld(y[0:3], mu_ld) + ap
        return out
    return rhs


def make_rhs1_mp(mu_m, a_p):
    """RHS-3: method (1) with forcing, mpf at the caller's
    mp.dps (A2 control route; the runner sets dps 50)."""
    _require_ap(a_p, "RHS-3")
    ap = list(a_p)

    def rhs(t, z):
        out = [None] * 12
        out[0:3] = list(z[3:6])
        out[3:6] = _accel_mp(z[0:3], mu_m)
        out[6:9] = list(z[9:12])
        da = _delta_accel_mp(z[0:3], z[6:9], mu_m)
        out[9:12] = [da[i] + ap[i] for i in range(3)]
        return out
    return rhs


def make_rhs2_mp(mu_m, a_p):
    """RHS-4: method (2) with forcing, mpf at the caller's
    mp.dps (A2 control route; the runner sets dps 50)."""
    _require_ap(a_p, "RHS-4")
    ap = list(a_p)

    def rhs(t, z):
        out = [None] * 12
        out[0:3] = list(z[3:6])
        out[3:6] = _accel_mp(z[0:3], mu_m)
        out[6:9] = list(z[9:12])
        va = _jacobian_action_mp(z[0:3], z[6:9], mu_m)
        out[9:12] = [va[i] + ap[i] for i in range(3)]
        return out
    return rhs


# ----------------------------------------------------------------------
# Taylor-engine entry points with precision-preserving inputs
# (specification sections 1.4 and 1.7). All longdouble inputs are
# converted with longdouble_to_mpf_exact; the perturbed arm's
# initial state is formed in mpf (GD2BV2-C1 principle carried to
# longdouble inputs).
# ----------------------------------------------------------------------

def _taylor():
    import g03diff_gd2b_taylor as tay
    return tay


def integrate_ref3_exact(r0_ld, u0_ld, dr0_ld, du0_ld, mu_ld,
                         a_p_ld, t_samples, dps, tol_exp,
                         cost_cap_s=None):
    """Reference (3): both arms by the Taylor engine, with the
    initial state, mu and a_p exactly converted from the
    longdouble values actually handed to A1 (section 1.7 item
    1). t_samples are float64 evaluation times (the stepper's
    controller scalars are float64 in every arithmetic; the
    engine converts them exactly). Returns (out, seconds) with
    out a list of (base6, pert6) mpf vectors, as
    tay.integrate_arms_mpvec."""
    from mpmath import mp
    # EVP-440 R1 ordering: the working precision for this entry
    # is established BEFORE any input conversion, not after it.
    # (The conversion itself is exact at any precision; the
    # Taylor engine also sets mp.dps = dps at its own start.)
    mp.dps = dps
    r0 = vec_longdouble_to_mpf(r0_ld)
    u0 = vec_longdouble_to_mpf(u0_ld)
    dr0 = vec_longdouble_to_mpf(dr0_ld)
    du0 = vec_longdouble_to_mpf(du0_ld)
    rp0 = [r0[i] + dr0[i] for i in range(3)]
    up0 = [u0[i] + du0[i] for i in range(3)]
    mu = longdouble_to_mpf_exact(mu_ld)
    ap = vec_longdouble_to_mpf(a_p_ld) if a_p_ld is not None \
        else None
    return integrate_arms_mpvec_monotonic(
        r0, u0, rp0, up0, mu, ap, list(t_samples), dps, tol_exp,
        cost_cap_s=cost_cap_s)


def integrate_arms_mpvec_monotonic(R0v, U0v, RP0v, UP0v, mu, ap,
                                   t_samples, dps, tol_exp,
                                   cost_cap_s=None):
    """Reference (3) stepping loop with the cost cap measured
    on CLOCK_MONOTONIC (EVP-444 R4-A).

    The FROZEN Taylor engine's integrate_arms_mpvec measures
    its internal cost cap with time.time() (wall clock),
    contrary to the specification's unified CLOCK_MONOTONIC
    rule (section 5.3); the frozen file is not modified. This
    entry reproduces that function's stepping loop EXACTLY --
    the same series machinery (tay._step_arms, hence
    tay._arm_coeffs / tay._tail3 / tay._eval3), the same
    step-size update rule, the same initial step -- with the
    time management alone unified to time.monotonic(), the
    construction the variational entry
    integrate_variational_mpvec already uses. Returns
    (out, seconds) with out a list of (base6, pert6) mpf
    vectors, as tay.integrate_arms_mpvec."""
    import time
    from mpmath import mp, mpf
    tay = _taylor()
    mp.dps = dps
    tol = mpf(10) ** tol_exp
    n = tay.DEGREE
    states = [(list(R0v), list(U0v)), (list(RP0v), list(UP0v))]
    aps = [None, ap]
    out = []
    t_now = mpf(0)
    h = mpf(float(t_samples[-1])) / 64 if t_samples else mpf(1)
    t_start = time.monotonic()
    for t_target in t_samples:
        tt = mpf(float(t_target))
        while t_now < tt:
            if cost_cap_s is not None and \
                    time.monotonic() - t_start > cost_cap_s:
                raise tay.CostCapExceeded(
                    "Taylor arms integration (monotonic clock) "
                    "exceeded cost cap at t=%s of %s"
                    % (float(t_now), float(tt)))
            hh = min(h, tt - t_now)
            new_states, tail = tay._step_arms(states, mu, aps, hh,
                                              tol, n)
            if tail > tol:
                h = hh * mpf("0.85") * (tol / tail) ** (mpf(1) / n)
                if h <= 0:
                    raise RuntimeError("Taylor step underflow")
                continue
            states = new_states
            t_now += hh
            h = hh * mpf("1.4")
        out.append((states[0][0] + states[0][1],
                    states[1][0] + states[1][1]))
    return out, time.monotonic() - t_start


def integrate_ref3_mpvec(r0, u0, rp0, up0, mu, ap, t_samples,
                         dps, tol_exp, cost_cap_s=None):
    """Reference (3) with caller-prepared mpf vectors (the
    general mpf-native entry; the runner's units use
    integrate_ref3_exact). Delegates to
    integrate_arms_mpvec_monotonic, whose cost cap runs on
    CLOCK_MONOTONIC (EVP-444 R4-A)."""
    return integrate_arms_mpvec_monotonic(
        r0, u0, rp0, up0, mu, ap, list(t_samples), dps, tol_exp,
        cost_cap_s=cost_cap_s)


def integrate_variational_mpvec(R0l, U0l, Z0l, V0l, mu, ap,
                                t_samples, dps, tol_exp,
                                cost_cap_s=None):
    """Variational reference with caller-prepared mpf vectors:
    base arm (R0l, U0l) + z (Z0l, V0l) with z'' = A(r) z + ap,
    by the Taylor engine's series machinery (section 1.7 item
    2). This is the stepping loop of tay.integrate_variational
    (same coefficient builder tay._var_coeffs, same tail
    estimate tay._tail3, same evaluation tay._eval3, same
    step-size update rule) and of the audited
    g03diff_bii_audit._integrate_variational_mpvec, with the
    float64 input conversion removed. Returns (out, seconds)
    with out a list of (base6, z6) mpf vectors. The internal
    cost cap is measured on time.monotonic (CLOCK_MONOTONIC),
    the specification's unified clock (EVP-440 R4)."""
    import time
    from mpmath import mp, mpf
    tay = _taylor()
    mp.dps = dps
    tol = mpf(10) ** tol_exp
    n = tay.DEGREE
    out = []
    t_now = mpf(0)
    h = mpf(float(t_samples[-1])) / 64 if t_samples else mpf(1)
    t_start = time.monotonic()
    for t_target in t_samples:
        tt = mpf(float(t_target))
        while t_now < tt:
            if cost_cap_s is not None and \
                    time.monotonic() - t_start > cost_cap_s:
                raise tay.CostCapExceeded(
                    "variational exact integration exceeded cost "
                    "cap at t=%s of %s" % (float(t_now), float(tt)))
            hh = min(h, tt - t_now)
            R, U, Z, V = tay._var_coeffs(R0l, U0l, Z0l, V0l, mu,
                                         ap, n)
            tail = max(tay._tail3(R, U, hh, n),
                       tay._tail3(Z, V, hh, n))
            if tail > tol:
                h = hh * mpf("0.85") * (tol / tail) ** (mpf(1) / n)
                if h <= 0:
                    raise RuntimeError("Taylor step underflow")
                continue
            R0l = tay._eval3(R, hh, n)
            U0l = tay._eval3(U, hh, n)
            Z0l = tay._eval3(Z, hh, n)
            V0l = tay._eval3(V, hh, n)
            t_now += hh
            h = hh * mpf("1.4")
        out.append((R0l + U0l, Z0l + V0l))
    return out, time.monotonic() - t_start


def integrate_variational_exact(r0_ld, u0_ld, z0_ld, mu_ld,
                                a_p_ld, t_samples, dps, tol_exp,
                                cost_cap_s=None):
    """Variational reference whose inputs are the longdouble
    values actually handed to A1, exactly converted (section
    1.7 item 2). z0_ld is the 6-vector (z_r0, z_u0). Delegates
    to integrate_variational_mpvec. The working precision is
    set BEFORE the input conversions below are evaluated
    (EVP-440 R1 ordering)."""
    from mpmath import mp
    mp.dps = dps
    return integrate_variational_mpvec(
        vec_longdouble_to_mpf(r0_ld), vec_longdouble_to_mpf(u0_ld),
        vec_longdouble_to_mpf(z0_ld[0:3]),
        vec_longdouble_to_mpf(z0_ld[3:6]),
        longdouble_to_mpf_exact(mu_ld),
        vec_longdouble_to_mpf(a_p_ld) if a_p_ld is not None
        else None,
        t_samples, dps, tol_exp, cost_cap_s=cost_cap_s)


def local_exact_exact(z12_ld, h, mu_ld, a_p_ld, dps, tol_exp,
                      cost_cap_s=None):
    """Local exact propagation of the 12-dim difference state
    over one interval h (specification sections 1.7 item 3 and
    3.3): the start state is the longdouble state actually
    handed to the stepper, exactly converted; both arms are
    propagated by the Taylor engine and their difference is
    taken in mpf. Returns the 12-vector (base6, delta6) as a
    list of mpf. The working precision is set BEFORE the start
    state is converted (EVP-440 R1 ordering)."""
    from mpmath import mp
    mp.dps = dps
    r = vec_longdouble_to_mpf(z12_ld[0:3])
    u = vec_longdouble_to_mpf(z12_ld[3:6])
    dr = vec_longdouble_to_mpf(z12_ld[6:9])
    du = vec_longdouble_to_mpf(z12_ld[9:12])
    rp = [r[i] + dr[i] for i in range(3)]
    up = [u[i] + du[i] for i in range(3)]
    mu = longdouble_to_mpf_exact(mu_ld)
    ap = vec_longdouble_to_mpf(a_p_ld) if a_p_ld is not None \
        else None
    out, _sec = integrate_arms_mpvec_monotonic(
        r, u, rp, up, mu, ap, [float(h)], dps, tol_exp,
        cost_cap_s=cost_cap_s)
    b6, p6 = out[0]
    return list(b6) + [p6[i] - b6[i] for i in range(6)]
