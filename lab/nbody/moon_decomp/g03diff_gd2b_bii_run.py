"""G03-DIFF GD-2b B-ii formal time integration runner.

Authority: G03_DIFF_BII_FORMAL_SPEC_v6.md (specification v6),
accepted with conditions by verdict EVP/1-20261211-438
(ACCEPT_WITH_CONDITIONS, R12 closed), together with the
limited addendum G03_DIFF_BII_FORMAL_SPEC_v6_ADDENDUM_
EVP477.md (EVP/1-20261211-477: the BIi-L A2 control is
omitted by design -- NOT_RUN_BY_DESIGN -- and the four
previously unfixed dependency / addendum files are pinned
in FIXED_HASHES). This file is the runner
of specification section 8 step (2), created -- together with
the dedicated right-hand sides in g03diff_gd2b_bii_rhs.py --
under the creation-preparation permission. It has NOT been
executed: pre-start, the analytic anchor, every reference
integration and the formal integration itself run only after
E.L.I.S.'s source audit of both files, the pre-start result
review, and the separate final authorisation verdict
(specification section 8 steps (3)-(5)).

Stage order (specification section 2): BIi-S -> BIi-M -> BIi-L,
each stage started only with the previous stage's gate_pass
strictly true, the fixed inputs re-verified, the environment
re-verified (R10), the run_id binding intact, and a valid
authorisation record (section 8 item 4) whose manifest_sha256
equals the pre-start manifest's SHA-256. Without the
authorisation record every stage subcommand fails closed.

Process management (specification section 5.3 as fixed by v5/v6
and the EVP-438 conditions):
  * The parent (this file's stage commands) is SINGLE-THREADED:
    children are spawned from the main thread, which exists
    until it has reaped every child it spawned (the alternative
    condition E.L.I.S. accepted in EVP-438 in place of a
    long-lived monitor thread). No thread is created anywhere
    in this file.
  * Every execution unit runs in its own child process, started
    with start_new_session=True (the child is a session leader,
    PGID == child PID). The child, immediately at start, sets
    PR_SET_PDEATHSIG and re-reads its parent PID; on mismatch
    it exits at once.
  * The child is a LEAF: the child-side code path
    (_child_main and everything it calls) imports no
    process-creation facility and contains no process-creation
    call; subprocess is imported only inside the parent-side
    function _start_child.
  * The parent watches with time.monotonic (CLOCK_MONOTONIC;
    the deadline clock EXCLUDES suspend time, specification
    section 5.3 item 1). The effective deadline of a unit is
    the earliest of: single-run cap 3,600 s, reference cap
    1,800 s (reference units), stage cap 21,600 s. At
    deadline - 180 s (Delta_margin) the parent starts the stop
    procedure: SIGTERM to the process group, 60 s grace,
    SIGKILL to the group; t_request / t_kill / t_confirmed are
    recorded separately. If termination cannot be confirmed
    inside the window the unit and stage are STOP_UNCONFIRMED,
    later units are not started, and the PGID is re-checked at
    the next start. A stage record left RUNNING by a dead
    parent is detected at the next start and processed as
    PARENT_LOST before any new stage begins.
  * Reference integrations are individual execution units
    (never in-process). Guarantees follow section 5.3 item 2:
    G1 (the stop procedure is started and the termination
    request issued inside the window) and G2 (scope and
    confirmation are recorded) are guaranteed; N1 (the actual
    termination instant) and N2 (the parent's scheduling
    opportunity / monitoring delay) are NOT guaranteed and are
    never recorded as if they were.

Records: the pre-start manifest
(g03diff_gd2b_bii_manifest.json; run_id is the SHA-256 of the
manifest file itself) and the results
(g03diff_gd2b_bii_results.json), both saved atomically; a stage
start overwrites that stage's record as RUNNING and invalidates
every later stage's record (gate2 precedent, R8). Section 7
prohibition: this runner never writes the gate / gate2 / audit
results, manifests or the case table; it reads them.

BIi-L takes NO reference (3) (specification section 2): its
comparison set is the section 3.4 self-convergence pair
(M1 / H1), the two-arm contrast at both settings, and D_21.
BIi-L also takes NO A2 control: under the limited addendum
EVP-477 the A2 routes are omitted for BIi-L by design and
recorded as NOT_RUN_BY_DESIGN (neither a success nor a
failure, and never a precision PASS); BIi-S / BIi-M run the
A2 control as before.
Each (setting, route) run is ONE continuous integration over
the whole sample grid (section 5.3 item 1; EVP-444 R4-C --
the earlier per-period chaining was removed). BIi-L is
completed in the section 4.2 form (NOT_ASSESSABLE as to
reference accuracy, stated) and only when every completion
condition holds (EVP-444 R7-C); it is never called a
reference-accuracy PASS.

Usage:
  python3 g03diff_gd2b_bii_run.py prestart
  python3 g03diff_gd2b_bii_run.py stage-s
  python3 g03diff_gd2b_bii_run.py stage-m
  python3 g03diff_gd2b_bii_run.py stage-l
"""

import hashlib
import json
import math
import os
import platform
import sys
import time
from datetime import datetime, timezone
from decimal import Decimal

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

RESULTS_PATH = os.path.join(HERE, "g03diff_gd2b_bii_results.json")
MANIFEST_PATH = os.path.join(HERE,
                             "g03diff_gd2b_bii_manifest.json")
REPORT_PATH = os.path.join(HERE, "G03_DIFF_GD2B_BII_RESULTS.md")
AUTH_PATH = os.path.join(
    HERE, "g03diff_gd2b_bii_authorization.json")

SPEC_V6_PATH = os.path.join(HERE, "G03_DIFF_BII_FORMAL_SPEC_v6.md")
SPEC_ADDENDUM_PATH = os.path.join(
    HERE, "G03_DIFF_BII_FORMAL_SPEC_v6_ADDENDUM_EVP477.md")
VERDICT_438_PATH = os.path.join(
    HERE, "..", "..", "..", "notes",
    "elis_verdict_438_formal_spec_v6_accept.md")
RHS_PATH = os.path.join(HERE, "g03diff_gd2b_bii_rhs.py")
SELF_PATH = os.path.abspath(__file__)

GATE_RESULTS = os.path.join(HERE, "g03diff_gd2b_gate_results.json")
GATE_MANIFEST = os.path.join(HERE,
                             "g03diff_gd2b_gate_manifest.json")
GATE2_RESULTS = os.path.join(HERE,
                             "g03diff_gd2b_gate2_results.json")
GATE2_MANIFEST = os.path.join(HERE,
                              "g03diff_gd2b_gate2_manifest.json")
AUDIT_RESULTS = os.path.join(HERE, "g03diff_bii_audit_results.json")
AUDIT_MANIFEST = os.path.join(HERE,
                              "g03diff_bii_audit_manifest.json")
CASES_PATH = os.path.join(HERE, "g03diff_gd2b_cases.json")

# Fixed inputs of the formal integration (specification section
# 1.5): the hashes below are those recorded at the creation of
# this runner (2026-12-11) and re-verified at every pre-start
# and stage start; the specification / verdict hashes pin the
# governing texts.
FIXED_HASHES = {
    SPEC_V6_PATH:
        "0281419ff02aa9bfc52048a076fb44e21f224338acea01f2a1d2f"
        "834b473d715",
    VERDICT_438_PATH:
        "8f61770af641275554ad74e5ac943b47def680de75b1b1ea50078"
        "e99ebc7a043",
    os.path.join(HERE, "g03diff_gd2b_core.py"):
        "f758252a6f4912ce95741cd731f780e093c7f25f005beeb4bea1"
        "a658e0a0a305",
    os.path.join(HERE, "g03diff_gd2b_taylor.py"):
        "ba3cc9a2f897fec9826b55550e6e164ff0a8443afed75d2aa3ca"
        "094dede70f73",
    os.path.join(HERE, "g03diff_gd2b_r4.py"):
        "3ba35cbdf2a8ef857f2442d8e1b8fc09d4d318bdaa83089e64f"
        "e07a50ad4b703",
    os.path.join(HERE, "g03diff_gd2b_r5.py"):
        "00a291b99028f1602b37cc4e61ca27068ba81be4b2e972f503aa"
        "e34cf7ba258b",
    # EVP-440 R3: the dependency code this runner actually
    # imports (gate: augmented grid / reference checks; run:
    # sample times, blocks, D quantities, judging) and the
    # gate2 / audit sources whose records this runner reads,
    # pinned as the creation record already stated. All values
    # measured 2026-12-11.
    os.path.join(HERE, "g03diff_gd2b_gate.py"):
        "85dd274bc2115340a671e93cf1b9c2fcf4a0ec16a3626dafaa72"
        "a2e121a699f5",
    os.path.join(HERE, "g03diff_gd2b_gate2.py"):
        "a7615fd6f6b7d6dc5cfd6feb50dfeaa94f2b3def4f916ca8b37a"
        "4337d18f4131",
    os.path.join(HERE, "g03diff_gd2b_run.py"):
        "e5767afdee372a745c66e53b73eb222984a934e31dfd6baee7c"
        "48aa5c5ff0392",
    os.path.join(HERE, "g03diff_bii_audit.py"):
        "20195e97650a00c44b204e7609a94852fbc88fdd4be68c890fc"
        "201424f301326",
    GATE_RESULTS:
        "03a6dd08b68d6f0c8eff002e22f9d3a7db212687b1ee37291065"
        "f9e59d6e764c",
    GATE_MANIFEST:
        "da6234d51eb55bd58cc294e80e0cfb3f9822aadcbc23ee8260ac"
        "2fb84962bb2c",
    GATE2_RESULTS:
        "9c784fd45fd29701a8f5343b1c28357e57218f6831f88808e71a"
        "4431a12f0c6a",
    GATE2_MANIFEST:
        "56e22c01b78c2751fd2e0151e9b11beb2f3ac95b04f998cc67f0"
        "43d6d3c1e28b",
    AUDIT_RESULTS:
        "4f220a4a40580ea73b0a257880097bf29037d866c781524ec441"
        "8e0dd9a328b9",
    AUDIT_MANIFEST:
        "7364c0cc9e290746a20d0ea5377a85627734d706a05b9222a64c"
        "28e178621c9c",
    CASES_PATH:
        "52518838bae67e8bf1a764a02558d5086a9086cb8d401cffff7f"
        "541748b80af6",
    # EVP-472 R3-B (F472-3): the Kepler anchor unit imports
    # g03diff_gd2b_ref (kepler_reference, the analytic
    # expectation of the section 2 anchor); that dependency
    # is a fixed input under specification section 1.6 like
    # the other dependencies, pinned and re-verified at every
    # pre-start and stage start. Measured 2026-12-11.
    os.path.join(HERE, "g03diff_gd2b_ref.py"):
        "b268fa1bf323c6d61af0461570200d7508e95a765ebadc1c4f28"
        "de5880d4204a",
    # EVP-477 (F476-1): the transitive dependency closure
    # listed at the EVP-474 pre-start condition check held
    # four files that were leaf-checked but NOT hash-fixed.
    # The confirmation record (G03_DIFF_GD2B_BII_F476_
    # CONFIRMATION) established that g03diff_gd2a_driver.py
    # is a live runtime dependency (the fixed g03diff_gd2b_
    # run / gate / r5 modules import it and its BlockStepper
    # is actually used), and that g03diff_gd2b_r2.py /
    # g03diff_gd2b_r3.py are loaded at import time by the
    # fixed r5 module though their functions are not reached
    # from this runner; E.L.I.S. ruled in EVP-477 that all
    # three join the fixed set, together with the limited
    # addendum itself (its section 3: the addendum is a fixed
    # input of the pre-start manifest and of the stage-start
    # re-verification). g03diff_gd2b_r1.py is NOT added: it
    # is never imported on this runner's execution path (the
    # confirmation record gives the detail). All values
    # measured 2026-12-11 and cross-checked against the
    # hashes E.L.I.S. presented in EVP-477.
    os.path.join(HERE, "g03diff_gd2a_driver.py"):
        "cd6056a288e996ca6ebda9099b1484248ea7fb92ae81b1b5ecc442"
        "069cf8a69a",
    os.path.join(HERE, "g03diff_gd2b_r2.py"):
        "e85965324d809355c55d33cc9c73e83c7c39d4900fab93b9b966187"
        "539e01c5c",
    os.path.join(HERE, "g03diff_gd2b_r3.py"):
        "f8d5022212358b0b435ac0ce753849c442ada3a977fe4c27f4d2c0"
        "20770d259f",
    SPEC_ADDENDUM_PATH:
        "52c9b04c195987f76b453030d080c4d46fb2b359a91f30cfb4290"
        "530a7c115b6",
}

# Sources created under section 8 step (2) and audited before
# pre-start; their hashes are fixed into the pre-start manifest
# (they cannot be pinned in this source itself).
SOURCE_PATHS = [SELF_PATH, RHS_PATH]

# Time caps (specification section 5): seconds on the monotonic
# deadline clock (suspend time excluded).
SINGLE_RUN_LIMIT_S = 3600.0
REFERENCE_LIMIT_S = 1800.0
STAGE_LIMIT_S = 21600.0
DELTA_MARGIN_S = 180.0
TERM_GRACE_S = 60.0
POLL_INTERVAL_S = 5.0
# Delta_poll upper bound fixed at pre-start (section 5.3 item
# 5); the parent polls at POLL_INTERVAL_S, well below it.
DELTA_POLL_MAX_S = 60.0
# The section 5.4 feasibility condition: the predicted total
# must not exceed half the stage cap.
FEASIBILITY_LIMIT_S = STAGE_LIMIT_S / 2.0

# Integration settings (specification sections 1.1-1.4, 3):
# configuration M1 of g03diff_gd2b_core (rtol 3e-13, linked
# atol rule, max step 0.25 day, AUGMENTED_LANDING_GRID,
# K_g = 1000, global bound 3e-10).
DPS_A2 = 50
# Reference settings (specification section 3.1, fixed by the
# limited addendum section 5-5 and the audited probe precedent):
# main dps 80 / tol 1e-40; digits check dps 120 / 1e-40;
# integration-setting check dps 120 / 1e-50.
DPS_REF_MAIN = 80
TOL_REF_MAIN = -40
DPS_REF_CHECK = 120
TOL_REF_CHECK = -50
GLOBAL_TOL = 3e-10
ANCHOR_THRESHOLD = 3e-10
STAGES = ("BIi-S", "BIi-M", "BIi-L")
CASES_OF_STAGE = {
    "BIi-S": ("B2-1e-06@I-S", "B2-1e-09@I-S", "B2-1e-12@I-S"),
    "BIi-M": ("B2-1e-06@I-M", "B2-1e-09@I-M", "B2-1e-12@I-M"),
    "BIi-L": ("B2-1e-09@I-L",),
}
REFERENCE_KINDS = ("ref3", "refvar", "local_exact")


class StageFail(Exception):
    """A stage cannot proceed or a unit failed.

    EVP-470 R4-B: 'kind' identifies the failure class so the
    stage command can distinguish a stage-cap deadline
    exhaustion ('stage_deadline': the stage is INCOMPLETE and
    re-execution requires a new run_id, specification section
    6) from an ordinary refusal or failure."""

    def __init__(self, message, kind=None):
        super().__init__(message)
        self.kind = kind


class StopUnconfirmed(Exception):
    """Termination of a unit could not be confirmed inside the
    window (specification section 5.3 item 6). Carries the
    watch record (t_request / t_kill / last observed group
    state) so the caller can persist the evidence before the
    exception propagates (EVP-440 R2)."""

    def __init__(self, message, watch=None):
        super().__init__(message)
        self.watch = watch


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical_bytes(obj):
    return json.dumps(obj, indent=2, sort_keys=True,
                      ensure_ascii=False).encode("utf-8")


def save_json_atomic(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "wb") as fh:
        fh.write(canonical_bytes(obj))
    os.replace(tmp, path)


def load_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def is_strict_true(v):
    return type(v) is bool and v


def _ld_str(x):
    """Lossless longdouble -> string rendering (EVP-444 R6).

    The previous rendering, format(x, '.21e'), loses the tail
    information in this environment: numpy's fixed-precision
    longdouble formatting does not emit the full 64-bit
    mantissa (measured on numpy 1.26.4: 1 + 2^-63 renders as
    '1.000000000000000000000e+00' and parses back to exactly
    1.0; 994 of 996 random finite longdouble bit patterns
    failed to round-trip). np.format_float_scientific with
    unique=True emits the shortest string that round-trips
    uniquely (Dragon4), and was measured to round-trip ALL
    996 patterns, including 1 + 2^-63 and 1 - 2^-64. The full
    input -> compute -> store -> restore -> judge path was
    re-verified with this rendering."""
    return np.format_float_scientific(np.longdouble(x),
                                      unique=True, trim="k")


def _ld_of(s):
    return np.longdouble(s)


def _vec_ld_str(vec):
    return [_ld_str(v) for v in vec]


def _vec_ld_of(strs):
    return np.array([_ld_of(s) for s in strs],
                    dtype=np.longdouble)


# ----------------------------------------------------------------------
# fixed inputs / environment
# ----------------------------------------------------------------------

def verify_fixed_hashes():
    """Recompute every pinned hash; return a list of problems
    (empty when all match)."""
    problems = []
    for path, want in FIXED_HASHES.items():
        if not os.path.exists(path):
            problems.append("missing fixed input: "
                            + os.path.basename(path))
            continue
        got = sha256_file(path)
        if got != want:
            problems.append("hash mismatch: %s (%s != %s)"
                            % (os.path.basename(path), got, want))
    return problems


def _package_tree_sha256(pkg_dir):
    """SHA-256 identifying an installed package tree (the
    EVP-422 R5 form, mirroring g03diff_bii_audit): the hash of
    the concatenation, in sorted relative path order, of
    '<relpath>\\0<per-file sha256 hex>\\n' for every .py file
    under pkg_dir."""
    entries = []
    for root, _dirs, files in os.walk(pkg_dir):
        for fn in files:
            if fn.endswith(".py"):
                full = os.path.join(root, fn)
                entries.append(
                    (os.path.relpath(full, pkg_dir), full))
    h = hashlib.sha256()
    for rel, full in sorted(entries):
        with open(full, "rb") as fh:
            fh_hash = hashlib.sha256(fh.read()).hexdigest()
        h.update(rel.encode("utf-8"))
        h.update(b"\0")
        h.update(fh_hash.encode("ascii"))
        h.update(b"\n")
    return h.hexdigest()


def capture_environment():
    """The environment record of gate2 precedent, extended with
    the section 5.3 items fixed at pre-start (Delta_poll bound,
    process liveness check method) and, per EVP-440 R3, the
    full module identities specification section 1.6 requires:
    SciPy's version, module file and the SHA-256 of its three
    target sources (the gate2 precedent set: integrate/_ivp
    common.py, dop853_coefficients.py, rk.py), and mpmath's
    identity in the structured EVP-422 R5 form (module version,
    distribution version, module file, package tree SHA-256).
    The liveness check itself is informational: at stage start
    it is excluded from the re-verification comparison (its
    value legitimately changes)."""
    import ctypes
    import importlib.metadata as md
    import mpmath
    import scipy
    libc = ctypes.CDLL(None, use_errno=True)
    freq = int(np.finfo(np.longdouble).eps
               == np.longdouble(2) ** -63)
    probe = {"clock_monotonic": time.monotonic(),
             "clock_gettime_monotonic_s":
                 time.clock_gettime(time.CLOCK_MONOTONIC)}
    scipy_dir = os.path.dirname(os.path.abspath(scipy.__file__))
    scipy_sources = {}
    for name in ("common.py", "dop853_coefficients.py", "rk.py"):
        scipy_sources[name] = sha256_file(os.path.join(
            scipy_dir, "integrate", "_ivp", name))
    mpmath_dir = os.path.dirname(
        os.path.abspath(mpmath.__file__))
    try:
        mpmath_dist = md.version("mpmath")
    except md.PackageNotFoundError:
        mpmath_dist = None
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "scipy_module": os.path.abspath(scipy.__file__),
        "scipy_source_sha256": scipy_sources,
        "mpmath": {
            "module_version": mpmath.__version__,
            "distribution_version": mpmath_dist,
            "module_file": os.path.abspath(mpmath.__file__),
            "package_dir": mpmath_dir,
            "package_tree_sha256": _package_tree_sha256(
                mpmath_dir)},
        "longdouble_eps_is_2^-63": bool(freq),
        "longdouble_mantissa_bits": 64 if freq else None,
        "pid": os.getpid(),
        "deadline_clock": "CLOCK_MONOTONIC via time.monotonic "
                          "(suspend time excluded by the "
                          "clock's definition)",
        "delta_poll_max_s": DELTA_POLL_MAX_S,
        "poll_interval_s": POLL_INTERVAL_S,
        "process_liveness_check": "os.kill(pgid, 0) at probe "
                                  "time; informational only",
        "monotonic_probe": probe,
        "libc_has_prctl": hasattr(libc, "prctl"),
    }


def environment_matches(saved):
    """R10 re-verification at stage start: every field of the
    pre-start environment record must match, except the fields
    that legitimately change (pid, the monotonic probe values,
    and the informational liveness check).

    EVP-444 R3-A: the comparison is against the REQUIRED field
    set, not against whatever happens to be present in the
    saved record: a missing required field is a difference,
    and an empty (or non-dict) saved record is a failure, never
    'no differences'."""
    now = capture_environment()
    volatile = {"pid", "monotonic_probe",
                "process_liveness_check"}
    if not isinstance(saved, dict) or not saved:
        return ["environment record is missing or empty; "
                "re-verification is impossible"]
    diffs = []
    required = [k for k in now if k not in volatile]
    for key in required:
        if key not in saved:
            diffs.append("missing environment field: %s" % key)
    for key, val in saved.items():
        if key in volatile:
            continue
        if now.get(key) != val:
            diffs.append("%s: prestart=%r now=%r"
                         % (key, val, now.get(key)))
    return diffs


# ----------------------------------------------------------------------
# case table access (parent side; record processing only)
# ----------------------------------------------------------------------

def _cases_float():
    return load_json(CASES_PATH)


def _case_map_float(doc):
    return {c["case_id"]: c for c in doc["cases"]}


def _bii_cases(doc):
    return [c for c in doc["cases"] if c.get("group") == "B-ii"]


def _sample_times(case_f):
    import g03diff_gd2b_run as run
    return [float(t) for t in run.sample_times(case_f)]


# ----------------------------------------------------------------------
# section 1.5: gate2 completion state, re-verified at pre-start
# ----------------------------------------------------------------------

def _record_sha256_gate2_form(rec):
    """SHA-256 of a stage record in gate2's own canonical form
    (g03diff_gd2b_gate2._bi_s_record_sha256: json.dumps with
    sort_keys, compact separators, ensure_ascii)."""
    blob = json.dumps(rec, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def _f1_binding_valid(doc, f1_key, stage_key):
    """The F1 re-evaluation record of a gate-line results
    document is bound to that document's BI_S stage record:
    present, COMPLETED, and its generated_from
    bi_s_record_sha256 equals the hash of the current BI_S
    record (the EVP-414 mechanism)."""
    f1 = doc.get(f1_key)
    if not isinstance(f1, dict):
        return False
    if f1.get("status") != "COMPLETED":
        return False
    gen = f1.get("generated_from")
    if not isinstance(gen, dict):
        return False
    bound = gen.get("bi_s_record_sha256")
    stages = doc.get("stages")
    if not isinstance(stages, dict):
        return False
    stage_rec = stages.get(stage_key)
    if not isinstance(bound, str) or not bound \
            or not isinstance(stage_rec, dict):
        return False
    return _record_sha256_gate2_form(stage_rec) == bound


def check_gate2_completion():
    """Specification section 1.5: gate2's completion state,
    machine-checked (never a prose judgement), fail-closed
    (EVP-440 R5).

    'ok' is True only when every item holds: both gate2 files'
    hashes match the pinned values; the stages mapping's key
    set is EXACTLY the four required stages (B0, BI_S, BI_M,
    BI_L) -- a missing stage, an unexpected key, a non-dict
    stage record or a non-dict stages mapping is a rejection,
    never skipped; every stage's gate_pass is strictly the
    Boolean true; and the F1 re-evaluation identity holds --
    gate2's f1_reevaluation_A1 is bound by record hash to
    gate2's current BI_S stage record, and the previous gate's
    f1_reevaluation_M1 is present."""
    rec = {"checked_at": _now_iso(), "items": {}}
    items = rec["items"]
    items["gate2_results_hash_matches"] = (
        sha256_file(GATE2_RESULTS) == FIXED_HASHES[GATE2_RESULTS])
    items["gate2_manifest_hash_matches"] = (
        sha256_file(GATE2_MANIFEST)
        == FIXED_HASHES[GATE2_MANIFEST])
    g2 = load_json(GATE2_RESULTS)
    stages = g2.get("stages")
    required = ("B0", "BI_S", "BI_M", "BI_L")
    items["gate2_stage_keys"] = (
        sorted(stages.keys()) if isinstance(stages, dict)
        else None)
    keys_exact = isinstance(stages, dict) \
        and set(stages.keys()) == set(required)
    items["gate2_stage_keys_exact"] = bool(keys_exact)
    items["all_gate_pass_strict_true"] = bool(keys_exact) and \
        all(isinstance(stages[s], dict)
            and is_strict_true(stages[s].get("gate_pass"))
            for s in required)
    items["f1_reevaluation_a1_binding_valid"] = \
        _f1_binding_valid(g2, "f1_reevaluation_A1", "BI_S")
    g1 = load_json(GATE_RESULTS)
    # the previous gate's F1 record predates the hash-binding
    # form (it is the coefficient re-evaluation record); its
    # presence is the checkable item on that side
    items["gate_f1_reevaluation_m1_present"] = isinstance(
        g1.get("f1_reevaluation_M1"), dict) \
        and bool(g1["f1_reevaluation_M1"])
    rec["ok"] = all(v for k, v in items.items()
                    if isinstance(v, bool))
    return rec


# ----------------------------------------------------------------------
# section 1.7: conversion identity test (runs at pre-start, in a
# child unit; the test itself is defined here as data + checker)
# ----------------------------------------------------------------------

CONVERSION_TEST_VALUE = "1+2^-63"


def check_conversion_identity(unit_out):
    """Evaluate the output of the 'convtest' unit (EVP-444
    R1-A: the FORMAL conversion identity test of
    specification section 1.7, replacing the previous
    round-trip form).

    The unit converts, for every component of the canonical
    initial state, for mu, and for the a_p of EVERY case that
    will actually be run (each case's distinct forcing), the
    longdouble value with the section 1.7 exact conversion,
    and checks -- per component, by multiprecision
    subtraction against an INDEPENDENT truth built from the
    raw bytes with struct + Fraction -- that the difference
    is EXACTLY zero. Probe values carrying information in the
    last mantissa bit (1 + 2^-63 and relatives) are checked
    the same way. The contrast record (the legacy
    mpf(float(x)) path) must show a NONZERO difference on the
    probe value, proving the test can detect the old defect.
    The per-component results are part of this record and are
    fixed into the pre-start manifest with it."""
    from mpmath import mpf
    components = unit_out["components"]
    probes = unit_out["probes"]
    legacy = unit_out["legacy_contrast"]
    items = {}
    items["n_components"] = len(components)
    items["n_probes"] = len(probes)
    items["components"] = components
    items["probes"] = probes
    items["legacy_contrast"] = legacy
    items["probe_value"] = CONVERSION_TEST_VALUE

    def _max_abs(recs):
        return max((abs(mpf(r["mpf_diff"])) for r in recs),
                   default=mpf(0))

    init = [r for r in components
            if r["label"].startswith("initial_state")
            or r["label"] == "mu"]
    aps = [r for r in components
           if r["label"].startswith("a_p[")]
    items["initial_state_max_abs_diff"] = _mp_str(_max_abs(init))
    items["ap_max_abs_diff"] = _mp_str(_max_abs(aps))
    items["probe_exact_diff"] = _mp_str(_max_abs(probes))
    items["probe_legacy_float_path_diff"] = legacy["mpf_diff"]
    ok = (all(r["exact_zero"] for r in components)
          and all(r["exact_zero"] for r in probes)
          and not legacy["exact_zero"])
    return {"ok": ok, "items": items}


# ----------------------------------------------------------------------
# section 1.3: analytic anchor (executed at pre-start via units)
# ----------------------------------------------------------------------

def run_anchor(stage_deadline, res=None):
    """The pre-start analytic anchor (specification section
    1.3): mu = 0, beta = 1e-9, one period, the 9-point sample
    grid, setting M1, executed via two units. RHS-1 / RHS-2 /
    RHS-5 are mandatory: the difference groups (normalised by
    S_delta_r / S_delta_u) and, for RHS-1 / RHS-2, the base-arm
    groups (normalised by a / S_u, confirmation item 1) must
    all be <= 3e-10. RHS-3 / RHS-4 are diagnostics. The a_p
    check is method A: the production a_p must be bit-identical
    to an expectation built independently HERE (Decimal
    definitions -> mpmath at dps 80 -> one correct rounding,
    via a code path independent of the RHS module's
    integer-mantissa rounding); the pre-rounding difference is
    recorded (item (d)), not judged.
    Returns (record, watches). When res is given, the units
    run under the pre-start record's process management
    (EVP-444 R2-B)."""
    import g03diff_gd2b_bii_rhs as bii
    doc_f = _cases_float()
    period = float(doc_f["orbit"]["T"])
    out = {"period_days": period, "threshold": ANCHOR_THRESHOLD}
    watches = []

    def _anchor_unit(kind):
        if res is not None:
            return _up(res, kind, {}, SINGLE_RUN_LIMIT_S,
                       stage_deadline)
        return _run_unit(kind, {}, SINGLE_RUN_LIMIT_S,
                         stage_deadline)

    a1, w = _anchor_unit("anchor_a1")
    watches.append(w)
    out["a1_seconds"] = a1["seconds"]
    dev = a1["deviations"]
    out["deviations"] = dev

    def grp(r, keys):
        return max(dev[r][k] for k in keys)

    mandatory = {
        "rhs1": grp("rhs1", ("delta_r", "delta_u", "base_r",
                             "base_u")),
        "rhs2": grp("rhs2", ("delta_r", "delta_u", "base_r",
                             "base_u")),
        "rhs5": grp("rhs5", ("delta_r", "delta_u")),
    }
    out["mandatory_maxima"] = mandatory
    out["mandatory_ok"] = all(v <= ANCHOR_THRESHOLD
                              for v in mandatory.values())
    # The base-arm record of the section 1.3 anchor
    # (confirmation item 1 of section 1.3): at mu = 0 the base
    # arm follows the closed form r(t) = r0 + u0 t, u(t) = u0
    # exactly -- UNIFORM RECTILINEAR motion. EVP-470 R3-B:
    # this record was previously named 'kepler_base_arm',
    # which was a misnomer: it is NOT the base-arm Kepler
    # anchor of specification section 2 (the base arm at the
    # case's ACTUAL mu against the analytic Kepler solution).
    # That separate check is run_kepler_anchor below; the two
    # records are kept distinct and neither substitutes for
    # the other.
    out["base_arm_mu0_closed_form"] = {
        "closed_form": "mu = 0: r(t) = r0 + u0 * t, "
                       "u(t) = u0 (uniform rectilinear motion;"
                       " section 1.3 confirmation item 1: the "
                       "base arm is unaffected by the forcing)",
        "base_group_maxima": {
            "rhs1": {"base_r": dev["rhs1"]["base_r"],
                     "base_u": dev["rhs1"]["base_u"]},
            "rhs2": {"base_r": dev["rhs2"]["base_r"],
                     "base_u": dev["rhs2"]["base_u"]}},
        "threshold": ANCHOR_THRESHOLD,
        "not_the_section2_kepler_anchor": "this record covers "
                       "the mu = 0 closed form only; the "
                       "section 2 base-arm Kepler anchor (actual"
                       " mu, analytic Kepler solution) is the "
                       "separate 'kepler_anchor' record of "
                       "run_kepler_anchor"}
    a2, w = _anchor_unit("anchor_a2")
    watches.append(w)
    out["a2_seconds"] = a2["seconds"]
    out["diagnostics_dps50"] = a2["deviations"]
    dec = bii.load_case_table_decimal()
    case_dec = None
    for c in dec["cases"]:
        if c["case_id"] == "B2-1e-09@I-S":
            case_dec = c
    assert case_dec is not None
    expect = _ap_expectation_independent(dec, case_dec)
    got = a1["ap_anchor"]
    bit_ok = all(_ld_of(got[i]) == expect[i] for i in range(3))
    out["ap_method_a_bit_exact"] = bool(bit_ok)
    out["ap_expectation_ld"] = _vec_ld_str(expect)
    unrounded = bii.ap_expectation_mpf(dec, case_dec)
    rounding = []
    for i in range(3):
        rounded_m = bii.longdouble_to_mpf_exact(expect[i])
        rounding.append(float((unrounded[i] - rounded_m)
                              / bii.decimal_to_mpf(
                                  dec["orbit"]["g0"])))
    out["ap_rounding_dimless_by_g0"] = rounding
    out["ok"] = bool(out["mandatory_ok"] and bit_ok)
    return out, watches


def run_kepler_anchor(stage_deadline, res=None):
    """The base-arm Kepler anchor of specification section 2
    (EVP-470 R3-B): the base arms of RHS-1 / RHS-2 at the
    representative case's ACTUAL mu, checked against the
    analytic Kepler solution over one period at setting M1.
    Both routes' base-group maxima (normalised by a / S_u)
    must be <= 3e-10 -- the section 1.3 threshold applied to
    the base groups; section 2 fixes no separate numeric
    criterion for this anchor.

    This check is DISTINCT from the mu = 0 closed-form record
    of the section 1.3 anchor (uniform rectilinear motion),
    and no pre-existing passed record substitutes for it:
    gate2's Kepler records cover the Taylor reference's base
    arm (kepler_vs_ref3_base) and the gate line's float64
    core, neither of which exercises this runner's dedicated
    RHS base arms. Returns (record, watches)."""
    out = {"case_id": "B2-1e-09@I-S",
           "threshold": ANCHOR_THRESHOLD,
           "reference": "analytic Kepler solution "
                        "(g03diff_gd2b_ref.kepler_reference, "
                        "dps 80), built from the float64 "
                        "renderings of A1's longdouble initial "
                        "state and mu (the gate-line input form;"
                        " the rendering difference is at the "
                        "1e-17 relative level, far below the "
                        "threshold)",
           "normalisation": "base_r by a, base_u by S_u "
                            "(case-table constants); RMS over "
                            "components, max over the 9 sample "
                            "times"}
    if res is not None:
        payload, watch = _up(res, "kepler_anchor", {},
                             SINGLE_RUN_LIMIT_S, stage_deadline)
    else:
        payload, watch = _run_unit("kepler_anchor", {},
                                   SINGLE_RUN_LIMIT_S,
                                   stage_deadline)
    out["seconds"] = payload["seconds"]
    out["deviations"] = payload["deviations"]
    out["ok"] = bool(all(
        payload["deviations"][r][g] <= ANCHOR_THRESHOLD
        for r in ("rhs1", "rhs2")
        for g in ("base_r", "base_u")))
    return out, [watch]


def _ap_expectation_independent(dec_doc, case_dec):
    """The runner-side independent a_p expectation: Decimal
    definitions -> mpmath product at dps 80 -> longdouble via
    decimal-string rounding of a 40-digit rendering (a code
    path independent of the RHS module's integer-mantissa
    rounding; agreement of the two is the method-A check)."""
    from mpmath import mp, mpf
    old = mp.dps
    mp.dps = 80
    try:
        beta = mpf(str(case_dec["beta"]))
        g0 = mpf(str(dec_doc["orbit"]["g0"]))
        out = []
        for d in dec_doc["basis"]["d_hat"]:
            v = beta * g0 * mpf(str(d))
            # EVP-444 R6: format(mpf, '.40e') raises TypeError
            # on mpmath 1.2.1; the mpf-native nstr rendering
            # (50 significant digits) feeds numpy's correctly
            # rounded strtold parse instead.
            out.append(np.longdouble(mp.nstr(v, 50)))
        return out
    finally:
        mp.dps = old


# ----------------------------------------------------------------------
# section 5.4: cost estimate (executed at pre-start)
# ----------------------------------------------------------------------

def estimate_costs(anchor):
    """Section 5.4 cost estimate: every component's predicted
    time by proportional scaling from measured precedents --
    gate2's BI_S stage walls (A1 routes, A2 control, two-arm,
    restoration; one period each), the audit probes B' / A'
    reference seconds (one period, B2-1e-09@I-S), and this
    pre-start's anchor timings as a cross-check. Components:
    A1 method (1), A1 method (2), A2 method (1), A2 method
    (2), two-arm contrast, RHS-5 restoration, local
    propagation, multiprecision references (finite-response
    and variational). Feasibility (the section 5.4 safety
    rule): EVERY stage's predicted total <=
    FEASIBILITY_LIMIT_S (half the stage cap). L1 is not in the
    standard execution set."""
    doc = _doc_f()
    g2 = load_json(GATE2_RESULTS)
    au = load_json(AUDIT_RESULTS)
    bi_s_cases = g2["stages"]["BI_S"]["cases"]

    def mean_wall(key):
        vals = [c[key]["wall_s"] for c in bi_s_cases.values()
                if isinstance(c.get(key), dict)
                and "wall_s" in c[key]]
        return sum(vals) / len(vals) if vals else 0.0

    prec = {
        "a1_m1_per_period": mean_wall("method1_A1"),
        "a1_m2_per_period": mean_wall("method2_A1"),
        "a2_per_period_one_route": mean_wall(
            "method1_A2_control"),
        "two_arm_per_period": mean_wall("two_arm"),
        "restoration_per_period": mean_wall("restoration_A1"),
    }
    ref3_sec = au["probes"]["B'"]["seconds_ref3"]
    var_sec = au["probes"]["A'"]["seconds"]
    prec["ref3_per_period_all_variants"] = sum(
        ref3_sec.values())
    # EVP-444 R7-B: the variational reference now runs the
    # third setting (dps 120 / tol 1e-50) as well; the audit
    # probe A' measured all three settings, and the estimate
    # reflects all three
    prec["varmp_per_period_variants_used"] = (
        var_sec["dps80_tol40"] + var_sec["dps120_tol40"]
        + var_sec["dps120_tol50"])
    # one local exact propagation covers at most T/4 (the
    # largest ladder step) at the strictest reference setting;
    # scaled from the B' dps120/tol-50 one-period measurement
    prec["local_exact_per_unit"] = \
        ref3_sec["dps120_tol50"] * 0.25
    prec["anchor_a1_seconds_one_period"] = anchor["a1_seconds"]
    prec["anchor_a2_seconds_one_period"] = anchor["a2_seconds"]
    parts = {}
    feasible = True
    for stage in STAGES:
        comp = {"a1_method1_s": 0.0, "a1_method2_s": 0.0,
                "a2_method1_s": 0.0, "a2_method2_s": 0.0,
                "two_arm_s": 0.0, "restoration_s": 0.0,
                "local_s": 0.0, "references_s": 0.0}
        for case_id in CASES_OF_STAGE[stage]:
            case_f = _case_f(doc, case_id)
            per = float(case_f["n_periods"])
            comp["a1_method1_s"] += prec["a1_m1_per_period"] * per
            comp["a1_method2_s"] += prec["a1_m2_per_period"] * per
            n_local = len(case_f["local_sample_k"]) * 6
            comp["local_s"] += prec["local_exact_per_unit"] \
                * n_local
            if stage != "BIi-L":
                comp["a2_method1_s"] += \
                    prec["a2_per_period_one_route"] * per
                comp["a2_method2_s"] += \
                    prec["a2_per_period_one_route"] * per
                comp["references_s"] += (
                    prec["ref3_per_period_all_variants"]
                    + prec["varmp_per_period_variants_used"]) * per
                comp["two_arm_s"] += prec["two_arm_per_period"] \
                    * per
                if case_id in doc["restoration_cases"]:
                    comp["restoration_s"] += \
                        prec["restoration_per_period"] * per
                if case_id in doc["linked_control_cases"]:
                    comp["a1_method1_s"] += \
                        prec["a1_m1_per_period"] * per
            else:
                # H1 route 1 (self-convergence) + two-arm at
                # both settings (setting-change spread)
                comp["a1_method1_s"] += \
                    prec["a1_m1_per_period"] * per
                comp["two_arm_s"] += \
                    2 * prec["two_arm_per_period"] * per
        comp["total_s"] = sum(comp.values())
        comp["feasible"] = bool(
            comp["total_s"] <= FEASIBILITY_LIMIT_S)
        feasible = feasible and comp["feasible"]
        # EVP-477 (limited addendum, F476-2): the A2 status
        # of the stage is recorded explicitly. For BIi-L the
        # A2 routes are omitted BY DESIGN; its a2_method1_s /
        # a2_method2_s entries above are the planned
        # allocation of 0 s -- a planning value, NOT a
        # measured execution time -- and the omission is not
        # a precision PASS.
        if stage == "BIi-L":
            comp["a2_status"] = "NOT_RUN_BY_DESIGN"
            comp["a2_allocation_note"] = (
                "a2_method1_s / a2_method2_s are the "
                "planned allocation (0 s) under the limited "
                "addendum EVP-477, not measured times; the "
                "A2 omission is by design and is not a "
                "precision PASS")
        else:
            comp["a2_status"] = "RUN"
        parts[stage] = comp
    return {"parts": parts,
            "feasibility_limit_s": FEASIBILITY_LIMIT_S,
            "feasible": bool(feasible),
            "basis": {"precedents": prec,
                      "bii_l_a2": "NOT_RUN_BY_DESIGN "
                                  "(limited addendum "
                                  "EVP-477): the BIi-L A2 "
                                  "method (1) / (2) entries "
                                  "are the planned allocation "
                                  "of 0 s, not measurements",
                      "scaling": "linear in n_periods per case "
                                 "from the one-period precedents;"
                                 " A2 method (2) uses the A2 "
                                 "method (1) precedent (same "
                                 "order); local units = local "
                                 "sample count x 6 step widths, "
                                 "route 1 only (gate2 precedent)",
                      "l1_in_standard_set": False,
                      "clock_note": "costs measured by THIS "
                                    "runner (the anchor timings "
                                    "and every unit wall) are on "
                                    "CLOCK_MONOTONIC (EVP-470 "
                                    "R4-B); the gate2 / audit "
                                    "precedent walls were "
                                    "recorded by those frozen "
                                    "runners on their own clocks "
                                    "and enter only as "
                                    "proportional precedents"}}


# ----------------------------------------------------------------------
# past runs / parent-lost recovery
# ----------------------------------------------------------------------

def _preserve_past_runs():
    """gate2 precedent: an existing results file is preserved
    into past_runs (as data) before the new results document is
    written; an existing manifest file's bytes are summarised
    into the new manifest."""
    past = []
    if os.path.exists(RESULTS_PATH):
        try:
            prev = load_json(RESULTS_PATH)
            past = prev.get("past_runs", [])
            entry = {"archived_at": _now_iso(),
                     "run_id": prev.get("run_id"),
                     "stages": prev.get("stages")}
            past = past + [entry]
        except Exception:
            past = [{"archived_at": _now_iso(),
                     "note": "previous results unreadable"}]
    return past


def _group_live_members(pgid):
    """The live (non-zombie) member PIDs of a process group,
    from /proc: a process group counts as gone only when no
    live member remains (specification section 5.3 item 5,
    guarantee G2). Zombies are not live members (their exit
    status is reaped by their parent or by init). When /proc
    is unavailable, falls back to a killpg existence probe and
    reports the pgid itself as an opaque member.

    EVP-444 R2-C: an OBSERVATION FAILURE is never reported as
    group extinction. If a /proc entry cannot be read for a
    reason other than the process having vanished mid-scan
    (FileNotFoundError, a normal race), the observation is
    incomplete and this function returns None ('unknown');
    callers must treat None as NOT gone. Likewise a killpg
    probe that cannot be performed (PermissionError) reports
    the group as present, never as gone."""
    pgid = int(pgid)
    try:
        entries = os.listdir("/proc")
    except OSError:
        entries = None
    if entries is not None:
        members = []
        incomplete = False
        for name in entries:
            if not name.isdigit():
                continue
            try:
                with open("/proc/%s/stat" % name, "rb") as fh:
                    data = fh.read()
            except FileNotFoundError:
                continue
            except OSError:
                incomplete = True
                continue
            rparen = data.rfind(b")")
            if rparen < 0:
                incomplete = True
                continue
            fields = data[rparen + 2:].split()
            try:
                state = fields[0].decode("ascii", "replace")
                pgrp = int(fields[2])
            except (IndexError, ValueError):
                incomplete = True
                continue
            if pgrp == pgid and state != "Z":
                members.append(int(name))
        if incomplete:
            return None
        return members
    try:
        os.killpg(pgid, 0)
        return [pgid]
    except ProcessLookupError:
        return []
    except PermissionError:
        return [pgid]


def _proc_start_time(pid):
    """The start time of a process (field 22 of /proc/<pid>/
    stat, clock ticks since boot), or None when the process
    is gone or cannot be observed. Together with the PID this
    identifies a process instance: a recycled PID has a
    different start time (EVP-444 R2-C)."""
    try:
        with open("/proc/%d/stat" % int(pid), "rb") as fh:
            data = fh.read()
    except OSError:
        return None
    rparen = data.rfind(b")")
    if rparen < 0:
        return None
    fields = data[rparen + 2:].split()
    try:
        return int(fields[19])
    except (IndexError, ValueError):
        return None


def _pid_is_runner(pid):
    """True when pid is a live process whose command line is
    this runner (used to distinguish a stage whose parent is
    still alive -- a concurrent invocation -- from a stage
    left behind by a dead parent, EVP-444 R2-C)."""
    if not pid:
        return False
    try:
        os.kill(int(pid), 0)
    except (ProcessLookupError, ValueError):
        return False
    except PermissionError:
        return True
    try:
        with open("/proc/%d/cmdline" % int(pid), "rb") as fh:
            cmdline = fh.read()
        return b"g03diff_gd2b_bii_run" in cmdline
    except OSError:
        return True


def _terminate_group(pgid, expected_start_time=None):
    """The stop procedure for one recorded process group at
    next-start recovery (specification section 5.3 items 6
    and 7): if the group is alive, SIGTERM to the whole group,
    TERM_GRACE_S grace, SIGKILL, and confirmation by group
    emptiness. Returns a record with the request / kill /
    confirmation timestamps kept separate (G2).

    EVP-444 R2-C: before any termination request is sent, the
    recorded group's identity is re-verified. When the unit
    was started, the leader's start time was recorded; if the
    process now occupying the recorded PGID has a DIFFERENT
    start time, the PGID has been recycled by an unrelated
    process group, which is NOT signalled. An observation
    failure (members unknown) is never treated as extinction:
    the record is left unconfirmed, with the last observed
    group state preserved. (EVP-470 R2-C below refines the
    order and the outcomes: membership is observed first, and
    a recycled PGID with live members is unconfirmed, not
    confirmed-gone.)

    EVP-470 R2-A: 'alive_at_check' is TRI-STATE -- True (live
    members observed), False (the group was observed empty, or
    its PGID was verifiably recycled) or None (the group state
    could not be observed: UNKNOWN). The previous form coerced
    None with bool(), so an unobservable group read as 'not
    alive' and the aggregate blocked judgement in
    recover_parent_lost (alive_at_check AND NOT confirmed)
    let an unconfirmed group through. UNKNOWN is neither
    'alive' nor 'gone'; it falls on the blocked side because
    recovery blocks on 'confirmed is not True'.

    EVP-470 R2-C: the identity gate applies BEFORE ANY
    SIGNAL is sent to a group that still has live members.
    When the leader's start time cannot be obtained, or a
    different process occupies the recorded PGID, the group's
    identity is NOT taken as confirmed and the group is not
    signalled -- the record is left unconfirmed. (A group
    observed EMPTY needs no signal and no identity: its
    extinction is directly observed, and a recycled PGID
    whose new holder is not a member of an empty group
    cannot be reached by a signal that is never sent.) The
    identity is also re-verified immediately before SIGKILL
    is sent: if the process then occupying the recorded PGID
    has a different start time, the PGID was recycled during
    the grace period and SIGKILL is NOT sent to it.

    EVP-472 R2-C (F472-1 / F472-2): the identity check is in
    POSITIVE form. identity_confirmed is True only when the
    recorded start time is not None AND the re-obtained start
    time is not None AND the two are equal; in every other
    case, while the group has live members, NO signal is sent
    (SIGTERM and SIGKILL alike). The previous form placed the
    SIGTERM gate inside 'expected_start_time is not None', so
    a missing recorded start time skipped the check and the
    group was signalled; and the pre-SIGKILL re-check treated
    an unobtainable (None) re-read as no anomaly, so SIGKILL
    went out. A group already observed empty needs no signal
    and no identity: that path is unchanged."""
    import signal
    rec = {"pgid": int(pgid), "checked_at": _now_iso()}
    if expected_start_time is not None:
        rec["expected_leader_start_time"] = expected_start_time
    members = _group_live_members(pgid)
    rec["alive_at_check"] = (None if members is None
                             else bool(members))
    rec["group_state"] = ("unknown" if members is None
                          else "alive" if members else "gone")
    rec["live_members_at_check"] = members
    if members == []:
        rec["confirmed"] = True
        rec["t_confirmed"] = _now_iso()
        if expected_start_time is not None:
            current = _proc_start_time(pgid)
            rec["leader_start_time_at_check"] = current
            if current is not None \
                    and current != expected_start_time:
                rec["pgid_reused"] = True
                rec["note"] = "the recorded process group is " \
                              "gone (observed empty); its PGID " \
                              "has since been recycled by an " \
                              "unrelated process, which was NOT " \
                              "signalled"
        return rec
    if members is None:
        rec["confirmed"] = False
        rec["note"] = "group state could not be observed; " \
                      "an observation failure is not treated " \
                      "as extinction"
        return rec
    # The group has live members and would be signalled: the
    # identity gate applies first, in POSITIVE form
    # (EVP-472 R2-C): identity is confirmed only when the
    # recorded start time exists, the re-obtained start time
    # exists, and the two are equal. A missing recorded start
    # time is a failure of the check, not a reason to skip
    # it (F472-1).
    current = _proc_start_time(pgid)
    rec["leader_start_time_at_check"] = current
    identity_confirmed = (
        expected_start_time is not None
        and current is not None
        and current == expected_start_time)
    rec["identity_confirmed"] = bool(identity_confirmed)
    if identity_confirmed is not True:
        rec["confirmed"] = False
        rec["live_members_at_failure"] = members
        rec["last_observed_group_state"] = {
            "members": members, "observed_at": _now_iso()}
        if expected_start_time is not None \
                and current is not None:
            rec["pgid_reused"] = True
            rec["note"] = "the process now occupying the " \
                          "recorded PGID has a different start " \
                          "time: the PGID has been recycled " \
                          "and the observed members cannot be " \
                          "attributed to the recorded group; " \
                          "the group was NOT signalled and " \
                          "the stop is unconfirmed"
        elif expected_start_time is None:
            rec["note"] = "the group has live members but " \
                          "no leader start time was recorded " \
                          "for it, so its identity cannot be " \
                          "confirmed (EVP-472 R2-C, F472-1); " \
                          "the group was NOT signalled and " \
                          "its termination is unconfirmed"
        else:
            rec["note"] = "the group has live members but " \
                          "the recorded leader's start time " \
                          "could not be re-obtained, so the " \
                          "group's identity is NOT confirmed " \
                          "(EVP-472 R2-C); the group was NOT " \
                          "signalled and its termination is " \
                          "unconfirmed"
        return rec
    t0 = time.monotonic()
    try:
        os.killpg(int(pgid), signal.SIGTERM)
    except (ProcessLookupError, PermissionError):
        pass
    rec["t_request"] = _now_iso()
    t_kill = None
    last_members = members
    while True:
        observed = _group_live_members(pgid)
        if observed == []:
            rec["confirmed"] = True
            rec["t_confirmed"] = _now_iso()
            rec["elapsed_s"] = time.monotonic() - t0
            return rec
        if observed is not None:
            last_members = observed
        now = time.monotonic()
        if t_kill is None and now - t0 >= TERM_GRACE_S:
            # EVP-470 R2-C: re-verify the group's identity
            # immediately before SIGKILL. A different start
            # time means the recorded leader is gone and its
            # PID has been recycled; SIGKILL is then NOT sent
            # (killpg could reach the unrelated group that now
            # holds the PGID), and the stop stays unconfirmed
            # unless the group itself reads empty.
            # EVP-472 R2-C (F472-2): the re-verification is
            # in POSITIVE form -- SIGKILL is sent only when
            # the identity is confirmed again (recorded start
            # time present, re-obtained start time present,
            # and equal). An unobtainable re-read (None) no
            # longer passes through to SIGKILL.
            current = _proc_start_time(pgid)
            rec["leader_start_time_before_kill"] = current
            kill_identity_confirmed = (
                expected_start_time is not None
                and current is not None
                and current == expected_start_time)
            if kill_identity_confirmed is not True:
                rec["identity_confirmed"] = False
                rec["confirmed"] = False
                if expected_start_time is not None \
                        and current is not None:
                    rec["pgid_reused"] = True
                rec["live_members_at_failure"] = \
                    last_members
                rec["last_observed_group_state"] = {
                    "members": last_members,
                    "observed_at": _now_iso()}
                rec["elapsed_s"] = time.monotonic() - t0
                rec["note"] = "the recorded leader's identity" \
                              " could not be positively " \
                              "re-confirmed immediately before" \
                              " SIGKILL (the re-obtained start" \
                              " time is missing or different:" \
                              " the PGID may have been " \
                              "recycled during the grace " \
                              "period), so SIGKILL was NOT " \
                              "sent and the stop is " \
                              "unconfirmed (EVP-472 R2-C)"
                return rec
            try:
                os.killpg(int(pgid), signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
            t_kill = now
            rec["t_kill"] = _now_iso()
        if t_kill is not None \
                and now - t_kill >= TERM_GRACE_S:
            rec["confirmed"] = False
            rec["live_members_at_failure"] = last_members
            rec["last_observed_group_state"] = {
                "members": last_members,
                "observed_at": _now_iso()}
            rec["elapsed_s"] = time.monotonic() - t0
            return rec
        time.sleep(1.0)


def recover_parent_lost(results):
    """Next-start recovery (specification section 5.3 items 6
    and 7; EVP-440 R2; EVP-444 R2-A / R2-B / R2-C).

    Open records -- stages in RUNNING, STOP_UNCONFIRMED or
    PARENT_LOST state, and the pre-start record (R2-B: the
    pre-start units are managed exactly like stage units) --
    have ALL their recorded process groups whose termination
    was never confirmed checked; a surviving group is
    terminated (SIGTERM, grace, SIGKILL, after the PGID-reuse
    identity check of R2-C) and its emptiness confirmed, with
    the course recorded.

    R2-A: a stage already marked PARENT_LOST REMAINS a
    recovery target while any of its groups is unconfirmed.
    (The previous form dropped it from the scan once its
    status had been rewritten from RUNNING, so a failed stop
    confirmation at the first recovery made the stage
    permanently unresolvable and every later start refused
    forever.)

    R2-C: a RUNNING record whose recorded parent process is
    still alive is NOT parent-lost -- it belongs to a
    concurrent invocation; recovery reports it as
    'active_stages' and callers must refuse to start until it
    resolves. A record whose groups are now all confirmed
    gone gains a resolution record; the stage itself stays
    INCOMPLETE (a STOP_UNCONFIRMED stage's re-execution
    requires a new run_id). If any recorded group cannot be
    confirmed gone, recovery is 'blocked' and no stage may
    start. Persists before anything else proceeds; returns
    the list of stage names newly marked PARENT_LOST."""
    recovered = []
    stages = results.get("stages", {})
    open_records = {}
    for name in STAGES:
        rec = stages.get(name)
        if isinstance(rec, dict) and rec.get("status") in (
                "RUNNING", "STOP_UNCONFIRMED", "PARENT_LOST"):
            open_records[name] = rec
    prestart_rec = results.get("prestart_record")
    if isinstance(prestart_rec, dict) \
            and prestart_rec.get("status") in (
                "RUNNING", "STOP_UNCONFIRMED", "PARENT_LOST"):
        open_records["PRESTART"] = prestart_rec
    if not open_records:
        return recovered
    # a RUNNING record with a live runner parent is a
    # concurrent invocation, not a lost parent
    active = []
    for name, rec in open_records.items():
        if rec.get("status") == "RUNNING" \
                and _pid_is_runner(rec.get("parent_pid")):
            active.append(name)
    pgids = []
    start_times = {}

    def _add(p, start_time=None):
        if p and int(p) not in pgids:
            pgids.append(int(p))
        if p and start_time is not None:
            start_times[int(p)] = start_time

    for name, rec in open_records.items():
        if name in active:
            continue
        _add(rec.get("current_unit_pgid"),
             rec.get("current_unit_start_time"))
        for u in rec.get("units") or []:
            if isinstance(u, dict) \
                    and u.get("termination_confirmed") is not True:
                _add(u.get("pgid"), u.get("leader_start_time"))
    changed = False
    for name, rec in open_records.items():
        if name in active:
            continue
        if rec.get("status") == "RUNNING":
            rec["status"] = "PARENT_LOST"
            rec["parent_lost"] = {
                "detected_at": _now_iso(),
                "handling": "the parent that started this "
                            "record is gone; every recorded "
                            "process group is terminated and "
                            "confirmed in the recovery record "
                            "below before any stage may start "
                            "(section 5.3 item 7). The record "
                            "is not complete"}
            recovered.append(name)
            changed = True
    group_records = [_terminate_group(p, start_times.get(p))
                     for p in pgids]
    by_pgid = {g["pgid"]: g for g in group_records}
    # EVP-470 R2-A: recovery is blocked when ANY checked group
    # is not confirmed gone -- 'confirmed is not True' is the
    # whole rule. The previous form required alive_at_check
    # AND not confirmed, which coerced an UNKNOWN group state
    # (alive_at_check None) to 'not alive' and let a group
    # whose termination was never confirmed through.
    blocked = any(g.get("confirmed") is not True
                  for g in group_records)
    for name, rec in open_records.items():
        if name in active:
            continue
        if rec.get("status") not in (
                "STOP_UNCONFIRMED", "PARENT_LOST"):
            continue
        rec_pgids = set()
        if rec.get("current_unit_pgid"):
            rec_pgids.add(int(rec["current_unit_pgid"]))
        for u in rec.get("units") or []:
            if isinstance(u, dict) and u.get("pgid"):
                rec_pgids.add(int(u["pgid"]))
        resolved = all(
            (p in by_pgid and by_pgid[p].get("confirmed"))
            or _group_live_members(p) == []
            for p in rec_pgids)
        rec.setdefault("recovery_resolutions", []).append(
            {"checked_at": _now_iso(),
             "pgids": sorted(rec_pgids),
             "resolved": bool(resolved),
             # EVP-472 R4-B (F472-5): the resolution keeps the
             # three-state distinction of the stop
             # confirmation. A group confirmed gone only NOW,
             # at recovery, is a STOP_UNCONFIRMED that has
             # since been resolved -- not a confirmation
             # inside the original window: the record remains
             # INCOMPLETE and re-execution still requires a
             # new run_id. A group still unconfirmed remains
             # STOP_UNCONFIRMED and blocked.
             "termination_confirmation_state":
                 "stop_unconfirmed_resolved" if resolved
                 else "stop_unconfirmed",
             "note": "the record remains INCOMPLETE; for a "
                     "STOP_UNCONFIRMED stage, re-execution "
                     "requires a new run_id (a new pre-start),"
                     " per section 5.3 item 6"})
        changed = True
    results["recovery"] = {
        "checked_at": _now_iso(),
        "parent_lost_stages": recovered,
        "active_stages": active,
        "groups": group_records,
        "blocked": bool(blocked),
        "handling": "while 'blocked' is true, or any stage is"
                    " listed in 'active_stages' (a concurrent"
                    " invocation is running it), no stage may"
                    " start (an unconfirmed process group may"
                    " still be running)"}
    if changed or group_records:
        save_json_atomic(RESULTS_PATH, results)
    return recovered


# ----------------------------------------------------------------------
# CHILD SIDE (leaf). Everything below this line that the child
# executes is process-creation-free: no subprocess, no os.system,
# no os.posix_spawn, no multiprocessing. The child imports this
# same module (whose top level performs no process creation),
# sets PR_SET_PDEATHSIG, verifies its parent PID, runs ONE unit,
# writes its result file atomically and exits.
# ----------------------------------------------------------------------

def _set_pdeathsig():
    import ctypes
    import signal
    libc = ctypes.CDLL(None, use_errno=True)
    PR_SET_PDEATHSIG = 1
    # Specification section 5.3 item 2 / item 7: the kernel
    # sends SIGKILL on the parent's death (EVP-440 R2: the
    # first implementation used SIGTERM, which is not the
    # specified signal).
    if libc.prctl(PR_SET_PDEATHSIG, signal.SIGKILL, 0, 0,
                  0) != 0:
        raise OSError("prctl(PR_SET_PDEATHSIG) failed")


def _mp_str(v, digits=125):
    """Lossless mpf -> string rendering (EVP-444 R6).

    The previous rendering, format(v, '.<digits>e'), raises
    TypeError on mpmath 1.2.1 (mpf.__format__ does not accept
    a float-style format spec; measured). mp.nstr is the
    mpf-native rendering; it is given digits + 10 significant
    digits so that parsing the string back at the working
    precision (the caller parses at dps >= the digits the
    value was produced with) recovers the value exactly --
    measured: 200 random mpf values at dps 120 round-trip
    with 0 failures through nstr(digits + 10) and mpf()."""
    from mpmath import mp
    return mp.nstr(v, digits + 10, strip_zeros=False)


def _mp_of(s):
    from mpmath import mpf
    return mpf(s)


def _child_canonical(case_id):
    import g03diff_gd2b_bii_rhs as bii
    dec = bii.load_case_table_decimal()
    case_dec = None
    for c in dec["cases"]:
        if c["case_id"] == case_id:
            case_dec = c
    if case_dec is None:
        raise ValueError("unknown case " + case_id)
    inp = bii.canonical_inputs_ld(dec, case_dec)
    return dec, case_dec, inp


MAX_STEP_DAY = 0.25


def _f64_doc():
    return load_json(CASES_PATH)


def _case_f64(doc, case_id):
    for c in doc["cases"]:
        if c["case_id"] == case_id:
            return c
    raise ValueError("unknown case " + case_id)


def _sample_times_f64(case_f):
    import g03diff_gd2b_run as run
    return [float(t) for t in run.sample_times(case_f)]


def _canonical_record(fun, arith, coef, z0, case_f, doc_f,
                      setting, mode="block", ts=None, t0=0.0,
                      t_end=None):
    """One CanonicalStepper integration on the augmented
    landing grid (the gate2.run_canonical construction), with
    the gate2._stepper_record record form: float64 sample
    renderings (the judgment basis) plus full-precision sample
    strings."""
    import g03diff_gd2b_core as core
    import g03diff_gd2b_gate as gate
    import g03diff_gd2b_r5 as r5
    import g03diff_gd2b_run as run
    if ts is None:
        ts = _sample_times_f64(case_f)
    if t_end is None:
        t_end = float(ts[-1])
    rtol, atol = core.rtol_atol_12(case_f, doc_f, setting)
    stepper = r5.CanonicalStepper(fun, run.BLOCKS12, rtol, atol,
                                  coef, arith)
    grid = gate.augmented_grid(ts, t_end, MAX_STEP_DAY)
    # EVP-470 R4-B: measured costs in this runner are taken on
    # CLOCK_MONOTONIC (time.monotonic), the specification's
    # unified clock -- the same clock as the deadline
    # management and the reference entries (EVP-444 R4-A). The
    # clock is named in the record.
    t_start = time.monotonic()
    out = stepper.integrate(float(t0), z0, float(t_end),
                            mode=mode, sample_times=grid,
                            h_min=float(doc_f["orbit"]["T"])
                            * doc_f["common"]["h_min_factor"])
    wall = time.monotonic() - t_start
    rows = [out["samples"][float(t)] for t in ts]
    samples_f64 = r5.samples_to_f64(rows, arith)
    return {"status": out["status"],
            "stop_reason": out["stop_reason"],
            "wall_s": wall,
            "wall_clock": "time.monotonic (CLOCK_MONOTONIC)",
            "n_accept": out["n_accept"],
            "n_reject": out["n_reject"],
            "n_rhs": out["n_rhs"],
            "steps_accepted": out["steps"],
            "steps_rejected": out["rejected"],
            "samples": samples_f64.tolist(),
            "samples_full": r5.samples_full_strings(rows, arith),
            "rtol_atol_rule": "core.rtol_atol_12, setting "
                              + setting,
            "coefficients": "canonical (original decimal "
                            "literals)"}


def _z0_ld(inp):
    return np.concatenate([inp["r0"], inp["u0"],
                           np.zeros(6, dtype=np.longdouble)])


def _anchor_deviations(samples, ts, r0, u0, a_p, s_dr, s_du,
                       scale_a, scale_su):
    """Dimensionless deviations from the mu = 0 closed forms
    (specification section 1.3): group RMS per sample,
    normalised -- difference and variational groups by
    (S_delta_r, S_delta_u), the base arm by (a, S_u) -- then
    maximised over samples. samples maps t -> 12-vector (the
    single-arm route is passed embedded in a 12-vector whose
    first 6 components are the arm). Returns per-group maxima
    for the difference part and the base part."""
    dev = {"delta_r": 0.0, "delta_u": 0.0,
           "base_r": 0.0, "base_u": 0.0}
    for t in ts:
        tf = float(t)
        z = samples[t]
        ana_dr = 0.5 * a_p * (tf * tf)
        ana_du = a_p * tf
        dr = np.sqrt(np.mean(((z[6:9] - ana_dr) / s_dr) ** 2))
        du = np.sqrt(np.mean(((z[9:12] - ana_du) / s_du) ** 2))
        br = np.sqrt(np.mean(((z[0:3] - (r0 + u0 * tf))
                              / scale_a) ** 2))
        bu = np.sqrt(np.mean(((z[3:6] - u0) / scale_su) ** 2))
        dev["delta_r"] = max(dev["delta_r"], float(dr))
        dev["delta_u"] = max(dev["delta_u"], float(du))
        dev["base_r"] = max(dev["base_r"], float(br))
        dev["base_u"] = max(dev["base_u"], float(bu))
    return dev


def _struct_decompose(x):
    """Independent decomposition of a longdouble from its raw
    bytes, via struct (EVP-444 R1-A): returns (sign, man,
    exp2) with x == (-1)**sign * man * 2**exp2 exactly. This
    code path is deliberately independent of the RHS module's
    numpy-bytes decomposition used by the production
    conversion."""
    import struct
    raw = np.array([x], dtype=np.longdouble).tobytes()
    man = struct.unpack("<Q", raw[0:8])[0]
    se = struct.unpack("<H", raw[8:10])[0]
    sign = (se >> 15) & 1
    efield = se & 0x7FFF
    e_unbiased = -16382 if efield == 0 else efield - 16383
    return sign, man, e_unbiased - 63


def _exact_diff_record(label, x, bii):
    """One component of the formal conversion identity test
    (specification section 1.7; EVP-444 R1-A): the production
    exact conversion's mpf value minus the independent
    struct + Fraction truth, evaluated two independent ways --
    (a) multiprecision subtraction at 200 digits against the
    truth rebuilt as an mpf from the struct decomposition,
    and (b) exact Fraction arithmetic on the converted
    value's own (sign, mantissa, exponent) decomposition.
    Both differences must be EXACTLY zero."""
    from fractions import Fraction
    from mpmath import mp, mpf
    from mpmath.libmp import from_man_exp
    x = np.longdouble(x)
    conv = bii.longdouble_to_mpf_exact(x)
    sign, man, exp2 = _struct_decompose(x)
    truth_frac = Fraction(man) * Fraction(2) ** exp2
    if sign:
        truth_frac = -truth_frac
    with mp.workprec(200):
        truth_mpf = mpf(from_man_exp(-man if sign else man,
                                     exp2, 256, "n"))
        diff_mpf = conv - truth_mpf
    csign, cman, cexp, _cbc = conv._mpf_
    conv_frac = Fraction(cman) * Fraction(2) ** cexp
    if csign:
        conv_frac = -conv_frac
    diff_frac = conv_frac - truth_frac
    return {"label": label, "value_ld": _ld_str(x),
            "mpf_diff": mp.nstr(diff_mpf, 30),
            "fraction_diff": str(diff_frac),
            "exact_zero": bool(diff_mpf == 0
                               and diff_frac == 0)}


def _unit_convtest(args):
    """The formal conversion identity test (specification
    section 1.7 items 1-3; EVP-444 R1-A). Components: the
    canonical initial state (r0, u0) and mu (common to every
    case), and the a_p of EVERY B-ii case in the case table
    -- every distinct forcing value actually handed to A1,
    not only the beta = 1e-9 representative. Probes: values
    with information in the last mantissa bits. Contrast: the
    legacy mpf(float(x)) path on the probe 1 + 2^-63, whose
    difference must be nonzero."""
    import g03diff_gd2b_bii_rhs as bii
    dec = bii.load_case_table_decimal()
    components = []
    seen_states = set()
    for case_dec in dec["cases"]:
        if case_dec.get("group") != "B-ii":
            continue
        inp = bii.canonical_inputs_ld(dec, case_dec)
        key = (tuple(str(v) for v in inp["r0"]),
               tuple(str(v) for v in inp["u0"]),
               str(inp["mu"]))
        if key not in seen_states:
            seen_states.add(key)
            for i, v in enumerate(inp["r0"]):
                components.append(_exact_diff_record(
                    "initial_state.r0[%d]" % i, v, bii))
            for i, v in enumerate(inp["u0"]):
                components.append(_exact_diff_record(
                    "initial_state.u0[%d]" % i, v, bii))
            components.append(_exact_diff_record(
                "mu", inp["mu"], bii))
        for i, v in enumerate(inp["a_p"]):
            components.append(_exact_diff_record(
                "a_p[%s][%d]" % (case_dec["case_id"], i),
                v, bii))
    one = np.longdouble(1)
    probe_values = [
        ("1+2^-63", one + np.ldexp(one, -63)),
        ("1-2^-64", one - np.ldexp(one, -64)),
        ("1+2^-64", one + np.ldexp(one, -64)),
        ("-(1+2^-63)", -(one + np.ldexp(one, -63))),
    ]
    probes = [_exact_diff_record("probe " + name, v, bii)
              for name, v in probe_values]
    from mpmath import mp, mpf
    probe = one + np.ldexp(one, -63)
    sign, man, exp2 = _struct_decompose(probe)
    from mpmath.libmp import from_man_exp
    with mp.workprec(200):
        truth_mpf = mpf(from_man_exp(-man if sign else man,
                                     exp2, 256, "n"))
        legacy_diff = mpf(float(probe)) - truth_mpf
    legacy = {"label": "probe 1+2^-63 via mpf(float(x))",
              "mpf_diff": mp.nstr(legacy_diff, 30),
              "exact_zero": bool(legacy_diff == 0)}
    return {"components": components, "probes": probes,
            "legacy_contrast": legacy}


def _anchor_common():
    """Anchor inputs (specification section 1.3): the stored
    state of case B2-1e-09@I-S (whose beta IS the anchor's
    representative 1e-9), mu replaced by 0 in the right-hand
    sides, delta(0) = z(0) = 0, one period, 9 samples, setting
    M1."""
    dec, case_dec, inp = _child_canonical("B2-1e-09@I-S")
    doc_f = _f64_doc()
    case_f = _case_f64(doc_f, "B2-1e-09@I-S")
    ts = _sample_times_f64(case_f)
    import g03diff_gd2b_bii_rhs as bii
    s_dr = bii.decimal_to_longdouble(case_dec["S_delta_r"])
    s_du = bii.decimal_to_longdouble(case_dec["S_delta_u"])
    scale_a = bii.decimal_to_longdouble(dec["orbit"]["a"])
    scale_su = bii.decimal_to_longdouble(dec["orbit"]["S_u"])
    return dec, case_dec, inp, doc_f, case_f, ts, s_dr, s_du, \
        scale_a, scale_su


def _unit_anchor_a1(args):
    import g03diff_gd2b_bii_rhs as bii
    import g03diff_gd2b_core as core
    import g03diff_gd2b_gate as gate
    import g03diff_gd2b_r5 as r5
    import g03diff_gd2b_run as run
    (dec, case_dec, inp, doc_f, case_f, ts, s_dr, s_du,
     scale_a, scale_su) = _anchor_common()
    r0, u0, a_p = inp["r0"], inp["u0"], inp["a_p"]
    mu0 = np.longdouble(0)
    z0 = _z0_ld(inp)
    dev = {}
    total_s = 0.0
    for name, factory in (("rhs1", bii.make_rhs1_ld),
                          ("rhs2", bii.make_rhs2_ld)):
        rec = _canonical_record(factory(mu0, a_p), "ld",
                                r5.coef_canon_ld(), z0, case_f,
                                doc_f, "M", ts=ts)
        samples = {t: _vec_ld_of(row) for t, row
                   in zip(ts, rec["samples_full"])}
        dev[name] = _anchor_deviations(samples, ts, r0, u0, a_p,
                                       s_dr, s_du, scale_a,
                                       scale_su)
        total_s += rec["wall_s"]
    # RHS-5: the perturbed single arm (6-dim), embedded with
    # the closed-form base so only its delta groups are read
    rtol6, atol6 = core.rtol_atol_6(doc_f, "M")
    stepper = r5.CanonicalStepper(bii.make_rhs5_ld(mu0, a_p),
                                  [np.arange(6)], rtol6, atol6,
                                  r5.coef_canon_ld(), "ld")
    grid = gate.augmented_grid(ts, float(ts[-1]), MAX_STEP_DAY)
    t_start = time.monotonic()
    out = stepper.integrate(0.0, np.concatenate([r0, u0]),
                            float(ts[-1]), mode="block",
                            sample_times=grid,
                            h_min=float(doc_f["orbit"]["T"])
                            * doc_f["common"]["h_min_factor"])
    total_s += time.monotonic() - t_start
    samples5 = {}
    for t in ts:
        arm = out["samples"][float(t)]
        tf = float(t)
        emb = np.empty(12, dtype=np.longdouble)
        emb[0:6] = arm
        emb[6:9] = arm[0:3] - (r0 + u0 * tf)
        emb[9:12] = arm[3:6] - u0
        samples5[t] = emb
    dev["rhs5"] = _anchor_deviations(samples5, ts, r0, u0, a_p,
                                     s_dr, s_du, scale_a, scale_su)
    return {"deviations": dev, "seconds": total_s,
            "ap_anchor": _vec_ld_str(a_p)}


def _unit_anchor_a2(args):
    from mpmath import mp, mpf
    import g03diff_gd2b_bii_rhs as bii
    import g03diff_gd2b_r5 as r5
    (dec, case_dec, inp, doc_f, case_f, ts, s_dr, s_du,
     scale_a, scale_su) = _anchor_common()
    r0, u0, a_p = inp["r0"], inp["u0"], inp["a_p"]
    mp.dps = DPS_A2
    ap_m = bii.vec_longdouble_to_mpf(a_p)
    z0_m = bii.vec_longdouble_to_mpf(_z0_ld(inp))
    dev = {}
    total_s = 0.0
    for name, factory in (("rhs3", bii.make_rhs1_mp),
                          ("rhs4", bii.make_rhs2_mp)):
        rec = _canonical_record(factory(mpf(0), ap_m), "mp",
                                r5.coef_canon_mp(), z0_m, case_f,
                                doc_f, "M", ts=ts)
        samples = {t: np.array([_ld_of(s) for s in row],
                               dtype=np.longdouble)
                   for t, row in zip(ts, rec["samples_full"])}
        dev[name] = _anchor_deviations(samples, ts, r0, u0, a_p,
                                       s_dr, s_du, scale_a,
                                       scale_su)
        total_s += rec["wall_s"]
    return {"deviations": dev, "seconds": total_s}


def _unit_kepler_anchor(args):
    """The section 2 base-arm Kepler anchor (EVP-470 R3-B):
    RHS-1 / RHS-2 for the representative case B2-1e-09@I-S
    at the case's ACTUAL mu (delta(0) = 0, one period, the
    9-point sample grid, setting M1), with the base arm's
    samples compared against the analytic Kepler reference
    (g03diff_gd2b_ref.kepler_reference at dps 80, the
    gate-line construction). The base arm is autonomous (its
    right-hand side depends only on its own state), so the
    first six components of the 12-dim integration ARE the
    base arm. Returns per-route base-group deviation maxima,
    normalised by (a, S_u) -- position / velocity separated,
    RMS over components, max over samples, on the float64
    sample renderings (the judgment basis of the canonical
    record form)."""
    import g03diff_gd2b_bii_rhs as bii
    import g03diff_gd2b_r5 as r5
    import g03diff_gd2b_ref as ref
    dec, case_dec, inp = _child_canonical("B2-1e-09@I-S")
    doc_f = _f64_doc()
    case_f = _case_f64(doc_f, "B2-1e-09@I-S")
    ts = _sample_times_f64(case_f)
    r0, u0, mu, a_p = inp["r0"], inp["u0"], inp["mu"], \
        inp["a_p"]
    zero3 = np.zeros(3)
    base_k, _delta_k = ref.kepler_reference(
        np.asarray(r0, dtype=float),
        np.asarray(u0, dtype=float), zero3, zero3, float(mu),
        ts, DPS_REF_MAIN)
    scale_a = float(bii.decimal_to_longdouble(dec["orbit"]["a"]))
    scale_su = float(
        bii.decimal_to_longdouble(dec["orbit"]["S_u"]))
    dev = {}
    total_s = 0.0
    z0 = _z0_ld(inp)
    for name, factory in (("rhs1", bii.make_rhs1_ld),
                          ("rhs2", bii.make_rhs2_ld)):
        rec = _canonical_record(factory(mu, a_p), "ld",
                                r5.coef_canon_ld(), z0, case_f,
                                doc_f, "M", ts=ts)
        total_s += rec["wall_s"]
        samples = np.asarray(rec["samples"], dtype=float)
        dr = np.sqrt(np.mean(
            ((samples[:, 0:3] - base_k[:, 0:3]) / scale_a) ** 2,
            axis=1))
        du = np.sqrt(np.mean(
            ((samples[:, 3:6] - base_k[:, 3:6]) / scale_su) ** 2,
            axis=1))
        dev[name] = {"base_r": float(np.max(dr)),
                     "base_u": float(np.max(du))}
    return {"deviations": dev, "seconds": total_s}


def _unit_a1(args):
    """A1: CanonicalStepper in longdouble with the dedicated
    forced routes (RHS-1 / RHS-2). args: case_id, setting
    (default 'M'), mode (default 'block'), routes -- exactly
    ONE route per execution unit (EVP-440 R4: the single-run
    limit applies per precision route, so the parent runs
    RHS-1 and RHS-2 as separate units)."""
    import g03diff_gd2b_bii_rhs as bii
    import g03diff_gd2b_r5 as r5
    case_id = args["case_id"]
    setting = args.get("setting", "M")
    mode = args.get("mode", "block")
    routes = args.get("routes", [1])
    if len(routes) != 1:
        raise ValueError("a1 unit: exactly one route per "
                         "execution unit (EVP-440 R4)")
    _dec, _case_dec, inp = _child_canonical(case_id)
    doc_f = _f64_doc()
    case_f = _case_f64(doc_f, case_id)
    z0 = _z0_ld(inp)
    out = {}
    for route in routes:
        factory = bii.make_rhs1_ld if route == 1 \
            else bii.make_rhs2_ld
        rec = _canonical_record(factory(inp["mu"], inp["a_p"]),
                                "ld", r5.coef_canon_ld(), z0,
                                case_f, doc_f, setting, mode=mode)
        rec["arithmetic"] = "longdouble"
        out["route%d" % route] = rec
    return out


def _unit_a2(args):
    """A2 control: CanonicalStepper in mpf at dps 50 with the
    dedicated forced routes (RHS-3 / RHS-4); the initial state,
    mu and a_p are the section 1.7 exact conversions of A1's
    longdouble inputs. Exactly ONE route per execution unit
    (EVP-440 R4, as for A1)."""
    from mpmath import mp
    import g03diff_gd2b_bii_rhs as bii
    import g03diff_gd2b_r5 as r5
    case_id = args["case_id"]
    setting = args.get("setting", "M")
    routes = args.get("routes", [1])
    if len(routes) != 1:
        raise ValueError("a2 unit: exactly one route per "
                         "execution unit (EVP-440 R4)")
    _dec, _case_dec, inp = _child_canonical(case_id)
    doc_f = _f64_doc()
    case_f = _case_f64(doc_f, case_id)
    mp.dps = DPS_A2
    mu_m = bii.longdouble_to_mpf_exact(inp["mu"])
    ap_m = bii.vec_longdouble_to_mpf(inp["a_p"])
    z0_m = bii.vec_longdouble_to_mpf(_z0_ld(inp))
    out = {}
    for route in routes:
        factory = bii.make_rhs1_mp if route == 1 \
            else bii.make_rhs2_mp
        rec = _canonical_record(factory(mu_m, ap_m), "mp",
                                r5.coef_canon_mp(), z0_m,
                                case_f, doc_f, setting)
        rec["arithmetic"] = "mpf, dps=%d" % DPS_A2
        out["route%d" % route] = rec
    return out


def _unit_ref3(args):
    """Reference (3) for one case at one (dps, tol_exp) setting:
    ONE Taylor integration over all sample times, inputs exactly
    converted from A1's longdouble values (section 1.7). The
    difference is formed in mpf before any rendering."""
    from mpmath import mp
    import g03diff_gd2b_bii_rhs as bii
    case_id = args["case_id"]
    dps = int(args["dps"])
    tol_exp = int(args["tol_exp"])
    cap = args.get("cost_cap_s")
    # EVP-440 R1 ordering: this unit's working precision is
    # established BEFORE the reference entry converts its
    # inputs (previously mp.dps was set only after the
    # integration returned).
    mp.dps = dps
    _dec, _case_dec, inp = _child_canonical(case_id)
    doc_f = _f64_doc()
    case_f = _case_f64(doc_f, case_id)
    ts = _sample_times_f64(case_f)
    zero = np.zeros(3, dtype=np.longdouble)
    out, sec = bii.integrate_ref3_exact(
        inp["r0"], inp["u0"], zero, zero, inp["mu"], inp["a_p"],
        ts, dps, tol_exp, cost_cap_s=cap)
    samples = []
    for b6, p6 in out:
        samples.append({
            "base": [_mp_str(v, dps + 10) for v in b6],
            "delta": [_mp_str(p6[i] - b6[i], dps + 10)
                      for i in range(6)]})
    return {"samples": samples, "seconds": sec,
            "dps": dps, "tol_exp": tol_exp}


def _unit_refvar(args):
    """Variational reference for one case at one (dps, tol_exp)
    setting: ONE Taylor series integration of z'' = A(r) z +
    a_p with z(0) = 0 (the linear response to the forcing
    alone; delta(0) = 0 for every B-ii case)."""
    from mpmath import mp
    import g03diff_gd2b_bii_rhs as bii
    case_id = args["case_id"]
    dps = int(args["dps"])
    tol_exp = int(args["tol_exp"])
    cap = args.get("cost_cap_s")
    # EVP-440 R1 ordering, as in _unit_ref3.
    mp.dps = dps
    _dec, _case_dec, inp = _child_canonical(case_id)
    doc_f = _f64_doc()
    case_f = _case_f64(doc_f, case_id)
    ts = _sample_times_f64(case_f)
    z0 = np.zeros(6, dtype=np.longdouble)
    out, sec = bii.integrate_variational_exact(
        inp["r0"], inp["u0"], z0, inp["mu"], inp["a_p"], ts, dps,
        tol_exp, cost_cap_s=cap)
    samples = []
    for b6, z6 in out:
        samples.append({
            "base": [_mp_str(v, dps + 10) for v in b6],
            "z": [_mp_str(v, dps + 10) for v in z6]})
    return {"samples": samples, "seconds": sec,
            "dps": dps, "tol_exp": tol_exp}


def _unit_local_trial(args):
    """The numerical side of the local verification (section
    3.3): CanonicalStepper trial steps from the states actually
    handed to the stepper at the local sample points, over the
    h ladder of the case table plus the controller's first
    accepted step. Mirrors the trial side of
    r5.local_checks_native."""
    import g03diff_gd2b_bii_rhs as bii
    import g03diff_gd2b_core as core
    import g03diff_gd2b_r5 as r5
    import g03diff_gd2b_run as run
    case_id = args["case_id"]
    route = int(args["route"])
    _dec, _case_dec, inp = _child_canonical(case_id)
    doc_f = _f64_doc()
    case_f = _case_f64(doc_f, case_id)
    rtol, atol = core.rtol_atol_12(case_f, doc_f, "M")
    factory = bii.make_rhs1_ld if route == 1 else bii.make_rhs2_ld
    stepper = r5.CanonicalStepper(factory(inp["mu"], inp["a_p"]),
                                  run.BLOCKS12, rtol, atol,
                                  r5.coef_canon_ld(), "ld")
    period = float(doc_f["orbit"]["T"])
    ladder = [period / dv
              for dv in doc_f["common"]["local_h_ladder_divisors"]]
    entries = []
    for isample, st in enumerate(args["states"]):
        tk = float(st["t"])
        z0 = _vec_ld_of(st["z"])
        f0 = stepper.fun(tk, z0)
        h_c, _res, _n = stepper.first_accepted(tk, z0,
                                               mode="block")
        for h in list(ladder) + [h_c]:
            res = stepper.trial(tk, z0, f0, h)
            entries.append({
                "t": tk, "h": float(h),
                "sample_index": isample,
                "is_h_ctrl": bool(h == h_c),
                "E": [float(x) for x in res["E"]],
                "E_link": float(res["E_link"]),
                "y_new": _vec_ld_str(res["y_new"]),
                "scale": _vec_ld_str(res["scale"])})
    return {"entries": entries}


def _unit_local_exact(args):
    """The multiprecision side of the local verification: one
    Taylor propagation over exactly the trial interval, from
    the exactly converted start state (sections 1.4 / 1.7
    item 3), at the strictest reference check setting."""
    import g03diff_gd2b_bii_rhs as bii
    _dec, _case_dec, inp = _child_canonical(args["case_id"])
    z = _vec_ld_of(args["z_start"])
    h = np.longdouble(args["h"])
    vals = bii.local_exact_exact(z, h, inp["mu"], inp["a_p"],
                                 DPS_REF_CHECK, TOL_REF_CHECK,
                                 cost_cap_s=args.get("cost_cap_s"))
    return {"exact": [_mp_str(v, DPS_REF_CHECK + 10)
                      for v in vals],
            "dps": DPS_REF_CHECK, "tol_exp": TOL_REF_CHECK}


def _unit_restoration(args):
    """Restoration check (section 4.1 item 3) for one
    representative case: the direct perturbed arm by RHS-5 /
    A1 against the restored absolute state of method (1)'s A1
    samples, compared on float64 renderings (the restoration
    forms r + delta_r in float64; the rounding at formation is
    part of the record, section 4.1 item 3)."""
    import g03diff_gd2b_bii_rhs as bii
    import g03diff_gd2b_core as core
    import g03diff_gd2b_gate as gate
    import g03diff_gd2b_r5 as r5
    import g03diff_gd2b_run as run
    case_id = args["case_id"]
    _dec, _case_dec, inp = _child_canonical(case_id)
    doc_f = _f64_doc()
    case_f = _case_f64(doc_f, case_id)
    ts = _sample_times_f64(case_f)
    rtol6, atol6 = core.rtol_atol_6(doc_f, "M")
    stepper = r5.CanonicalStepper(
        bii.make_rhs5_ld(inp["mu"], inp["a_p"]), [np.arange(6)],
        rtol6, atol6, r5.coef_canon_ld(), "ld")
    grid = gate.augmented_grid(ts, float(ts[-1]), MAX_STEP_DAY)
    t_start = time.monotonic()
    out = stepper.integrate(0.0, np.concatenate([inp["r0"],
                                                 inp["u0"]]),
                            float(ts[-1]), mode="block",
                            sample_times=grid,
                            h_min=float(doc_f["orbit"]["T"])
                            * doc_f["common"]["h_min_factor"])
    wall = time.monotonic() - t_start
    rows = [out["samples"][float(t)] for t in ts]
    direct = np.asarray(r5.samples_to_f64(rows, "ld"), dtype=float)
    m1 = np.asarray(args["m1_samples"], dtype=float)
    restored = m1[:, 0:6] + m1[:, 6:12]
    diff = restored - direct
    a_scale, su_scale = run.SCALES_BASE[0], run.SCALES_BASE[1]
    err_r = np.sqrt(np.mean((diff[:, 0:3] / a_scale) ** 2, axis=1))
    err_u = np.sqrt(np.mean((diff[:, 3:6] / su_scale) ** 2, axis=1))
    bound = float(doc_f["common"]
                  ["restoration_bound_main_setting"])
    return {"status": out["status"],
            "stop_reason": out["stop_reason"], "wall_s": wall,
            "wall_clock": "time.monotonic (CLOCK_MONOTONIC)",
            "n_accept": out["n_accept"],
            "n_reject": out["n_reject"], "n_rhs": out["n_rhs"],
            "e_r_max": float(err_r.max()),
            "e_u_max": float(err_u.max()), "bound": bound,
            "pass": bool(out["status"] == "ok"
                         and err_r.max() <= bound
                         and err_u.max() <= bound),
            "note": "direct arm RHS-5/A1 (canonical coefficients,"
                    " longdouble); restored state formed in "
                    "float64 (r + delta_r), whose formation "
                    "rounding is included, per section 4.1 "
                    "item 3"}


def _unit_two_arm(args):
    """The current two-arm contrast (section 3.4): each arm by
    SciPy's native DOP853 with linked RMS control at the given
    setting's absolute-state tolerances (a parameterised mirror
    of g03diff_gd2b_run.exec_two_arm, which fixes setting 'M';
    the parameterisation is needed for BIi-L's setting-change
    spread)."""
    from scipy.integrate import solve_ivp
    import g03diff_gd2b_core as core
    import g03diff_gd2b_run as run
    case_id = args["case_id"]
    setting = args.get("setting", "M")
    doc_f = _f64_doc()
    case_f = _case_f64(doc_f, case_id)
    dr0, du0, a_p = core.initial_delta(case_f, doc_f)
    st = doc_f["settings"][setting]
    atol6 = np.empty(6)
    atol6[0:3] = 0.01 * st["rtol_0"] * run.SCALES_BASE[0]
    atol6[3:6] = 0.01 * st["rtol_0"] * run.SCALES_BASE[1]
    ts = np.array(_sample_times_f64(case_f))
    rhs_b = core.make_rhs_arm(run.MU, None)
    rhs_p = core.make_rhs_arm(run.MU, a_p)
    t_start = time.monotonic()
    sol_b = solve_ivp(rhs_b, (0.0, float(ts[-1])),
                      np.concatenate([run.R0, run.U0]),
                      method="DOP853", rtol=st["rtol_0"],
                      atol=atol6, t_eval=ts)
    sol_p = solve_ivp(rhs_p, (0.0, float(ts[-1])),
                      np.concatenate([run.R0 + dr0, run.U0 + du0]),
                      method="DOP853", rtol=st["rtol_0"],
                      atol=atol6, t_eval=ts)
    wall = time.monotonic() - t_start
    base = sol_b.y.T
    delta = sol_p.y.T - sol_b.y.T
    return {"wall_s": wall,
            "wall_clock": "time.monotonic (CLOCK_MONOTONIC)",
            "success": bool(sol_b.success and sol_p.success),
            "nfev_base": int(sol_b.nfev),
            "nfev_pert": int(sol_p.nfev),
            "base": base.tolist(), "delta": delta.tolist(),
            "setting": setting,
            "note": "native DOP853 contrast, linked RMS control,"
                    " absolute-state tolerances of setting "
                    + setting}


def _unit_investigate(args):
    """Investigation of an R_b > 10 local entry, following the
    frozen r5.investigate_rb_native procedure."""
    import g03diff_gd2b_bii_rhs as bii
    import g03diff_gd2b_core as core
    import g03diff_gd2b_r5 as r5
    import g03diff_gd2b_run as run
    case_id = args["case_id"]
    route = int(args["route"])
    _dec, _case_dec, inp = _child_canonical(case_id)
    doc_f = _f64_doc()
    case_f = _case_f64(doc_f, case_id)
    rtol, atol = core.rtol_atol_12(case_f, doc_f, "M")
    factory = bii.make_rhs1_ld if route == 1 else bii.make_rhs2_ld
    stepper = r5.CanonicalStepper(factory(inp["mu"], inp["a_p"]),
                                  run.BLOCKS12, rtol, atol,
                                  r5.coef_canon_ld(), "ld")
    z0 = _vec_ld_of(args["z_start"])
    iv = r5.investigate_rb_native(stepper, float(args["t"]), z0,
                                  float(args["h"]),
                                  run.BLOCKS12[int(args["block"])],
                                  "ld")
    return {"investigation": iv}


_CHILD_UNITS = {
    "convtest": _unit_convtest,
    "anchor_a1": _unit_anchor_a1,
    "anchor_a2": _unit_anchor_a2,
    "kepler_anchor": _unit_kepler_anchor,
    "a1": _unit_a1,
    "a2": _unit_a2,
    "ref3": _unit_ref3,
    "refvar": _unit_refvar,
    "local_trial": _unit_local_trial,
    "local_exact": _unit_local_exact,
    "restoration": _unit_restoration,
    "two_arm": _unit_two_arm,
    "investigate": _unit_investigate,
}


def _child_main(argv):
    """Child entry: argv = [_child, kind, args_path, out_path].
    Sets PR_SET_PDEATHSIG first, verifies the parent PID, runs
    exactly one unit, writes the result atomically, exits. This
    code path creates no process."""
    _set_pdeathsig()
    kind, args_path, out_path = argv[1], argv[2], argv[3]
    with open(args_path, encoding="utf-8") as fh:
        args = json.load(fh)
    if os.getppid() != int(args["expected_parent_pid"]):
        return 4
    meta = {"pid": os.getpid(), "pgid": os.getpgid(0),
            "ppid": os.getppid(), "kind": kind,
            "pdeathsig": "PR_SET_PDEATHSIG=SIGKILL set"}
    try:
        payload = _CHILD_UNITS[kind](args)
        result = {"ok": True, "meta": meta, "payload": payload}
        code = 0
    except Exception as exc:  # noqa: BLE001 - recorded, not hidden
        result = {"ok": False, "meta": meta,
                  "error": "%s: %s" % (type(exc).__name__, exc)}
        code = 3
    tmp = out_path + ".tmp"
    with open(tmp, "wb") as fh:
        fh.write(canonical_bytes(result))
    os.replace(tmp, out_path)
    return code


# ----------------------------------------------------------------------
# PARENT SIDE: process management (specification section 5.3).
# The parent is single-threaded: children are spawned from this
# main thread, which exists until every child is reaped (the
# EVP-438 alternative condition). subprocess is imported ONLY
# inside _start_child.
# ----------------------------------------------------------------------

AUTH_SCOPE = ("B-ii formal time integration (BIi-S, BIi-M, "
              "BIi-L) under G03_DIFF_BII_FORMAL_SPEC_v6 + "
              "G03_DIFF_BII_FORMAL_SPEC_v6_ADDENDUM_EVP477 "
              "(limited addendum, EVP/1-20261211-477)")


class UnitFail(Exception):
    """A unit failed. EVP-470 R4-B: 'kind' distinguishes a
    deadline exceedance ('deadline_exceeded') from an ordinary
    computation failure ('unit_failure'); the watch record
    carries the same identification as 'failure_kind'."""

    def __init__(self, message, watch=None, kind=None):
        super().__init__(message)
        self.watch = watch
        self.kind = kind


_unit_counter = [0]


def _start_child(kind, args_path, out_path, log_path):
    import subprocess
    log = open(log_path, "wb")
    return subprocess.Popen(
        [sys.executable, SELF_PATH, "_child", kind, args_path,
         out_path],
        start_new_session=True, stdout=log, stderr=log)


def _run_unit(kind, args, cap_s, stage_deadline, res=None,
              stage=None, prec=None):
    """Run one execution unit in its own child process (new
    session, PGID == child PID) under the section 5.3 watchdog.

    Returns (payload, watch). Raises UnitFail (with the watch
    record attached) on unit failure or deadline stop, and
    StopUnconfirmed (also with the watch attached, EVP-440 R2)
    when termination cannot be confirmed inside the window.
    Termination is confirmed only when BOTH of guarantee G2's
    requirements hold: the leader process has been reaped AND
    no live member of its process group remains; a leader exit
    with surviving group members starts (or continues) the
    stop procedure instead of confirming. An observation
    failure (group state unknown) never counts as extinction
    (EVP-444 R2-C).

    EVP-444 R4-B: the effective deadline is held as an
    ABSOLUTE instant on the monotonic clock,
    D_effective = min(D_unit, D_reference, D_stage) -- the
    unit cap and, for reference units, the reference cap are
    both carried by cap_s (the caller passes the applicable
    cap), and the stage deadline arrives as an absolute
    monotonic instant -- never as a carried-over remainder.
    The stop-confirmation window runs until the effective
    deadline itself (section 5.3 item 4: SIGTERM by
    deadline - 120 s, SIGKILL by deadline - 60 s, confirmation
    window until the deadline), NOT 60 s after SIGKILL.

    The running PGID is recorded before the unit proceeds:
    into the stage record when (res, stage) are given, or into
    the pre-start record when prec = (results, record) is
    given (EVP-444 R2-B: pre-start units are managed exactly
    like stage units). The leader's /proc start time is
    recorded with it, so a later recovery can tell the
    recorded group from a recycled PGID (R2-C)."""
    import signal
    t0 = time.monotonic()
    eff_deadline = min(t0 + float(cap_s), float(stage_deadline))
    deadline_s = eff_deadline - t0
    # EVP-470 R4-B: which bound produced the effective
    # deadline is recorded with the watch, so a deadline
    # exceedance is identified (and a stage-cap exceedance is
    # distinguished from a unit-cap one) at the stage command.
    deadline_source = "stage" \
        if float(stage_deadline) <= t0 + float(cap_s) else "unit"
    if deadline_s <= DELTA_MARGIN_S + TERM_GRACE_S:
        raise StageFail(
            "time budget exhausted before unit " + kind,
            kind="stage_deadline" if deadline_source == "stage"
            else "unit_deadline")
    _unit_counter[0] += 1
    tag = "%s_%04d" % (kind, _unit_counter[0])
    args_path = os.path.join(HERE, "_bii_unit_%s_args.json" % tag)
    out_path = os.path.join(HERE, "_bii_unit_%s_out.json" % tag)
    log_path = os.path.join(HERE, "_bii_unit_%s_log.txt" % tag)
    full_args = dict(args)
    full_args["expected_parent_pid"] = os.getpid()
    save_json_atomic(args_path, full_args)
    proc = _start_child(kind, args_path, out_path, log_path)
    pgid = proc.pid
    leader_start = _proc_start_time(pgid)
    if res is not None and stage is not None:
        res["stages"][stage]["current_unit_pgid"] = pgid
        res["stages"][stage]["current_unit_start_time"] = \
            leader_start
        save_json_atomic(RESULTS_PATH, res)
    if prec is not None:
        root, record = prec
        record["current_unit_pgid"] = pgid
        record["current_unit_start_time"] = leader_start
        save_json_atomic(RESULTS_PATH, root)
    watch = {"kind": kind, "pgid": pgid, "started_at": _now_iso(),
             "deadline_s": deadline_s, "cap_s": float(cap_s),
             "deadline_source": deadline_source,
             "leader_start_time": leader_start}
    term_at = eff_deadline - DELTA_MARGIN_S
    t_request = None
    t_kill = None
    rc = None
    last_members = None
    # EVP-473 (F472-5): set exactly once, at the extinction
    # observation in the poll loop; that single value is the
    # confirmation instant for the deadline judgement and
    # for every recorded t_confirmed_s alike.
    t_confirmed = None
    while True:
        rc = proc.poll()
        if rc is not None:
            members = _group_live_members(pgid)
            if members == []:
                # EVP-472 R4-B (F472-5): the stop confirmation
                # has THREE states, distinguished by whether
                # the extinction was confirmed INSIDE the
                # window (the effective deadline). If the stop
                # procedure was running and the group's
                # extinction is first observed only AFTER the
                # window closed, the unit is STOP_UNCONFIRMED
                # -- resolved, because the group is now
                # confirmed gone, but the unit remains
                # incomplete and its re-execution requires a
                # new run_id (section 5.3 item 6). The
                # within-window outcome is kept in its own
                # field and the actual confirmation time is
                # preserved, not discarded. (A leader exit
                # first observed after the deadline WITHOUT
                # any stop procedure is the separate
                # deadline-exceeded-at-confirmation case of
                # EVP-470 R4-B below, and is unchanged.)
                # EVP-473 (F472-5): the confirmation instant
                # is acquired ONCE -- t_confirmed, here -- and
                # that same value is used for the deadline
                # judgement below and for the recorded
                # t_confirmed_s (here and in the post-loop
                # record). The previous form judged the
                # boundary with one acquisition, recorded a
                # second in this branch, and acquired a third
                # after the loop; a boundary crossing between
                # the acquisitions left a path where the stop
                # procedure had been triggered and the record
                # showed the confirmation outside the window
                # (termination_confirmed_within_window False,
                # state confirmed_after_window), yet the unit
                # took the ordinary UnitFail path instead of
                # the STOP_UNCONFIRMED resolution below.
                t_confirmed = time.monotonic()
                if t_request is not None \
                        and t_confirmed > eff_deadline:
                    watch.update({
                        "t_request_s": t_request - t0,
                        "t_kill_s": (t_kill - t0)
                        if t_kill is not None else None,
                        "t_confirmed_s": t_confirmed - t0,
                        "exit_code": rc,
                        "stop_triggered": True,
                        "termination_confirmed": True,
                        "termination_confirmed_within_window":
                            False,
                        "termination_confirmation_state":
                            "stop_unconfirmed_resolved",
                        "deadline_exceeded": True,
                        "failure_kind": "stop_unconfirmed"})
                    raise StopUnconfirmed(
                        "unit %s (pgid %d): the process "
                        "group's extinction was confirmed "
                        "only after the stop-confirmation "
                        "window closed; STOP_UNCONFIRMED "
                        "(resolved: the group is now "
                        "confirmed gone; the unit remains "
                        "incomplete and re-execution requires "
                        "a new run_id)"
                        % (kind, pgid), watch=watch)
                break
            # G2: the leader is reaped but process-group
            # members survive (or the group state could not
            # be observed) -- termination is NOT confirmed.
            # The stop procedure starts now (or continues).
            if members is not None:
                last_members = members
                watch["group_members_alive"] = members
            if t_request is None:
                term_at = min(term_at, time.monotonic())
        now = time.monotonic()
        if t_request is None and now >= term_at:
            try:
                os.killpg(pgid, signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                pass
            t_request = now
        elif t_request is not None and t_kill is None \
                and now >= t_request + TERM_GRACE_S:
            try:
                os.killpg(pgid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
            t_kill = now
        elif t_kill is not None and now >= eff_deadline:
            # the stop-confirmation window is the effective
            # deadline itself (R4-B); the last observed group
            # state is preserved as the stop evidence (R2-C)
            observed = _group_live_members(pgid)
            if observed is not None:
                last_members = observed
            watch.update({
                "t_request_s": t_request - t0,
                "t_kill_s": t_kill - t0, "t_confirmed_s": None,
                "exit_code": None, "stop_triggered": True,
                "termination_confirmed": False,
                # EVP-472 R4-B (F472-5): third state -- the
                # termination is still unconfirmed; later units
                # are not started and the stage stays
                # STOP_UNCONFIRMED.
                "termination_confirmed_within_window": False,
                "termination_confirmation_state":
                    "stop_unconfirmed",
                "deadline_exceeded": True,
                "failure_kind": "stop_unconfirmed",
                "last_observed_group_state": {
                    "members": last_members,
                    "observed_at": _now_iso()}})
            raise StopUnconfirmed(
                "unit %s (pgid %d): termination not confirmed "
                "inside the window; STOP_UNCONFIRMED"
                % (kind, pgid), watch=watch)
        time.sleep(POLL_INTERVAL_S)
    if t_confirmed is None:
        # Unreachable in the current loop structure -- the
        # loop leaves only through the extinction branch
        # above, which sets t_confirmed, or by raising. The
        # guard keeps a hypothetical future exit path from
        # recording an unset instant; it is never a second
        # acquisition on the extinction path (EVP-473,
        # F472-5).
        t_confirmed = time.monotonic()
    watch.update({
        "t_request_s": (t_request - t0) if t_request else None,
        "t_kill_s": (t_kill - t0) if t_kill else None,
        "t_confirmed_s": t_confirmed - t0,
        "exit_code": rc,
        "stop_triggered": t_request is not None,
        "termination_confirmed": True,
        # EVP-472 R4-B (F472-5): first state -- the extinction
        # was confirmed inside the window. (Reaching this
        # point with t_confirmed past the deadline and no stop
        # procedure is the EVP-470 R4-B late-observation case:
        # the confirmation instant itself is past the window,
        # so the within-window field records that honestly
        # while the deadline_exceeded judgement below governs.)
        "termination_confirmed_within_window":
            bool(t_confirmed <= eff_deadline),
        "termination_confirmation_state":
            "confirmed_within_window"
            if t_confirmed <= eff_deadline
            else "confirmed_after_window"})
    # EVP-470 R4-B: the effective deadline is ALSO checked at
    # termination confirmation. A unit whose exit is first
    # observed after the effective deadline (the poll loop can
    # break out on the leader's exit before the stop trigger
    # is evaluated) is a deadline exceedance, never a normal
    # completion; it is identified as such, distinctly from an
    # ordinary computation failure.
    if t_request is not None or t_confirmed > eff_deadline:
        watch["deadline_exceeded"] = True
        watch["failure_kind"] = "deadline_exceeded"
        raise UnitFail(
            "unit %s exceeded its effective deadline "
            "(deadline_exceeded; source=%s; the stop procedure "
            "was %s)" % (kind, deadline_source,
                         "executed" if t_request is not None
                         else "not triggered before the exit "
                              "was observed"),
            watch, kind="deadline_exceeded")
    watch["deadline_exceeded"] = False
    payload = None
    error = None
    if os.path.exists(out_path):
        try:
            doc = load_json(out_path)
            if doc.get("ok"):
                payload = doc["payload"]
            else:
                error = doc.get("error")
        except Exception as exc:  # noqa: BLE001
            error = "unreadable unit output: %s" % exc
    if payload is None:
        watch["failure_kind"] = "unit_failure"
        if os.path.exists(log_path):
            with open(log_path, "rb") as fh:
                tail = fh.read()[-2000:]
            watch["log_tail"] = tail.decode("utf-8", "replace")
        raise UnitFail("unit %s failed (exit %s): %s"
                       % (kind, rc, error), watch,
                       kind="unit_failure")
    for p in (args_path, out_path, log_path):
        try:
            os.remove(p)
        except OSError:
            pass
    return payload, watch


def _u(res, stage, kind, args, cap_s, stage_deadline):
    """_run_unit with the watch appended to the stage record
    (also on failure, before the exception propagates)."""
    rec = res["stages"][stage]
    try:
        payload, watch = _run_unit(kind, args, cap_s,
                                   stage_deadline, res=res,
                                   stage=stage)
    except (UnitFail, StopUnconfirmed) as exc:
        if getattr(exc, "watch", None):
            rec.setdefault("units", []).append(exc.watch)
            save_json_atomic(RESULTS_PATH, res)
        raise
    rec.setdefault("units", []).append(watch)
    save_json_atomic(RESULTS_PATH, res)
    return payload


def _up(res, kind, args, cap_s, stage_deadline):
    """_run_unit with the watch appended to the PRE-START
    record (EVP-444 R2-B: pre-start units get the same
    running-PGID recording, stop confirmation and next-start
    recovery coverage as stage units). Returns
    (payload, watch); on failure the watch is persisted
    before the exception propagates."""
    record = res["prestart_record"]
    try:
        payload, watch = _run_unit(kind, args, cap_s,
                                   stage_deadline,
                                   prec=(res, record))
    except (UnitFail, StopUnconfirmed) as exc:
        if getattr(exc, "watch", None):
            record.setdefault("units", []).append(exc.watch)
            save_json_atomic(RESULTS_PATH, res)
        raise
    record.setdefault("units", []).append(watch)
    save_json_atomic(RESULTS_PATH, res)
    return payload, watch


# ----------------------------------------------------------------------
# stage gating (specification sections 2, 5, 8 item 4)
# ----------------------------------------------------------------------

def check_authorization(run_id, res=None):
    """The section 8 item 4 authorisation record: fails closed
    when absent or mismatched. authorized must be the JSON
    boolean true (strict), and verdict / scope /
    manifest_sha256 must match.

    EVP-444 R3-B: the final-authorisation VERDICT FILE itself
    is fixed and verified, completing the section 8 step (4)
    procedure. The authorisation JSON must name the verdict
    file (verdict_file, a path relative to this directory)
    and its SHA-256 (verdict_file_sha256); both are verified
    here, so the authorisation is bound to the exact verdict
    text, not only to its identifier string. The
    authorisation file's own SHA-256 is additionally pinned
    into the results document at the first stage start that
    verifies it (when res is given); a later change to the
    authorisation file under the same run_id is refused."""
    if not os.path.exists(AUTH_PATH):
        raise StageFail("authorisation record is absent (%s); "
                        "stage start fails closed"
                        % os.path.basename(AUTH_PATH))
    doc = load_json(AUTH_PATH)
    if not is_strict_true(doc.get("authorized")):
        raise StageFail("authorisation record: 'authorized' is "
                        "not strictly true")
    if not isinstance(doc.get("verdict"), str) \
            or not doc["verdict"]:
        raise StageFail("authorisation record: 'verdict' "
                        "missing")
    if doc.get("scope") != AUTH_SCOPE:
        raise StageFail("authorisation record: scope mismatch")
    if doc.get("manifest_sha256") != run_id:
        raise StageFail("authorisation record: manifest_sha256 "
                        "does not equal the pre-start manifest "
                        "SHA-256")
    verdict_file = doc.get("verdict_file")
    verdict_sha = doc.get("verdict_file_sha256")
    if not isinstance(verdict_file, str) or not verdict_file:
        raise StageFail("authorisation record: 'verdict_file' "
                        "missing; the verdict file itself must "
                        "be fixed (section 8 step (4))")
    if not isinstance(verdict_sha, str) or not verdict_sha:
        raise StageFail("authorisation record: "
                        "'verdict_file_sha256' missing")
    verdict_path = os.path.normpath(
        os.path.join(HERE, verdict_file))
    if not os.path.exists(verdict_path):
        raise StageFail("authorisation verdict file is absent: "
                        + verdict_file)
    if sha256_file(verdict_path) != verdict_sha:
        raise StageFail("authorisation verdict file hash "
                        "mismatch: the verdict file is not the "
                        "fixed text the authorisation names")
    auth_sha = sha256_file(AUTH_PATH)
    if res is not None:
        pinned = res.get("authorization")
        if pinned is not None \
                and pinned.get("file_sha256") != auth_sha:
            raise StageFail("authorisation file changed since "
                            "it was first verified under this "
                            "run_id; stage start fails closed")
        if pinned is None:
            res["authorization"] = {
                "file": os.path.basename(AUTH_PATH),
                "file_sha256": auth_sha,
                "verdict": doc["verdict"],
                "verdict_file": verdict_file,
                "verdict_file_sha256": verdict_sha,
                "pinned_at": _now_iso()}
            save_json_atomic(RESULTS_PATH, res)
    return doc


def _verify_provenance_sources(man):
    """Re-verify, at stage start, the two provenance source
    files fixed into the pre-start manifest (EVP-472 R3-B,
    F472-4): the stored-state file the initial state came
    from and the GM source file (specification section 1.6).
    The manifest provenance records (initial_state_source /
    gm_source, in the _source_file_record form) carry each
    file's repository-relative path and the SHA-256 fixed at
    pre-start; a record that is absent, a file that is
    missing, or a hash that no longer matches refuses the
    stage start -- a source changed or lost after pre-start
    must not silently flow into a stage. Returns None on
    success; raises StageFail otherwise."""
    prov = man.get("provenance")
    if not isinstance(prov, dict) or not prov:
        raise StageFail("provenance re-verification failed: "
                        "the pre-start manifest has no "
                        "provenance record (EVP-472 R3-B)")
    root = os.path.normpath(os.path.join(HERE, "..", "..",
                                         ".."))
    for key in ("initial_state_source", "gm_source"):
        rec = prov.get(key)
        if not isinstance(rec, dict) \
                or not rec.get("file") \
                or not rec.get("sha256"):
            raise StageFail(
                "provenance re-verification failed: the "
                "manifest provenance has no usable %s record "
                "(file / sha256) (EVP-472 R3-B)" % key)
        path = os.path.normpath(os.path.join(root,
                                             rec["file"]))
        if not os.path.exists(path):
            raise StageFail(
                "provenance source file missing at stage "
                "start: %s (%s); stage start refused "
                "(EVP-472 R3-B)" % (key, rec["file"]))
        if sha256_file(path) != rec["sha256"]:
            raise StageFail(
                "provenance source re-verification failed: "
                "%s (%s) no longer matches the SHA-256 fixed "
                "into the pre-start manifest; stage start "
                "refused (EVP-472 R3-B)" % (key, rec["file"]))


def require_stage(stage, res, man):
    """All stage-start verifications (gate2 precedent + section
    5/8 additions). Raises StageFail on the first failure."""
    problems = verify_fixed_hashes()
    if problems:
        raise StageFail("fixed-input verification failed: "
                        + "; ".join(problems))
    run_id = sha256_file(MANIFEST_PATH)
    if res.get("run_id") != run_id:
        raise StageFail("run_id binding broken: results run_id "
                        "!= SHA-256 of the pre-start manifest")
    prestart = man.get("prestart", {})
    if not is_strict_true(prestart.get("pass")):
        raise StageFail("pre-start did not pass")
    # EVP-444 R3-A: the environment re-verification reads the
    # MANIFEST's environment record (manifest["environment"],
    # where capture_environment's record is fixed at
    # pre-start) -- the previous form read a non-existent
    # prestart["environment"] key, so the comparison ran
    # against an empty dict and could never report a
    # difference. A missing or empty manifest environment
    # record is refused here and, independently, inside
    # environment_matches.
    env_saved = man.get("environment")
    if not isinstance(env_saved, dict) or not env_saved:
        raise StageFail("environment re-verification failed "
                        "(R10): the pre-start manifest has no "
                        "environment record")
    diffs = environment_matches(env_saved)
    if diffs:
        raise StageFail("environment re-verification failed "
                        "(R10): " + "; ".join(diffs))
    # EVP-440 R3: the runner's and the RHS's own current files
    # are re-verified against the pre-start manifest's
    # sources_under_audit at every stage start (previously only
    # the FIXED_HASHES inputs were re-checked here).
    src_saved = man.get("sources_under_audit", {})
    for p in SOURCE_PATHS:
        base = os.path.basename(p)
        if src_saved.get(base) != sha256_file(p):
            raise StageFail(
                "source re-verification failed: %s does not "
                "match the pre-start manifest record" % base)
    # EVP-472 R3-B (F472-4): the two provenance source files
    # fixed into the manifest at pre-start are re-verified
    # here too, so a change or loss after pre-start refuses
    # the stage start.
    _verify_provenance_sources(man)
    # EVP-440 R2: while next-start recovery is blocked (a
    # recorded process group could not be confirmed gone), no
    # stage may start.
    if res.get("recovery", {}).get("blocked"):
        raise StageFail("next-start recovery is blocked: a "
                        "recorded process group could not be "
                        "confirmed gone; no stage may start")
    # EVP-444 R2-C: a stage (or the pre-start) being run by a
    # live concurrent invocation is not available for start.
    if res.get("recovery", {}).get("active_stages"):
        raise StageFail("a concurrent invocation is running: "
                        + ", ".join(
                            res["recovery"]["active_stages"]))
    check_authorization(run_id, res)
    idx = STAGES.index(stage)
    if idx > 0:
        prev = res.get("stages", {}).get(STAGES[idx - 1])
        if not isinstance(prev, dict) \
                or not is_strict_true(prev.get("gate_pass")):
            raise StageFail("previous stage %s has no strictly-"
                            "true gate_pass" % STAGES[idx - 1])
    cur = res.get("stages", {}).get(stage)
    if isinstance(cur, dict) \
            and cur.get("status") == "STOP_UNCONFIRMED":
        # Section 5.3 item 6 / EVP-440 R2: a stage whose unit
        # termination could not be confirmed may not be
        # re-executed under the same run_id; a new pre-start
        # (new run_id) is required.
        raise StageFail("stage %s is STOP_UNCONFIRMED under "
                        "this run_id; re-execution requires a "
                        "new pre-start (new run_id)" % stage)
    if isinstance(cur, dict) \
            and cur.get("status") == "INCOMPLETE":
        # Specification section 6 / EVP-470 R4-B: a stage left
        # INCOMPLETE by reaching the stage cap may not be
        # re-executed under the same run_id either.
        raise StageFail("stage %s is INCOMPLETE under this "
                        "run_id (the stage cap was reached); "
                        "re-execution requires a new pre-start "
                        "(new run_id)" % stage)
    if isinstance(cur, dict) and cur.get("status") not in (
            "FAILED", "PARENT_LOST"):
        raise StageFail("stage %s already has status %s"
                        % (stage, cur.get("status")))
    return run_id


def _begin_stage(res, stage, run_id):
    """Atomic RUNNING record + invalidation of every later
    stage's record, persisted BEFORE any integration starts
    (R8)."""
    res["stages"][stage] = {
        "status": "RUNNING", "stage": stage, "run_id": run_id,
        "started_at": _now_iso(), "current_unit_pgid": None,
        "current_unit_start_time": None,
        "parent_pid": os.getpid(), "units": []}
    for later in STAGES[STAGES.index(stage) + 1:]:
        res["stages"][later] = None
    save_json_atomic(RESULTS_PATH, res)


def _fail_stage(res, stage, status, message, watch=None):
    rec = res["stages"][stage]
    rec["status"] = status
    rec["finished_at"] = _now_iso()
    rec["error"] = message
    if watch:
        rec.setdefault("units", []).append(watch)
    save_json_atomic(RESULTS_PATH, res)


# ----------------------------------------------------------------------
# parent-side record assembly helpers
# ----------------------------------------------------------------------

def _doc_f():
    return load_json(CASES_PATH)


def _case_f(doc, case_id):
    for c in doc["cases"]:
        if c["case_id"] == case_id:
            return c
    raise ValueError("unknown case " + case_id)


def _mp_arr(samples, key):
    """mpf strings -> float64 array (record processing only)."""
    from mpmath import mp
    old = mp.dps
    mp.dps = 120
    try:
        return np.array([[float(_mp_of(s)) for s in row[key]]
                         for row in samples], dtype=float)
    finally:
        mp.dps = old


def _mp_matrix(samples, key):
    """An mpf matrix from a reference unit's sample strings
    (EVP-470 R7-B), parsed at 200 digits so every digit of
    every setting's value survives: the strings carry the
    producing setting's full precision (80 or 120 digits).
    All arithmetic on these matrices is performed under
    mp.workdps(200) in the helpers below, so no subtraction
    on this path is ever rounded to float64."""
    from mpmath import mp, mpf
    with mp.workdps(200):
        return [[mpf(s) for s in row[key]] for row in samples]


def _mp_delta_self(rows_a, rows_b, s_r, s_u):
    """Setting self-difference of two evaluations of the same
    6-component response, IN MULTIPRECISION (EVP-470 R7-B):
    per sample, the group RMS of (a - b) / S over the
    position group (S = s_r) and the velocity group
    (S = s_u) -- the reference_selfcheck form -- maximised
    over samples and both groups. Returns the mpf maximum;
    the caller converts to float only for the report record,
    after the aggregation.

    EVP-472 R7-B (F472-6): the inputs are VALIDATED before
    any comparison. The previous form returned a self-
    difference of zero for an empty series (the maximum over
    no samples), silently dropped a NaN component (every
    comparison with NaN is False, so it never raised the
    maximum), and ignored surplus samples of the longer
    series through zip(). None of those is a measured zero:
    an empty or length-mismatched series, a row whose
    component count is not 6, a non-finite component, or a
    scale that is not finite and positive makes the
    self-difference NOT_ASSESSABLE, and ValueError stops the
    judgement path instead of letting it proceed on a
    fabricated zero."""
    from mpmath import mp, mpf
    with mp.workdps(200):
        for _name, _s in (("s_r", s_r), ("s_u", s_u)):
            if not mp.isfinite(_s) or not _s > 0:
                raise ValueError(
                    "_mp_delta_self: scale %s is not finite "
                    "and positive (%s); the self-difference "
                    "is NOT_ASSESSABLE, not zero (EVP-472 "
                    "R7-B)" % (_name, mp.nstr(_s, 5)))
        if not rows_a or not rows_b:
            raise ValueError(
                "_mp_delta_self: empty sample series; the "
                "self-difference is NOT_ASSESSABLE, not zero "
                "(EVP-472 R7-B)")
        if len(rows_a) != len(rows_b):
            raise ValueError(
                "_mp_delta_self: sample-count mismatch "
                "(%d != %d); the self-difference is "
                "NOT_ASSESSABLE, not zero (EVP-472 R7-B)"
                % (len(rows_a), len(rows_b)))
        for _rows in (rows_a, rows_b):
            for _row in _rows:
                if len(_row) != 6:
                    raise ValueError(
                        "_mp_delta_self: a sample row has "
                        "%d components, not 6; the "
                        "self-difference is NOT_ASSESSABLE, "
                        "not zero (EVP-472 R7-B)" % len(_row))
                for _v in _row:
                    if not mp.isfinite(_v):
                        raise ValueError(
                            "_mp_delta_self: a non-finite "
                            "component (%s) is present; the "
                            "self-difference is NOT_ASSESSABLE,"
                            " not zero (EVP-472 R7-B)"
                            % mp.nstr(_v, 5))
        worst = mpf(0)
        for ra, rb in zip(rows_a, rows_b):
            for idxs, s in ((range(0, 3), s_r),
                            (range(3, 6), s_u)):
                acc = sum(((ra[i] - rb[i]) / s) ** 2
                          for i in idxs)
                val = mp.sqrt(acc / 3)
                if val > worst:
                    worst = val
        return worst


def _mp_dmax(rows_a, rows_b, a_scale, su_scale):
    """Per-sample vector-norm differences in mpf (EVP-470
    R7-B), position / velocity separated and normalised by
    (a, S_u) -- the D normalisation -- maximised over
    samples. Returns the (r, u) mpf pair."""
    from mpmath import mp, mpf
    with mp.workdps(200):
        wr = mpf(0)
        wu = mpf(0)
        for ra, rb in zip(rows_a, rows_b):
            dr = mp.sqrt(sum((ra[i] - rb[i]) ** 2
                             for i in range(0, 3))) / a_scale
            du = mp.sqrt(sum((ra[i] - rb[i]) ** 2
                             for i in range(3, 6))) / su_scale
            if dr > wr:
                wr = dr
            if du > wu:
                wu = du
        return wr, wu


def _mp_d_nonlinear(delta_rows, z_rows, a_scale, su_scale):
    """D_nonlinear IN MULTIPRECISION (EVP-470 R7-B): the
    finite response (reference (3), main setting) minus the
    variational response, per sample, normalised by (a, S_u)
    with vector norms -- the d_quantities form -- with the
    subtraction and the aggregation carried out in mpf.
    Conversion to float happens only here, after aggregation,
    for the report record; the mpf maxima are kept as
    strings alongside."""
    from mpmath import mp, mpf
    series_r = []
    series_u = []
    with mp.workdps(200):
        for d, z in zip(delta_rows, z_rows):
            series_r.append(
                mp.sqrt(sum((d[i] - z[i]) ** 2
                            for i in range(0, 3))) / a_scale)
            series_u.append(
                mp.sqrt(sum((d[i] - z[i]) ** 2
                            for i in range(3, 6))) / su_scale)
        max_r = max(series_r) if series_r else mpf(0)
        max_u = max(series_u) if series_u else mpf(0)
        return {"D_r_max": float(max_r),
                "D_u_max": float(max_u),
                "D_r_series": [float(v) for v in series_r],
                "D_u_series": [float(v) for v in series_u],
                "D_r_max_mp": _mp_str(max_r),
                "D_u_max_mp": _mp_str(max_u),
                "computation": "multiprecision (mpf): the "
                               "finite response minus the "
                               "variational response, formed "
                               "before any float64 conversion "
                               "(EVP-470 R7-B)"}


def _identification_mp(d_str, floor_str):
    """One beta-ladder identification judgement IN
    MULTIPRECISION (EVP-472 R7-B, F472-7): D > 10 * F,
    evaluated on the mpf values the computation produced
    (D_r_max_mp / D_u_max_mp against the floor's r_mp /
    u_mp), parsed and compared under workdps 200. The
    identification condition itself is unchanged (section
    3.1: identifiable only above 10x the floor); what
    changes is the precision the judgement is made in --
    the previous form compared the float64 renderings, so
    a D of 10 + 2^-100 over a floor of 1 read as exactly
    10.0 and was judged not identifiable, discarding the
    precision the multiprecision computation had kept.
    The float64 values are retained for the report record
    and the exponent fit only. Returns True / False, or
    None when either mpf value is not on record (the
    caller then records the case as not identifiable --
    an absent value is never promoted to a judgement), or
    when either value fails the EVP-473 input validation
    below (unparseable, non-finite or negative: an
    unjudgeable input is never promoted to a judgement
    either)."""
    if not isinstance(d_str, str) or not d_str \
            or not isinstance(floor_str, str) \
            or not floor_str:
        return None
    from mpmath import mp, mpf
    with mp.workdps(200):
        try:
            d_val = mpf(d_str)
            f_val = mpf(floor_str)
        except (ValueError, TypeError):
            return None
        # EVP-473 (F472-6): input validation at the boundary
        # of the identification judgement -- only a finite,
        # non-negative D and a finite, non-negative floor F
        # are judged. The previous form returned True on
        # values the generation path never produces: an
        # infinite D exceeds any floor, and a negative floor
        # makes 10 * F negative, so every D passes. Such
        # inputs make the identification NOT judgeable
        # (None). The identification condition itself
        # (D > 10 * F, in mpf) is unchanged.
        if not mp.isfinite(d_val) or not mp.isfinite(f_val) \
                or d_val < 0 or f_val < 0:
            return None
        return bool(d_val > 10 * f_val)


CLASSIFICATION_MAP = {
    "comparison_record": "COMPARISON_RECORD",
    "conservative_estimate": "CONSERVATIVE_ESTIMATE",
    "NOT_ASSESSABLE_resolution": "NOT_ASSESSABLE",
    "R_b_undefined_E_zero": "NOT_ASSESSABLE",
    "investigate_R_b_gt_10": "INVESTIGATE",
}
CLASSIFICATIONS = ["COMPARISON_RECORD", "CONSERVATIVE_ESTIMATE",
                   "NOT_ASSESSABLE", "INVESTIGATE"]


def _combine_local(res, stage, case_id, route, states, deadline):
    """Local verification (section 3.3) for one route: trial
    unit + one exact unit per (state, h), combined here into
    the L_b / R_b record form of specification v2 section 3.4
    (the r5.local_checks_native form), with the gate2
    classification attached alongside (never instead) and the
    E_control / actual-acceptance mismatch of section 4.1
    item 4 evaluated for the controller step of each state."""
    import g03diff_gd2b_bii_rhs as bii
    import g03diff_gd2b_run as run
    from mpmath import mp, mpf
    trial = _u(res, stage, "local_trial",
               {"case_id": case_id, "route": route,
                "states": states}, REFERENCE_LIMIT_S, deadline)
    blocks = [[int(i) for i in idx] for idx in run.BLOCKS12]
    eps_ld = float(np.finfo(np.longdouble).eps)
    entries = []
    summary = {c: 0 for c in CLASSIFICATIONS}
    mismatches = 0
    state_by_t = {float(s["t"]): s["z"] for s in states}
    for ent in trial["entries"]:
        isample = ent["sample_index"]
        exact = _u(res, stage, "local_exact",
                   {"case_id": case_id,
                    "z_start": state_by_t[ent["t"]],
                    "h": repr(ent["h"]),
                    "cost_cap_s": REFERENCE_LIMIT_S},
                   REFERENCE_LIMIT_S, deadline)
        mp.dps = 120
        y_new = bii.vec_longdouble_to_mpf(_vec_ld_of(ent["y_new"]))
        scale = bii.vec_longdouble_to_mpf(_vec_ld_of(ent["scale"]))
        exact_m = [mpf(s) for s in exact["exact"]]
        rec = {"t": ent["t"], "h": ent["h"],
               "sample_index": isample,
               "is_h_ctrl": ent["is_h_ctrl"],
               "E": ent["E"], "E_link": ent["E_link"], "blocks": {}}
        ctrl_accept = True
        true_accept = True
        for bi, idx in enumerate(blocks):
            e_b = float(ent["E"][bi])
            ratios = []
            max_abs = 0.0
            state_scale = 0.0
            for i in idx:
                d = y_new[i] - exact_m[i]
                ratios.append(d / scale[i])
                max_abs = max(max_abs, float(abs(d)))
                state_scale = max(state_scale,
                                  float(abs(exact_m[i])))
            l_b = float(mp.sqrt(sum(r * r for r in ratios)
                                / len(ratios)))
            r_b = (l_b / e_b) if e_b > 0.0 else None
            resolution_limited = bool(
                max_abs <= 32 * eps_ld * max(state_scale, 1e-300))
            if r_b is None:
                handling = "R_b_undefined_E_zero"
            elif resolution_limited:
                handling = "NOT_ASSESSABLE_resolution"
            elif r_b < 0.01:
                handling = "conservative_estimate"
            elif r_b <= 10.0:
                handling = "comparison_record"
            else:
                handling = "investigate_R_b_gt_10"
            blk = {"E_b": e_b, "L_b": l_b, "R_b": r_b,
                   "err_maxabs": max_abs,
                   "resolution_limited": resolution_limited,
                   "handling": handling,
                   "classification": CLASSIFICATION_MAP[handling]}
            summary[blk["classification"]] += 1
            rec["blocks"][str(bi)] = blk
            if e_b > 1.0:
                ctrl_accept = False
            if l_b > 1.0:
                true_accept = False
            if handling == "investigate_R_b_gt_10":
                iv = _u(res, stage, "investigate",
                        {"case_id": case_id, "route": route,
                         "t": ent["t"], "h": ent["h"],
                         "block": bi,
                         "z_start": state_by_t[ent["t"]]},
                        SINGLE_RUN_LIMIT_S, deadline)
                blk["investigation"] = iv["investigation"]
        rec["e_control_mismatch"] = bool(
            ent["is_h_ctrl"] and ctrl_accept != true_accept)
        if rec["e_control_mismatch"]:
            mismatches += 1
        entries.append(rec)
    return entries, summary, mismatches


def _local_states(a1_route_rec, case_f):
    import g03diff_gd2b_run as run
    ts = [float(t) for t in run.sample_times(case_f)]
    return [{"t": ts[k], "z": a1_route_rec["samples_full"][k]}
            for k in case_f["local_sample_k"]]


def _validate_ref_inputs(case_id, n_expected, ref3_raw,
                         var_raw, scales):
    """Bulk input validation at the boundary of
    _refs_for_case (EVP-473, F472-6).

    The six reference execution results (reference (3) and
    the variational reference, three settings each) are
    checked AS A SET, here, before any of them reaches a
    comparison or a judgement:

      * every result's sample count equals the expected
        count N -- the number of sample times the fixed case
        table gives this case (specification v6 section 2:
        9 points for BIi-S, 41 for BIi-M, 201 for BIi-L);
      * every sample's base arm and response have exactly 6
        components, and every component is a finite number;
      * the scales the self-differences and the D
        quantities divide by (S_delta_r, S_delta_u, a, S_u)
        are finite and positive.

    Any violation raises ValueError: the reference set is
    NOT_ASSESSABLE and is not passed on (the stage command
    records the failure, and no comparison or judgement
    runs on the set). This closes two hazards the pairwise
    checks of EVP-472 R7-B cannot see: two series that are
    BOTH short by the same samples pass every pairwise
    self-difference, and _mp_d_nonlinear's zip() silently
    drops the surplus samples of a longer series -- with
    both main series validated to exactly N samples, the
    zip() inputs are length-matched by construction. The
    per-function validations of EVP-472 R7-B remain in
    place as the second line; per E.L.I.S.'s direction the
    expected-count check lives at this one boundary, not
    copied into each arithmetic function."""
    from mpmath import mp, mpf

    def _fail(msg):
        raise ValueError(
            "_refs_for_case input validation (%s): %s; the "
            "reference set is NOT_ASSESSABLE and is not "
            "passed to any comparison or judgement "
            "(EVP-473, F472-6)" % (case_id, msg))

    with mp.workdps(200):
        for _name, _s in scales.items():
            if not mp.isfinite(_s) or not _s > 0:
                _fail("scale %s is not finite and positive "
                      "(%s)" % (_name, mp.nstr(_s, 5)))
        groups = []
        for _name, _raw in ref3_raw.items():
            groups.append(("ref3/%s" % _name, _raw,
                           ("base", "delta")))
        for _name, _raw in var_raw.items():
            groups.append(("refvar/%s" % _name, _raw,
                           ("base", "z")))
        if len(groups) != 6:
            _fail("expected 6 reference results, got %d"
                  % len(groups))
        for label, samples, keys in groups:
            if not isinstance(samples, list) \
                    or len(samples) != n_expected:
                _fail("%s has %s samples, expected %d"
                      % (label,
                         len(samples)
                         if isinstance(samples, list)
                         else type(samples).__name__,
                         n_expected))
            for i, row in enumerate(samples):
                if not isinstance(row, dict):
                    _fail("%s sample %d is not a record"
                          % (label, i))
                for key in keys:
                    comp = row.get(key)
                    if not isinstance(comp, (list, tuple)) \
                            or len(comp) != 6:
                        _fail("%s sample %d: %s does not "
                              "have exactly 6 components"
                              % (label, i, key))
                    for v in comp:
                        try:
                            fv = mpf(v)
                        except (ValueError, TypeError):
                            _fail("%s sample %d: %s component "
                                  "%r is not a number"
                                  % (label, i, key, v))
                        if not mp.isfinite(fv):
                            _fail("%s sample %d: %s component "
                                  "is not finite (%s)"
                                  % (label, i, key,
                                     mp.nstr(fv, 5)))


def _refs_for_case(res, stage, case_id, case_f, deadline):
    """Reference (3) and the variational reference for one case,
    each (setting) integration an independent unit, with the
    section 3.1 self-difference preconditions evaluated here.
    Returns (refs, checks, seconds_record) with refs in the
    form g03diff_gd2b_run.d_quantities / judge_global consume.

    EVP-473 (F472-6): the six results are bulk-validated at
    this boundary by _validate_ref_inputs before any
    comparison or judgement consumes them; an invalid set
    raises ValueError (NOT_ASSESSABLE) and reaches nothing
    downstream."""
    import g03diff_gd2b_run as run
    doc = _doc_f()
    bound_m = doc["settings"]["M"]["rtol_delta"] \
        * doc["common"]["K_g"]
    variants = (("main", DPS_REF_MAIN, TOL_REF_MAIN),
                ("digits", DPS_REF_CHECK, TOL_REF_MAIN),
                ("setting", DPS_REF_CHECK, TOL_REF_CHECK))
    ref3_raw = {}
    seconds = {"ref3": {}, "varmp": {}}
    for name, dps, tol in variants:
        out = _u(res, stage, "ref3",
                 {"case_id": case_id, "dps": dps, "tol_exp": tol,
                  "cost_cap_s": REFERENCE_LIMIT_S},
                 REFERENCE_LIMIT_S, deadline)
        ref3_raw[name] = out["samples"]
        seconds["ref3"]["%s_dps%d_tol%d" % (name, dps, tol)] = \
            out["seconds"]
    var_raw = {}
    # EVP-444 R7-B: the variational reference takes the SAME
    # three settings as reference (3) -- main (dps 80, tol
    # 1e-40), digits check (dps 120, tol 1e-40) and
    # integration-setting check (dps 120, tol 1e-50). The
    # previous form ran only the first two, so the variational
    # self-difference had no integration-setting direction.
    for name, dps, tol in variants:
        out = _u(res, stage, "refvar",
                 {"case_id": case_id, "dps": dps, "tol_exp": tol,
                  "cost_cap_s": REFERENCE_LIMIT_S},
                 REFERENCE_LIMIT_S, deadline)
        var_raw[name] = out["samples"]
        seconds["varmp"]["%s_dps%d_tol%d" % (name, dps, tol)] = \
            out["seconds"]
    # EVP-470 R7-B: the setting self-differences, the
    # identification floor and D_nonlinear are computed IN
    # MULTIPRECISION from the units' mpf sample strings: the
    # subtraction, the position/velocity dimensionless
    # normalisation and the aggregation all happen in mpf,
    # and conversion to float happens only afterwards, for
    # the report record. The previous form converted every
    # setting to float64 first (via _mp_arr), so a genuine
    # self-difference below float64 resolution (e.g. 2^-100)
    # vanished and the identification floor could read zero.
    # The float64 arrays (built below, after the EVP-473
    # input validation) are retained as the separate
    # comparison path (judgment and D_var). Thresholds and
    # identification conditions are unchanged.
    import g03diff_gd2b_bii_rhs as bii
    from mpmath import mpf
    dec = bii.load_case_table_decimal()
    case_dec = None
    for c in dec["cases"]:
        if c["case_id"] == case_id:
            case_dec = c
    s_dr = bii.decimal_to_mpf(case_dec["S_delta_r"])
    s_du = bii.decimal_to_mpf(case_dec["S_delta_u"])
    a_m = bii.decimal_to_mpf(dec["orbit"]["a"])
    su_m = bii.decimal_to_mpf(dec["orbit"]["S_u"])
    # EVP-473 (F472-6): the bulk boundary validation runs
    # BEFORE any conversion, comparison or judgement below:
    # all six results must carry exactly the expected sample
    # count (from the fixed case table's sample times), with
    # finite 6-component base arms and responses, and the
    # scales must be finite and positive. An invalid set
    # raises here and reaches nothing downstream.
    _validate_ref_inputs(case_id, len(_sample_times(case_f)),
                         ref3_raw, var_raw,
                         {"S_delta_r": s_dr, "S_delta_u": s_du,
                          "a": a_m, "S_u": su_m})
    ref3 = {name: {"base": _mp_arr(ref3_raw[name], "base"),
                   "delta": _mp_arr(ref3_raw[name], "delta")}
            for name, _d, _t in variants}
    var = {name: {"base": _mp_arr(var_raw[name], "base"),
                  "z": _mp_arr(var_raw[name], "z")}
           for name, _d, _t in variants}
    ref3_mp = {name: _mp_matrix(ref3_raw[name], "delta")
               for name, _d, _t in variants}
    var_mp = {name: _mp_matrix(var_raw[name], "z")
              for name, _d, _t in variants}

    def _selfcheck(rows_a, rows_b):
        worst = _mp_delta_self(rows_a, rows_b, s_dr, s_du)
        return {"self_diff_dimless_max": float(worst),
                "self_diff_dimless_max_mp": _mp_str(worst),
                "criterion": 0.01 * bound_m,
                "pass": bool(worst <= mpf(0.01 * bound_m)),
                "computation": "multiprecision subtraction of "
                               "the mpf responses (EVP-470 "
                               "R7-B); the float64 comparison "
                               "path is retained separately"}

    checks = {
        "ref3_self_digits": _selfcheck(ref3_mp["main"],
                                       ref3_mp["digits"]),
        "ref3_self_integ": _selfcheck(ref3_mp["digits"],
                                      ref3_mp["setting"]),
        "varmp_self_digits": _selfcheck(var_mp["main"],
                                        var_mp["digits"]),
        "varmp_self_integ": _selfcheck(var_mp["digits"],
                                       var_mp["setting"]),
    }
    d_nonlinear = _mp_d_nonlinear(ref3_mp["main"],
                                  var_mp["main"], a_m, su_m)
    refs = {"ref3": ref3["main"], "varmp": var["main"],
            "checks": checks, "d_nonlinear_mp": d_nonlinear}
    # identification floor (section 3.1): both references'
    # self differences, in the D normalisation (a, S_u),
    # position / velocity separately -- computed in mpf
    # (EVP-470 R7-B) so the floor cannot collapse to zero
    # through float64 rounding
    pairs = [_mp_dmax(ref3_mp["main"], ref3_mp["digits"],
                      a_m, su_m),
             _mp_dmax(ref3_mp["digits"], ref3_mp["setting"],
                      a_m, su_m),
             _mp_dmax(var_mp["main"], var_mp["digits"],
                      a_m, su_m),
             _mp_dmax(var_mp["digits"], var_mp["setting"],
                      a_m, su_m)]
    floor_r = max(p[0] for p in pairs)
    floor_u = max(p[1] for p in pairs)
    floor = {"r": float(floor_r), "u": float(floor_u),
             "r_mp": _mp_str(floor_r), "u_mp": _mp_str(floor_u),
             "definition": "max over both references' self "
                           "differences (digits and integration "
                           "setting directions), D normalisation "
                           "(a, S_u); identifiable only above "
                           "10x this floor (section 3.1); "
                           "computed in multiprecision (EVP-470 "
                           "R7-B)"}
    return refs, checks, seconds, floor


def _case_sm(res, stage, case_id, deadline):
    import g03diff_gd2b_core as core
    import g03diff_gd2b_gate as gate
    import g03diff_gd2b_run as run
    doc = _doc_f()
    case_f = _case_f(doc, case_id)
    # EVP-440 R4: the 3,600 s single-run limit applies to one
    # case x one method x one setting x one precision route,
    # so RHS-1 / RHS-2 (A1) and RHS-3 / RHS-4 (A2) each run as
    # their own execution unit, never two routes in one child.
    a1 = {}
    for route in (1, 2):
        a1.update(_u(res, stage, "a1",
                     {"case_id": case_id, "routes": [route]},
                     SINGLE_RUN_LIMIT_S, deadline))
    a2 = {}
    for route in (1, 2):
        a2.update(_u(res, stage, "a2",
                     {"case_id": case_id, "routes": [route]},
                     SINGLE_RUN_LIMIT_S, deadline))
    refs, checks, ref_seconds, floor = _refs_for_case(
        res, stage, case_id, case_f, deadline)
    m1 = a1["route1"]
    m2 = a1["route2"]
    m1_samples = np.asarray(m1["samples"], dtype=float)
    m2_samples = np.asarray(m2["samples"], dtype=float)
    judge = run.judge_global(m1_samples, refs["ref3"]["base"],
                             refs["ref3"]["delta"], case_f, "M")
    two = _u(res, stage, "two_arm", {"case_id": case_id},
             SINGLE_RUN_LIMIT_S, deadline)
    two_rec = {k: v for k, v in two.items()
               if k not in ("base", "delta")}
    if two["success"]:
        num12 = np.concatenate(
            [np.asarray(two["base"], dtype=float),
             np.asarray(two["delta"], dtype=float)], axis=1)
        two_rec["judgment"] = run.judge_global(
            num12, refs["ref3"]["base"], refs["ref3"]["delta"],
            case_f, "M")
        imp = {}
        for grp in ("base_r", "base_u", "delta_r", "delta_u"):
            denom = judge["groups"][grp]["max"]
            imp[grp] = (two_rec["judgment"]["groups"][grp]["max"]
                        / denom) if denom > 0 else None
        two_rec["error_ratio_vs_method1"] = imp
    states = _local_states(m1, case_f)
    entries, summary, mismatches = _combine_local(
        res, stage, case_id, 1, states, deadline)
    d_rec = dict(run.d_quantities(case_f, m1_samples,
                                   m2_samples, refs),
                 identification_floor=floor)
    # EVP-470 R7-B: D_nonlinear is the multiprecision value
    # (finite response minus variational response, formed in
    # mpf in _refs_for_case); the float64 d_quantities value
    # is retained alongside as the separate comparison path.
    if refs.get("d_nonlinear_mp") is not None:
        d_rec["D_nonlinear_f64_comparison"] = \
            d_rec.get("D_nonlinear")
        d_rec["D_nonlinear"] = refs["d_nonlinear_mp"]
    rec = {"case_id": case_id, "group": "B-ii",
           "interval": case_f["interval"],
           "method1_A1": m1, "method2_A1": m2,
           "method1_A2_control": a2["route1"],
           "method2_A2_control": a2["route2"],
           "references": {"checks": checks,
                          "seconds": ref_seconds},
           "reference_checks_pass":
               gate.reference_checks_pass(checks),
           "judgment_vs_ref3": judge,
           "two_arm": two_rec,
           "D": d_rec,
           "local_checks": entries,
           "local_classification_summary": summary,
           "local_e_control_mismatches": mismatches}
    if case_id in doc["restoration_cases"]:
        rec["restoration_A1"] = _u(
            res, stage, "restoration",
            {"case_id": case_id,
             "m1_samples": m1["samples"]},
            SINGLE_RUN_LIMIT_S, deadline)
    if case_id in doc["linked_control_cases"]:
        linked = _u(res, stage, "a1",
                    {"case_id": case_id, "mode": "link",
                     "routes": [1]}, SINGLE_RUN_LIMIT_S, deadline)
        rec["linked_A1"] = linked["route1"]
    rec["mandatory"] = _mandatory_sm(rec, case_f)
    return rec


def _mandatory_sm(rec, case_f):
    """Section 4.1 mandatory conditions for one BIi-S / BIi-M
    case."""
    items = {}
    items["method1_A1_integration_ok"] = \
        rec["method1_A1"]["status"] == "ok"
    items["method2_A1_integration_ok"] = \
        rec["method2_A1"]["status"] == "ok"
    items["reference_preconditions_pass"] = \
        rec["reference_checks_pass"]
    j = rec["judgment_vs_ref3"]
    items["global_error_and_dlambda_pass"] = bool(j["pass"])
    if "restoration_A1" in rec:
        items["restoration_pass"] = bool(
            rec["restoration_A1"]["pass"])
    items["local_no_e_control_mismatch"] = \
        rec["local_e_control_mismatches"] == 0
    m1 = np.asarray(rec["method1_A1"]["samples"], dtype=float)
    ratio_r = float(np.max(np.abs(m1[:, 6:9]))
                    / case_f["S_delta_r"])
    ratio_u = float(np.max(np.abs(m1[:, 9:12]))
                    / case_f["S_delta_u"])
    items["response_scale_ratios"] = {"delta_r": ratio_r,
                                      "delta_u": ratio_u}
    items["response_scale_consistent"] = bool(
        1e-2 <= ratio_r <= 1e2 and 1e-2 <= ratio_u <= 1e2)
    bool_items = [v for k, v in items.items()
                  if isinstance(v, bool)]
    return {"items": items, "pass": all(bool_items)}


def _stage_sm_body(stage, res, deadline):
    """BIi-S / BIi-M stage body with PER-CASE stop judgement
    (EVP-444 R7-A; specification section 5.3 closing rule:
    'within a stage, when a case fails a mandatory condition,
    later cases are not started'). Each case's mandatory
    conditions are judged as soon as the case ends, the case
    record is PERSISTED to the results document, and only
    then is the next case's start decided: a failing case
    stops the stage at that point, and the stage's gate_pass
    requires every case of the stage to have run and passed."""
    import g03diff_gd2b_run as run
    cases = {}
    stopped_after = None
    for case_id in CASES_OF_STAGE[stage]:
        crec = _case_sm(res, stage, case_id, deadline)
        cases[case_id] = crec
        res["stages"][stage]["cases"] = cases
        save_json_atomic(RESULTS_PATH, res)
        if not crec["mandatory"]["pass"]:
            stopped_after = case_id
            break
    # beta ladder: identification floor and exponent (section
    # 3.1). The floor is built from both references' self
    # differences in the D normalisation (a, S_u).
    doc = _doc_f()
    ladder = {"cases": {}, "exponent": {}}
    pts_r, pts_u = [], []
    for case_id in CASES_OF_STAGE[stage]:
        if case_id not in cases:
            continue
        rec = cases[case_id]
        case_f = _case_f(doc, case_id)
        dn = rec["D"].get("D_nonlinear")
        floor = rec["D"].get("identification_floor")
        entry = {"beta": case_f["beta"],
                 "D_nonlinear": dn, "floor": floor}
        if dn is not None and floor is not None:
            # EVP-472 R7-B (F472-7): the FINAL identification
            # judgement is made on the multiprecision values
            # kept on record (D_r_max_mp / D_u_max_mp against
            # r_mp / u_mp), not on their float64 renderings;
            # the float64 D values below feed only the
            # exponent fit (a report quantity). When the mpf
            # values are not on record the case is recorded
            # not identifiable (identification_mp is None).
            ident_r = _identification_mp(
                dn.get("D_r_max_mp"), floor.get("r_mp"))
            ident_u = _identification_mp(
                dn.get("D_u_max_mp"), floor.get("u_mp"))
            entry["identification_basis"] = (
                "multiprecision (mpf): D_r_max_mp > 10 * "
                "r_mp and D_u_max_mp > 10 * u_mp, the values "
                "kept from the multiprecision computation; "
                "the float64 renderings are report-only "
                "(EVP-472 R7-B)")
            entry["identification_mp"] = {
                "r": ident_r, "u": ident_u}
            entry["identifiable_r"] = bool(ident_r)
            entry["identifiable_u"] = bool(ident_u)
            if entry["identifiable_r"]:
                pts_r.append((case_f["beta"], dn["D_r_max"]))
            if entry["identifiable_u"]:
                pts_u.append((case_f["beta"], dn["D_u_max"]))
        else:
            entry["identifiable_r"] = False
            entry["identifiable_u"] = False
        ladder["cases"][case_id] = entry
    for name, pts in (("r", pts_r), ("u", pts_u)):
        if len(pts) >= 2:
            ladder["exponent"][name] = run.fit_exponent(
                [p[0] for p in pts], [p[1] for p in pts])
        else:
            ladder["exponent"][name] = "NOT_ASSESSABLE"
    gate_pass = stopped_after is None \
        and len(cases) == len(CASES_OF_STAGE[stage]) \
        and all(rec["mandatory"]["pass"]
                for rec in cases.values())
    return {"cases": cases, "ladder": ladder,
            "gate_pass": bool(gate_pass),
            "stopped_after_case": stopped_after}


def _stage_l_body(res, deadline):
    """BIi-L (section 4.2 completion form): A1 at M1 (both
    routes) and H1 (route 1), the two-arm contrast at both
    settings, D_21, and the local verification record. No
    reference (3) is taken for BIi-L; reference accuracy is
    NOT_ASSESSABLE and the stage is never called a
    reference-accuracy PASS. The A2 control is likewise not
    run for BIi-L: under the limited addendum EVP-477 it is
    omitted by design and recorded as NOT_RUN_BY_DESIGN in
    the case record (the addendum's section 2 form --
    distinct from zero, success, failure and unconfirmed,
    and never a precision PASS); every other BIi-L element
    (A1, two-arm contrast, local verification,
    self-convergence, D_21) is unchanged.

    EVP-444 R4-C: each (setting, route) run is ONE continuous
    CanonicalStepper.integrate call over the case's whole
    sample grid -- one case x one method x one setting x one
    precision route per execution unit, specification section
    5.3 item 1. The previous form split the 25 periods into
    per-period span units and restarted the integrator at
    every period boundary, which changed the integration
    method itself (the section 5.3 prohibition that motivated
    method A); that chaining is removed."""
    import g03diff_gd2b_core as core
    import g03diff_gd2b_run as run
    stage = "BIi-L"
    case_id = CASES_OF_STAGE[stage][0]
    doc = _doc_f()
    case_f = _case_f(doc, case_id)
    chains = {}
    for label, setting, route in (("M1_route1", "M", 1),
                                  ("M1_route2", "M", 2),
                                  ("H1_route1", "H", 1)):
        out = _u(res, stage, "a1",
                 {"case_id": case_id, "setting": setting,
                  "routes": [route]},
                 SINGLE_RUN_LIMIT_S, deadline)
        rec = out["route%d" % route]
        chains[label] = {
            "samples": np.asarray(rec["samples"], dtype=float),
            "samples_full": rec["samples_full"],
            "unit_status": rec["status"]}
    m1 = chains["M1_route1"]["samples"]
    m2 = chains["M1_route2"]["samples"]
    h1 = chains["H1_route1"]["samples"]
    d = run.d_quantities(case_f, m1, m2,
                         {"ref3": None, "varmp": None,
                          "checks": {}})
    sc = run.scales4(case_f)

    def conv_max(x, y):
        g = core.group_rms_errors(x, y, sc)
        return {name: float(np.max(g[name])) for name in
                ("base_r", "base_u", "delta_r", "delta_u")}

    self_conv = conv_max(m1, h1)
    two_m = _u(res, stage, "two_arm",
               {"case_id": case_id, "setting": "M"},
               SINGLE_RUN_LIMIT_S, deadline)
    two_h = _u(res, stage, "two_arm",
               {"case_id": case_id, "setting": "H"},
               SINGLE_RUN_LIMIT_S, deadline)
    ta_m = np.concatenate([np.asarray(two_m["base"], dtype=float),
                           np.asarray(two_m["delta"],
                                      dtype=float)], axis=1)
    ta_h = np.concatenate([np.asarray(two_h["base"], dtype=float),
                           np.asarray(two_h["delta"],
                                      dtype=float)], axis=1)
    contrast_spread = conv_max(ta_m, ta_h)
    all_times = [float(x) for x in run.sample_times(case_f)]
    local_states = [{"t": all_times[k],
                     "z": chains["M1_route1"]["samples_full"][k]}
                    for k in case_f["local_sample_k"]]
    entries, summary, mismatches = _combine_local(
        res, stage, case_id, 1, local_states, deadline)
    m1_ok = chains["M1_route1"]["unit_status"] == "ok" \
        and chains["M1_route2"]["unit_status"] == "ok"
    h1_ok = chains["H1_route1"]["unit_status"] == "ok"
    # EVP-470 R7-C: D_21's identification state is recorded
    # explicitly (specification section 4.2: 'D_21 and its
    # identification state are recorded'). BIi-L takes no
    # reference (3), so no reference self-difference floor
    # exists for this stage and D_21's identification against
    # a reference floor is NOT_ASSESSABLE; what is recorded
    # and checked is that D_21 itself is finite and that this
    # identification state is on record.
    d21 = d.get("D_21")
    d21_finite = bool(
        isinstance(d21, dict)
        and np.isfinite(d21.get("D_r_max", float("nan")))
        and np.isfinite(d21.get("D_u_max", float("nan")))
        and all(np.isfinite(v)
                for v in d21.get("D_r_series", []))
        and all(np.isfinite(v)
                for v in d21.get("D_u_series", [])))
    d["D_21_identification"] = {
        "state": "NOT_ASSESSABLE against a reference floor "
                 "(BIi-L takes no reference (3); D_21 is the "
                 "M1 method-(1) / method-(2) difference, "
                 "recorded as a measured difference, not as a "
                 "reference-verified value)",
        "finite": d21_finite,
        "recorded": True}
    case_rec = {
        "case_id": case_id, "group": "B-ii", "interval": "I-L",
        "execution_form": "one continuous CanonicalStepper"
                          ".integrate call per (setting, "
                          "route) over the whole sample grid "
                          "(section 5.3 item 1; EVP-444 R4-C"
                          " -- no per-period chaining, no "
                          "integrator restart)",
        "method1_A1_M1_status":
            chains["M1_route1"]["unit_status"],
        "method2_A1_M1_status":
            chains["M1_route2"]["unit_status"],
        "method1_A1_H1_status":
            chains["H1_route1"]["unit_status"],
        # EVP-477 (limited addendum, section 2): the A2
        # control is omitted for BIi-L BY DESIGN and is
        # recorded in exactly this form -- NOT_RUN_BY_DESIGN
        # is distinct from a numeric zero, a success, a
        # failure and an unconfirmed state, and the omission
        # is not a precision PASS.
        "method1_A2_control": {
            "status": "NOT_RUN_BY_DESIGN",
            "note": "omitted by design under the limited "
                    "addendum EVP-477 to specification v6 "
                    "section 1.1 (BIi-L only); not a success, "
                    "failure or unconfirmed state, and not a "
                    "precision PASS"},
        "method2_A2_control": {
            "status": "NOT_RUN_BY_DESIGN",
            "note": "omitted by design under the limited "
                    "addendum EVP-477 to specification v6 "
                    "section 1.1 (BIi-L only); not a success, "
                    "failure or unconfirmed state, and not a "
                    "precision PASS"},
        "self_convergence_M1_vs_H1": self_conv,
        "two_arm_M": {k: v for k, v in two_m.items()
                      if k not in ("base", "delta")},
        "two_arm_H": {k: v for k, v in two_h.items()
                      if k not in ("base", "delta")},
        "two_arm_setting_change_spread": contrast_spread,
        "D": d,
        "local_checks": entries,
        "local_classification_summary": summary,
        "local_e_control_mismatches": mismatches}
    # EVP-444 R7-C: every section 4.2 completion condition is
    # evaluated from the actual records -- including the
    # local verification's E_control mismatch count, which
    # the previous form recorded but did not use -- and the
    # stage counts as completed ONLY when all of them hold.
    # EVP-470 R7-C: the H1 condition now requires H1's normal
    # completion (unit status ok), not only the finiteness of
    # the self-convergence difference; the D_21 condition
    # requires D_21's finiteness AND its recorded
    # identification state, not merely non-None; and the
    # conclusion sentence is LINKED to the evaluated
    # conditions, so an INCOMPLETE stage no longer carries a
    # COMPLETED conclusion.
    conditions = {
        "m1_completed_without_stop": bool(m1_ok),
        "h1_completed_without_stop": bool(h1_ok),
        "self_convergence_recorded": bool(
            all(np.isfinite(v) for v in self_conv.values())),
        "two_arm_spread_recorded": bool(
            two_m.get("success") and two_h.get("success")
            and all(np.isfinite(v)
                    for v in contrast_spread.values())),
        "d21_recorded": bool(
            d21_finite
            and d["D_21_identification"]["recorded"]),
        "local_no_e_control_mismatch": mismatches == 0,
        "a2_control": "NOT_RUN_BY_DESIGN (omitted by design "
                      "for BIi-L under the limited addendum "
                      "EVP-477; not a completion condition "
                      "and not a precision PASS)",
        "d_nonlinear": "NOT_ASSESSABLE (no reference (3) for "
                       "BIi-L; never presented as a verified "
                       "value, and D_21 is not its substitute)"}
    bool_conditions = [v for v in conditions.values()
                       if isinstance(v, bool)]
    all_conditions = bool(all(bool_conditions))
    if all_conditions:
        conditions["conclusion"] = (
            "COMPLETED with NOT_ASSESSABLE as to reference "
            "accuracy (section 4.2); this is not a "
            "reference-accuracy PASS")
    else:
        failed = [k for k, v in conditions.items()
                  if isinstance(v, bool) and not v]
        conditions["conclusion"] = (
            "INCOMPLETE: the section 4.2 completion conditions "
            "are not all met (failed: %s); the stage is not "
            "completed. Reference accuracy remains "
            "NOT_ASSESSABLE for BIi-L (no reference (3) is "
            "taken); this is not a reference-accuracy PASS"
            % ", ".join(failed))
    return {"cases": {case_id: case_rec},
            "completion_conditions": conditions,
            "gate_pass": all_conditions}


# ----------------------------------------------------------------------
# pre-start (section 8 step (3)) and stage commands
# ----------------------------------------------------------------------

def _provenance_initial_state(dec):
    """The initial state and mu for the pre-start manifest's
    provenance, taken from the case table's initial_state and
    constants records WITHOUT building any case's forcing
    (EVP-470 R3-B): r0 / u0 / mu are common to every case, so
    no case's beta is involved. The previous form called
    canonical_inputs_ld on the FIRST case of the table
    (B0@I-S, whose beta is null), which failed
    deterministically in decimal_to_mpf(None) while building
    that case's a_p -- a quantity the provenance does not
    record."""
    import g03diff_gd2b_bii_rhs as bii
    init = dec["initial_state"]
    r0 = np.array([bii.decimal_to_longdouble(d)
                   for d in init["r0"]], dtype=np.longdouble)
    u0 = np.array([bii.decimal_to_longdouble(d)
                   for d in init["u0"]], dtype=np.longdouble)
    mu = bii.decimal_to_longdouble(dec["constants"]["mu"])
    return r0, u0, mu


def _source_file_record(dec, key):
    """The identity of a dynamical input's REAL source file,
    as named by the fixed case table's constants record
    (specification section 1.6; EVP-470 R3-B): the first
    whitespace-delimited token of the constants source string
    is the path, relative to the repository root (three
    levels above this directory). Returns the record fixed
    into the manifest provenance, with the file's SHA-256 --
    or exists=False when the named file is not there, which
    the caller treats as a pre-start failure (the hash of a
    missing source cannot be fixed)."""
    text = str(dec["constants"][key])
    rel = text.split()[0]
    root = os.path.normpath(os.path.join(HERE, "..", "..",
                                         ".."))
    path = os.path.normpath(os.path.join(root, rel))
    rec = {"file": rel, "record": text,
           "exists": os.path.exists(path)}
    if rec["exists"]:
        rec["sha256"] = sha256_file(path)
    return rec


def cmd_prestart():
    existing = None
    if os.path.exists(RESULTS_PATH):
        try:
            existing = load_json(RESULTS_PATH)
        except Exception:  # noqa: BLE001
            existing = None
    if existing is not None:
        recover_parent_lost(existing)
        if existing.get("recovery", {}).get("blocked"):
            print("prestart refused: next-start recovery is "
                  "blocked -- a recorded process group could "
                  "not be confirmed gone")
            return 1
        if existing.get("recovery", {}).get("active_stages"):
            print("prestart refused: a concurrent invocation "
                  "is running: "
                  + ", ".join(
                      existing["recovery"]["active_stages"]))
            return 1
    past = _preserve_past_runs()
    res = {"kind": "G03-DIFF GD-2b B-ii formal time integration "
                   "results",
           "created_at": _now_iso(), "run_id": None,
           "manifest_file": os.path.basename(MANIFEST_PATH),
           "past_runs": past,
           "stages": {s: None for s in STAGES},
           "anomalies": []}
    # EVP-444 R2-B: the pre-start's own process-management
    # record, created and persisted BEFORE any pre-start unit
    # runs, so a parent lost during pre-start leaves the same
    # recoverable evidence as a stage does.
    res["prestart_record"] = {
        "status": "RUNNING", "started_at": _now_iso(),
        "parent_pid": os.getpid(), "current_unit_pgid": None,
        "current_unit_start_time": None, "units": []}
    save_json_atomic(RESULTS_PATH, res)
    problems = verify_fixed_hashes()
    # EVP-470 R3-B: the provenance's source files are resolved
    # from the case table's constants BEFORE anything runs; a
    # source file that is not there is a pre-start failure
    # (its hash cannot be fixed into the manifest, section
    # 1.6).
    import g03diff_gd2b_bii_rhs as _bii_pre
    _dec_pre = _bii_pre.load_case_table_decimal()
    source_records = {
        "state": _source_file_record(_dec_pre, "state_source"),
        "gm": _source_file_record(_dec_pre, "gm_source")}
    for _kind, _rec in source_records.items():
        if not _rec["exists"]:
            problems.append(
                "provenance source file (%s) not found: %s"
                % (_kind, _rec["file"]))
    env = capture_environment()
    prestart = {"checked_at": _now_iso(),
                "fixed_input_problems": problems}
    ok = not problems
    deadline = time.monotonic() + STAGE_LIMIT_S
    watches = []
    # EVP-440 R2: a unit failure or an unconfirmed stop during
    # pre-start is recorded WITH its watch evidence in the
    # pre-start record below (the manifest is written either
    # way), instead of propagating and losing the evidence.
    anchor = None
    kepler = None
    estimate = None
    stop_unconfirmed = False
    try:
        if ok:
            gate2_check = check_gate2_completion()
            prestart["gate2_completion_check"] = gate2_check
            ok = ok and gate2_check["ok"]
        if ok:
            payload, watch = _up(res, "convtest", {},
                                 SINGLE_RUN_LIMIT_S, deadline)
            watches.append(watch)
            conv = check_conversion_identity(payload)
            prestart["conversion_identity"] = conv
            ok = ok and conv["ok"]
        if ok:
            anchor, awatches = run_anchor(deadline, res)
            watches.extend(awatches)
            prestart["anchor"] = anchor
            ok = ok and anchor["ok"]
        if ok:
            kepler, kwatches = run_kepler_anchor(deadline, res)
            watches.extend(kwatches)
            prestart["kepler_anchor"] = kepler
            ok = ok and kepler["ok"]
        if ok:
            estimate = estimate_costs(anchor)
            prestart["cost_estimate"] = estimate
            ok = ok and estimate["feasible"]
    except StopUnconfirmed as exc:
        # EVP-470 R2-B: a stop that could not be confirmed
        # leaves the pre-start record STOP_UNCONFIRMED (below),
        # never a plain FAILED: the unconfirmed unit's PGID
        # stays in the record and the record stays a
        # next-start recovery target until the group is
        # confirmed gone.
        ok = False
        stop_unconfirmed = True
        prestart["failure"] = str(exc)
        prestart["failure_kind"] = "stop_unconfirmed"
        if getattr(exc, "watch", None):
            watches.append(exc.watch)
    except (UnitFail, StageFail) as exc:
        ok = False
        prestart["failure"] = str(exc)
        prestart["failure_kind"] = getattr(exc, "kind", None) \
            or "unit_failure"
        if getattr(exc, "watch", None):
            watches.append(exc.watch)
    prestart["units"] = watches
    if ok:
        res["prestart_record"]["status"] = "COMPLETED"
        res["prestart_record"]["current_unit_pgid"] = None
        res["prestart_record"]["current_unit_start_time"] = None
    elif stop_unconfirmed:
        res["prestart_record"]["status"] = "STOP_UNCONFIRMED"
        # current_unit_pgid / current_unit_start_time are NOT
        # cleared: the unconfirmed group remains under
        # management (EVP-470 R2-B)
    else:
        res["prestart_record"]["status"] = "FAILED"
        res["prestart_record"]["current_unit_pgid"] = None
        res["prestart_record"]["current_unit_start_time"] = None
    res["prestart_record"]["finished_at"] = _now_iso()
    prestart["judgment_criteria"] = {
        "setting": "M1 (case-table setting 'M')",
        "rtol": 3e-13, "atol_rule": "atol_i = 0.01 * rtol_i * "
                                    "S_char_i",
        "max_step_day": MAX_STEP_DAY,
        "landing_grid": "AUGMENTED_LANDING_GRID",
        "K_g": 1000, "global_bound": GLOBAL_TOL,
        "dlambda_target_arcsec": 1e-5,
        "anchor_threshold": ANCHOR_THRESHOLD,
        "reference_settings": {
            "main": {"dps": DPS_REF_MAIN, "tol_exp": TOL_REF_MAIN},
            "digits_check": {"dps": DPS_REF_CHECK,
                             "tol_exp": TOL_REF_MAIN},
            "setting_check": {"dps": DPS_REF_CHECK,
                              "tol_exp": TOL_REF_CHECK},
            "self_difference_criterion": "1/100 of the judgment "
                                         "bound (3e-12)"},
        "a2_settings": {"dps": DPS_A2,
                        "scope": "BIi-S / BIi-M: A2 control "
                                 "routes (1) and (2) run; "
                                 "BIi-L: NOT_RUN_BY_DESIGN "
                                 "(limited addendum EVP-477)"},
        "time_caps_s": {"single_run": SINGLE_RUN_LIMIT_S,
                        "reference": REFERENCE_LIMIT_S,
                        "stage": STAGE_LIMIT_S,
                        "delta_margin": DELTA_MARGIN_S,
                        "term_grace": TERM_GRACE_S,
                        "delta_poll_max": DELTA_POLL_MAX_S},
        "feasibility_limit_s_per_stage": FEASIBILITY_LIMIT_S}
    prestart["pass"] = bool(ok)
    # Provenance fixed into the manifest (section 1.6):
    # the SHA-256 of the REAL source files the fixed case
    # table's constants name -- the stored-state file for the
    # initial state and the GM source file for mu --, the
    # extracted initial state at FULL longdouble precision
    # (lossless strings, R6), and the anchor records.
    # EVP-470 R3-B: the previous form recorded the case table
    # itself for BOTH sources (a duplicate record of the case
    # table's hash, not the sources section 1.6 requires),
    # and built the initial state through the first case of
    # the table (B0@I-S, beta null), which failed
    # deterministically; the initial state and mu are now
    # taken from the case table's common records directly,
    # with no case's forcing built.
    _r0, _u0, _mu = _provenance_initial_state(_dec_pre)
    provenance = {
        "initial_state_source": dict(
            source_records["state"],
            record="constants.state_source of the fixed case "
                   "table: " + source_records["state"]["record"]),
        "gm_source": dict(
            source_records["gm"],
            record="constants.gm_source of the fixed case "
                   "table: " + source_records["gm"]["record"]),
        "case_table": {
            "file": os.path.basename(CASES_PATH),
            "sha256": sha256_file(CASES_PATH),
            "note": "the fixed case table itself, recorded "
                    "for identification; the dynamical inputs' "
                    "sources are the two files above (EVP-470 "
                    "R3-B)"},
        "initial_state_full_precision": {
            "r0": _vec_ld_str(_r0),
            "u0": _vec_ld_str(_u0),
            "mu": _ld_str(_mu),
            "note": "from the case table's initial_state and "
                    "constants records (common to every case); "
                    "no case's forcing was built for this "
                    "record (EVP-470 R3-B)"},
        "base_arm_mu0_closed_form": (anchor or {}).get(
            "base_arm_mu0_closed_form"),
        "kepler_anchor": kepler}
    manifest = {
        "kind": "G03-DIFF GD-2b B-ii formal time integration "
                "pre-start manifest",
        "created_at": _now_iso(),
        "specification": "G03_DIFF_BII_FORMAL_SPEC_v6.md "
                         "(EVP/1-20261211-438 "
                         "ACCEPT_WITH_CONDITIONS) + "
                         "G03_DIFF_BII_FORMAL_SPEC_v6_"
                         "ADDENDUM_EVP477.md (limited "
                         "addendum, EVP/1-20261211-477: "
                         "BIi-L A2 omitted by design)",
        "authorization_scope": AUTH_SCOPE,
        "fixed_inputs": {os.path.basename(p): h
                         for p, h in FIXED_HASHES.items()},
        "sources_under_audit": {
            os.path.basename(p): sha256_file(p)
            for p in SOURCE_PATHS},
        "environment": env,
        "provenance": provenance,
        "prestart": prestart}
    save_json_atomic(MANIFEST_PATH, manifest)
    run_id = sha256_file(MANIFEST_PATH)
    res["run_id"] = run_id
    save_json_atomic(RESULTS_PATH, res)
    _write_report(res)
    print("prestart %s (run_id %s)"
          % ("PASS" if ok else "FAILED", run_id))
    return 0 if ok else 1


def cmd_stage(stage):
    if not os.path.exists(RESULTS_PATH) \
            or not os.path.exists(MANIFEST_PATH):
        print("results/manifest missing; run prestart first")
        return 1
    res = load_json(RESULTS_PATH)
    man = load_json(MANIFEST_PATH)
    recovered = recover_parent_lost(res)
    # Reload unconditionally: the recovery record (blocked
    # flag, STOP_UNCONFIRMED resolutions, terminated groups)
    # must be the state require_stage judges from.
    res = load_json(RESULTS_PATH)
    if recovered:
        print("PARENT_LOST recovered for: %s"
              % ", ".join(recovered))
    try:
        run_id = require_stage(stage, res, man)
    except StageFail as exc:
        print("stage %s refused: %s" % (stage, exc))
        return 1
    _begin_stage(res, stage, run_id)
    deadline = time.monotonic() + STAGE_LIMIT_S
    try:
        if stage in ("BIi-S", "BIi-M"):
            record = _stage_sm_body(stage, res, deadline)
        else:
            record = _stage_l_body(res, deadline)
    except StopUnconfirmed as exc:
        _fail_stage(res, stage, "STOP_UNCONFIRMED", str(exc))
        print("stage %s STOP_UNCONFIRMED: %s" % (stage, exc))
        return 1
    except (UnitFail, StageFail) as exc:
        # EVP-470 R4-B / specification section 6: a failure
        # caused by reaching the STAGE cap leaves the stage
        # INCOMPLETE (completed and uncompleted cases are
        # distinguished in the record), and re-execution under
        # the same run_id is refused by require_stage. An
        # ordinary computation failure, or a unit-cap deadline
        # exceedance, remains FAILED.
        watch = getattr(exc, "watch", None)
        kind = getattr(exc, "kind", None)
        stage_cap = kind == "stage_deadline" or (
            kind == "deadline_exceeded"
            and isinstance(watch, dict)
            and watch.get("deadline_source") == "stage")
        if stage_cap:
            _fail_stage(
                res, stage, "INCOMPLETE",
                str(exc) + " [stage cap reached: the stage is "
                "INCOMPLETE; re-execution requires a new "
                "run_id (specification section 6)]", watch)
            print("stage %s INCOMPLETE (stage cap): %s"
                  % (stage, exc))
            return 1
        _fail_stage(res, stage, "FAILED", str(exc), watch)
        print("stage %s FAILED: %s" % (stage, exc))
        return 1
    except Exception as exc:  # noqa: BLE001 - recorded, not hidden
        _fail_stage(res, stage, "FAILED", repr(exc))
        print("stage %s FAILED: %r" % (stage, exc))
        return 1
    rec = res["stages"][stage]
    rec.update(record)
    rec["finished_at"] = _now_iso()
    rec["current_unit_pgid"] = None
    # EVP-444 R7-C (and R7-A for BIi-S / BIi-M): the stage is
    # COMPLETED only when its completion conditions ALL hold
    # (gate_pass strictly true). A stage whose cases ran but
    # failed a mandatory condition, or whose BIi-L completion
    # conditions are not all met, is INCOMPLETE -- never
    # COMPLETED with a failing gate.
    if is_strict_true(record.get("gate_pass")):
        rec["status"] = "COMPLETED"
        save_json_atomic(RESULTS_PATH, res)
        _write_report(res)
        print("stage %s COMPLETED (gate_pass=True)" % stage)
        return 0
    rec["status"] = "INCOMPLETE"
    save_json_atomic(RESULTS_PATH, res)
    _write_report(res)
    print("stage %s INCOMPLETE (gate_pass=%s)"
          % (stage, record.get("gate_pass")))
    return 1


def _write_report(res):
    lines = ["# G03-DIFF GD-2b B-ii formal time integration — "
             "results", ""]
    lines.append("run_id: `%s`" % res.get("run_id"))
    lines.append("")
    for stage in STAGES:
        rec = res.get("stages", {}).get(stage)
        lines.append("## %s" % stage)
        lines.append("")
        if not isinstance(rec, dict):
            lines.append("not started")
            lines.append("")
            continue
        lines.append("status: %s" % rec.get("status"))
        if "gate_pass" in rec:
            lines.append("gate_pass: %s" % rec.get("gate_pass"))
        if rec.get("error"):
            lines.append("error: %s" % rec["error"])
        for case_id, crec in (rec.get("cases") or {}).items():
            lines.append("")
            lines.append("### %s" % case_id)
            mand = crec.get("mandatory")
            if mand:
                lines.append("mandatory pass: %s"
                             % mand.get("pass"))
                for k, v in mand.get("items", {}).items():
                    lines.append("- %s: %s" % (k, v))
            if "completion_conditions" in rec:
                for k, v in rec["completion_conditions"].items():
                    lines.append("- %s: %s" % (k, v))
        lines.append("")
    with open(REPORT_PATH, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


LOCK_PATH = os.path.join(HERE,
                         "g03diff_gd2b_bii_runner.lock")


def _acquire_lock():
    """Exclusive single-instance lock for the runner's parent
    commands: the results / manifest documents have exactly
    one writer at a time.

    EVP-470 R2-C: the lock is an fcntl.flock() on the lock
    file, held on an open file descriptor for the holder's
    whole lifetime. The previous O_CREAT|O_EXCL form created
    the file and wrote the holder PID in two separate
    operations, leaving a race window in which a second
    invocation could read the still-empty file, mistake it
    for a stale lock, delete it, and run concurrently.
    flock() is atomic, and the kernel releases it when the
    holder dies, so a dead holder's lock never needs a
    takeover decision. The holder's PID is still written into
    the file (after the lock is held) for diagnosis. On
    release the lock FILE is not deleted (deleting it would
    let a later opener lock a fresh inode while an earlier
    holder still holds the unlinked one)."""
    import fcntl
    fd = os.open(LOCK_PATH, os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        holder = None
        try:
            holder = load_json(LOCK_PATH).get("pid")
        except Exception:  # noqa: BLE001 - unreadable lock
            holder = None
        os.close(fd)
        raise StageFail(
            "another runner invocation (pid %s) holds the "
            "runner lock; refusing to start" % holder)
    os.lseek(fd, 0, os.SEEK_SET)
    os.ftruncate(fd, 0)
    os.write(fd, canonical_bytes(
        {"pid": os.getpid(), "started_at": _now_iso()}))
    return fd


def _release_lock(fd):
    import fcntl
    try:
        fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)
    # the lock file itself is NOT removed on release
    # (EVP-470 R2-C)


def main(argv):
    if len(argv) >= 2 and argv[1] == "_child":
        return _child_main(argv[1:])
    if len(argv) != 2:
        print("usage: g03diff_gd2b_bii_run.py "
              "prestart|stage-s|stage-m|stage-l")
        return 2
    cmd = argv[1]
    if cmd not in ("prestart", "stage-s", "stage-m", "stage-l"):
        print("unknown command: %s" % cmd)
        return 2
    try:
        lock_fd = _acquire_lock()
    except StageFail as exc:
        print("runner refused: %s" % exc)
        return 1
    try:
        if cmd == "prestart":
            return cmd_prestart()
        if cmd == "stage-s":
            return cmd_stage("BIi-S")
        if cmd == "stage-m":
            return cmd_stage("BIi-M")
        return cmd_stage("BIi-L")
    finally:
        _release_lock(lock_fd)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
