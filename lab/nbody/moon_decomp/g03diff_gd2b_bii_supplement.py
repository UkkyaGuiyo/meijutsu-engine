# -*- coding: utf-8 -*-
"""G03-DIFF GD-2b B-ii LIMITED SUPPLEMENT runner (EVP-481,
revised under EVP-482).

Purpose
-------
The formal B-ii integration (parent run_id
7b073c7a9bbdeadd36f9d132ea0e6721005c63c0b3829028aace07eb3e52b80b)
was accepted numerically by E.L.I.S. in EVP-480, with two
evidence-completeness items left open:

  * F480-1: the linked-control comparison for B2-1e-09@I-M was
    never executed, because the frozen case table's
    linked_control_cases does not list that case (a
    specification v6 section 3.4 / case-table inconsistency,
    confirmed by the F480 investigation).
  * F480-2: parts of the section 4.3 evidence were not
    preserved by the formal run -- the S/M multiprecision
    reference state samples, the full per-method reference
    error indicators, the BIi-L M1/H1 state samples, and the
    BIi-L accepted/rejected step statistics (the unit output
    files were consumed by the parent after reading).

E.L.I.S. ruled in EVP/1-20261211-481-R (ACCEPT_WITH_
CONDITIONS) that these are closed by a LIMITED SUPPLEMENT:
48 execution units that re-acquire exactly the missing
evidence under the same computation conditions, recorded as
a SEPARATE evidence set under a new supplement_run_id. The
parent run's numerical results are not re-run, not modified
and not re-judged by this runner; the supplement's measured
values are never presented as values obtained in the parent
run (EVP-481 section 6).

Revision under EVP-482 (LIMITED_SUPPLEMENT_SOURCE_AUDIT,
REVISE)
------------------------------------------------------------
The 48-unit plan and the error-metric definitions were
accepted (PASS). Five findings on THIS runner's execution
management were raised and are addressed here:

  * F482-1 (manifest finalization and authorization): the
    manifest is now FINALIZED before authorization -- built
    deterministically (no wall-clock time, PID or monotonic
    probe values enter its identity), saved to
    g03diff_gd2b_bii_supplement_manifest.json by the
    `finalize` command, and its file SHA-256 IS the
    supplement_run_id. The `run` command loads the finalized
    manifest from disk and never rebuilds or alters it (no
    post-hoc fields are added); authorization lives in a
    separate file and is checked against the finalized
    file's hash, the scope text, and the verdict file itself
    (existence, SHA-256, and the verdict ID appearing in the
    verdict text), mirroring the formal runner's
    check_authorization.
  * F482-2 (source / environment identity): verify_static
    now also checks the approved runner and the dedicated
    RHS against the parent manifest's sources_under_audit,
    this supplement runner against the finalized manifest,
    the 22 fixed inputs against BOTH manifests, the initial
    state / GM provenance sources via the approved runner's
    _verify_provenance_sources, and the execution
    environment against the parent run's record and the
    supplement manifest's record (environment_matches;
    agreement is a run precondition).
  * F482-3 (evidence preservation, monitoring, recovery):
    the approved _run_unit consumes the child's argument /
    output / log files on success, so this runner carries a
    supplement-local watchdog variant (see the section
    below) that places those files inside the unit's own
    evidence directory and keeps them on success AND on
    failure, returns the child's full output document (ok /
    meta / payload / error), persists the running PGID and
    leader start time into the supplement's own run_state
    record, blocks later starts while a STOP_UNCONFIRMED
    group is unresolved, and takes the formal runner's
    single-instance lock so a supplement run and a formal
    run never proceed concurrently.
  * F482-4 (input validation, stopping, completion): every
    unit's payload is validated as it finishes (sample
    count present and equal to the expectation -- an
    unknown count stops the run; A1 route status must be
    the normal-completion status; a two-arm payload must
    report success; all sample values must be present and
    finite) and the unit record is persisted immediately.
    The mandatory reference self-checks of a case are
    evaluated as soon as that case's reference units are
    complete, before any later unit starts. A stage-deadline
    StageFail stops the loop like any other failure. The
    run is COMPLETED only after the recomputation and the
    comparison have both finished; a failure anywhere --
    including inside the recomputation -- still leaves a
    results record and an evidence manifest behind.
  * F482-5 (comparison precision, per-sample indicators):
    multiprecision quantities (the reference self
    differences, the identification floor, D_nonlinear) are
    compared in multiprecision, never through float64; the
    float64 aggregates remain as separate comparison items.
    Boolean comparisons no longer equate an absent value
    (None / UNKNOWN) with False. The recomputation now also
    records the per-sample-time delta-lambda series of each
    method (sample time, unit, computation method), formed
    from the acquired state samples by the same
    core.delta_lambda_arcsec the formal judge_global uses.

Revision under EVP-483 (LIMITED_SUPPLEMENT_SOURCE_REAUDIT,
REVISE)
------------------------------------------------------------
F482-1 was accepted (PASS, with the operator cross-check
condition maintained). Five residual findings are addressed
here, all inside this runner and its manifest handling:

  * F483-1 (finalized environment / finalized plan): the
    environment verification now checks the FINALIZED
    manifest's environment record directly when a finalized
    manifest is in play (previously a freshly built
    manifest's environment was compared, so the authorized
    document's record never entered the check), and
    execute_plan receives the finalized manifest's unit list
    instead of regenerating the plan (the full-agreement
    check against build_unit_plan() is kept).
  * F483-2 (watchdog semantics): the supplement monitoring
    loop is now a direct port of the approved _run_unit
    poll loop -- effective deadline
    D_effective = min(t0 + cap, D_stage), SIGTERM at
    D_effective - 180 s, SIGKILL after the 60 s grace,
    stop-confirmation window until the effective deadline,
    the single-acquisition confirmation instant, the
    three-state termination record, and the
    deadline-exceeded judgement are the approved ones,
    unchanged. The previous variant called two functions
    that do not exist in the approved module and had
    simplified the deadline and confirmation rules; that
    variant is gone. The remaining differences from the
    approved _run_unit are enumerated exactly at
    _run_unit_supp.
  * F483-3 (cross-run recovery): before any child is
    started, under the shared lock, every existing
    supplement run is checked: a STOP_UNCONFIRMED record
    blocks until resolved through clear-stop (now itself
    under the shared lock, with the resolution reflected
    in that run's evidence manifest); a RUNNING record
    whose parent is gone is recovered (its recorded group
    confirmed gone, or terminated through the approved
    _terminate_group) before a start is allowed; a corrupt
    or unreadable state record blocks; an unresolved stop
    record on the formal side blocks as well.
  * F483-4 (completion and report): render_report uses
    the actual judge_global schema (groups / 
    dlambda_max_abs_err_arcsec); COMPLETED is recorded
    only after the comparison file, the report and the
    evidence manifest have all been written; a validation
    or preservation exception is recorded as an incomplete
    run instead of leaving the results at RUNNING; and the
    recomputed existing mandatory judgements (the formal
    judge_global pass and the reference self-checks, per
    case, evaluated at the reference gate and again after
    the recomputation) stop the run when they fail -- a
    mere numerical difference from the parent record is
    still not a failure.
  * F483-5 (comparison precision and coverage): the
    multiprecision comparison now works at 200 digits,
    the approved helpers' working precision (a 1e-80
    difference is classified differs); the S/M two-arm
    improvement ratios and the BIi-L D_21 maxima and
    201-sample series are compared again (the parent
    record DOES preserve the series); delta-lambda series
    are recorded for the A2 routes as well, and for BIi-L
    each method's own delta-lambda values are recorded
    with the reference fields null (no reference exists
    for BIi-L; no error and no judgement is formed from
    them, and BIi-L reference accuracy remains
    NOT_ASSESSABLE).

Authorization state
-------------------
EVP-481 authorized: creation of this runner, the supplement
manifest design, and isolated mock / regression tests.
EVP-482 authorized the limited correction implemented by
this revision and further isolated tests. Neither verdict
authorized the supplementary integration itself. The `run`
command therefore refuses to execute any unit until a
separate limited authorization for the supplement exists
(see check_supplement_authorization); the parent run's
authorization JSON (EVP-479) is never reused here.

Reuse, not modification
-----------------------
The approved formal runner g03diff_gd2b_bii_run.py is NOT
modified. This runner imports it and reuses:

  * its child unit entry points (the units are executed by
    the approved runner's own _child_main in child
    processes, launched with the same command form as the
    approved _start_child),
  * its fixed-input verification (FIXED_HASHES, 22 inputs),
  * its environment capture / matching and provenance
    re-verification,
  * its multiprecision record helpers (_mp_arr, _mp_matrix,
    _mp_delta_self, _mp_dmax, _mp_d_nonlinear,
    _identification_mp, _validate_ref_inputs),
  * its process-group observation helpers
    (_group_live_members, _proc_start_time) and its
    single-instance lock (_acquire_lock / _release_lock),
  * g03diff_gd2b_run.judge_global / d_quantities and
    g03diff_gd2b_core.group_rms_errors /
    delta_lambda_arcsec for the recomputation, so the
    supplement's recomputed quantities are formed by the
    same code that formed the parent record.

The monitoring loop itself is a supplement-local variant
(F482-3); its differences from the approved _run_unit are
enumerated at _run_unit_supp. The deadline clock, the stop
timings (SIGTERM at deadline - 180 s, SIGKILL after a 60 s
grace, confirmation window until the deadline), the caps
(single-run 3,600 s, reference 1,800 s, stage 21,600 s) and
the process-identity checks are the approved ones,
unchanged.

What this runner adds is only: supplement unit selection
(the 48-unit plan), preservation of every unit's child
files / output / watch under supplement/<supplement_
run_id>/units/ (nothing is deleted, on success or on
failure), per-unit validation and completion gating, the
section 4.3 recomputation from the preserved samples, and
the comparison against the parent record.

Thresholds are unchanged: no formal pass/fail bound is
altered, and the comparison with the parent record sets NO
new scientific threshold -- a difference is recorded with
its size, unit, and impact, never rounded away and never
retried into agreement (EVP-481 section 6).
"""

import ast
import contextlib
import hashlib
import inspect
import json
import math
import os
import signal
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import g03diff_gd2b_bii_run as bii_run      # approved runner
import g03diff_gd2b_run as run              # judge / D code
import g03diff_gd2b_core as core            # group RMS errors
import g03diff_gd2b_gate as gate            # reference checks
import g03diff_gd2b_bii_rhs as bii_rhs      # decimal case table

SELF_PATH = os.path.abspath(__file__)
SUPPLEMENT_AUTH_PATH = os.path.join(
    HERE, "g03diff_gd2b_bii_supplement_authorization.json")
DRAFT_MANIFEST_PATH = os.path.join(
    HERE, "g03diff_gd2b_bii_supplement_manifest_draft.json")
FINALIZED_MANIFEST_PATH = os.path.join(
    HERE, "g03diff_gd2b_bii_supplement_manifest.json")
SUPPLEMENT_ROOT = os.path.join(HERE, "supplement")

# Parent run identity (EVP-479 authorization, EVP-480
# result audit). The parent manifest file's SHA-256 IS the
# parent run_id by the formal runner's construction.
PARENT_RUN_ID = ("7b073c7a9bbdeadd36f9d132ea0e6721005c63c0b"
                 "3829028aace07eb3e52b80b")
PARENT_RESULTS_SHA256 = ("111be69802941e2a6296fb5e3aab52e01685"
                         "58dbe747f08623d786b7b0f61e10")
PARENT_AUTHORIZATION_VERDICT = "EVP/1-20261211-479-R"

SUPPLEMENT_SCOPE = (
    "B-ii limited supplement (F480-1 linked-control "
    "B2-1e-09@I-M; F480-2 evidence completion: S/M "
    "multiprecision references, S/M two-arm state samples, "
    "BIi-L A1 state samples and step statistics, BIi-L "
    "two-arm state samples) under "
    "G03_DIFF_BII_FORMAL_SPEC_v6 + "
    "G03_DIFF_BII_FORMAL_SPEC_v6_ADDENDUM_EVP477 (limited "
    "addendum, EVP/1-20261211-477)")

# Monitoring caps: the formal runner's section 5 values,
# read from the approved module so they cannot drift.
SINGLE_RUN_LIMIT_S = bii_run.SINGLE_RUN_LIMIT_S      # 3600
REFERENCE_LIMIT_S = bii_run.REFERENCE_LIMIT_S        # 1800
STAGE_LIMIT_S = bii_run.STAGE_LIMIT_S                # 21600

# Watchdog timing constants of the supplement-local
# monitoring variant: the approved runner's values, read
# from the approved module at import. They are module-level
# names here only so the isolated regression tests can
# shorten them in-process; the production values are the
# approved ones and are never changed on disk.
WD_DELTA_MARGIN_S = bii_run.DELTA_MARGIN_S           # 180
WD_TERM_GRACE_S = bii_run.TERM_GRACE_S               # 60
WD_POLL_INTERVAL_S = bii_run.POLL_INTERVAL_S         # 5
# Short aliases used by the monitoring loop below (the
# same values; the WD_ names are the canonical ones).
DELTA_MARGIN_S = WD_DELTA_MARGIN_S
TERM_GRACE_S = WD_TERM_GRACE_S
POLL_INTERVAL_S = WD_POLL_INTERVAL_S

SM_CASES = ("B2-1e-06@I-S", "B2-1e-09@I-S", "B2-1e-12@I-S",
            "B2-1e-06@I-M", "B2-1e-09@I-M", "B2-1e-12@I-M")
L_CASE = "B2-1e-09@I-L"

# The reference variants of the formal run (the approved
# runner's _refs_for_case): main (dps 80, tol 1e-40),
# digits check (dps 120, tol 1e-40), setting check
# (dps 120, tol 1e-50) -- read from the approved module's
# constants, not re-typed.
REF_VARIANTS = (
    ("main", bii_run.DPS_REF_MAIN, bii_run.TOL_REF_MAIN),
    ("digits", bii_run.DPS_REF_CHECK, bii_run.TOL_REF_MAIN),
    ("setting", bii_run.DPS_REF_CHECK, bii_run.TOL_REF_CHECK))

GROUPS = ("base_r", "base_u", "delta_r", "delta_u")
_GROUP_SLICE = {"base_r": slice(0, 3), "base_u": slice(3, 6),
                "delta_r": slice(6, 9), "delta_u": slice(9, 12)}
_GROUP_SCALE_NAME = {
    "base_r": "a (orbit scale, SCALES_BASE[0])",
    "base_u": "S_u (orbit scale, SCALES_BASE[1])",
    "delta_r": "S_delta_r (case table)",
    "delta_u": "S_delta_u (case table)"}

# Environment fields that legitimately change between
# captures and therefore never enter any identity: the
# approved environment_matches excludes exactly these from
# its comparison, and the supplement manifest records the
# environment WITHOUT them (F482-1 / F482-2).
ENV_VOLATILE_FIELDS = ("pid", "monotonic_probe",
                       "process_liveness_check")


class SupplementError(Exception):
    """A supplement-side stop: identity mismatch, invalid
    reference set, or an execution stop. The evidence
    gathered so far is preserved before this propagates."""


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


def _stage_of(case_id):
    return "BIi-" + case_id.rsplit("@I-", 1)[1]


def _sample_count(case_id):
    doc = bii_run._doc_f()
    case_f = bii_run._case_f(doc, case_id)
    return len(bii_run._sample_times(case_f))


# ----------------------------------------------------------------------
# the 48-unit supplement plan (EVP-481 section 4.2 / 9)
# ----------------------------------------------------------------------

def build_unit_plan():
    """The 48 supplement execution units, in execution
    order. Each entry: unit_id, group (A-E), purpose, kind
    (the approved runner's child unit kind), args (exactly
    the args the child unit receives), cap_s (the section 5
    cap that applies), expected_samples (where the unit
    returns per-sample records)."""
    plan = []
    # A. S/M multiprecision references: 36 units. For each
    # of the 6 S/M cases, reference (3) and the variational
    # reference at the formal run's three settings each.
    for case_id in SM_CASES:
        n = _sample_count(case_id)
        for kind in ("ref3", "refvar"):
            for name, dps, tol in REF_VARIANTS:
                plan.append({
                    "unit_id": "A-%s-%s-%s" % (kind, case_id,
                                               name),
                    "group": "A",
                    "purpose": ("F480-2 (i): re-acquire the "
                                "multiprecision reference "
                                "state samples (%s, %s "
                                "setting) for %s; all samples "
                                "preserved as multiprecision "
                                "strings"
                                % (kind, name, case_id)),
                    "kind": kind,
                    "args": {"case_id": case_id, "dps": dps,
                             "tol_exp": tol,
                             "cost_cap_s": REFERENCE_LIMIT_S},
                    "cap_s": REFERENCE_LIMIT_S,
                    "expected_samples": n})
    # B. S/M two-arm contrast: 6 units. The formal run kept
    # only the judgment; base / delta are re-acquired and
    # preserved in full.
    for case_id in SM_CASES:
        plan.append({
            "unit_id": "B-twoarm-%s" % case_id,
            "group": "B",
            "purpose": ("F480-2 (ii): re-acquire the two-arm "
                        "contrast state samples (base and "
                        "delta preserved) for %s" % case_id),
            "kind": "two_arm",
            "args": {"case_id": case_id},
            "cap_s": SINGLE_RUN_LIMIT_S,
            "expected_samples": _sample_count(case_id)})
    # C. BIi-L A1 state samples and step statistics: 3
    # units, the formal stage's (setting, route) triples,
    # each ONE continuous integration over the whole grid
    # (no per-period restart -- the child unit's own form).
    for setting, route in (("M", 1), ("M", 2), ("H", 1)):
        plan.append({
            "unit_id": "C-a1-%s-setting%s-route%d"
                       % (L_CASE, setting, route),
            "group": "C",
            "purpose": ("F480-2 (iii)/(iv): re-acquire the "
                        "BIi-L A1 state samples and the full "
                        "step statistics for setting %s, "
                        "route %d (the _unit_a1 record is "
                        "preserved entire)"
                        % (setting, route)),
            "kind": "a1",
            "args": {"case_id": L_CASE, "setting": setting,
                     "routes": [route]},
            "cap_s": SINGLE_RUN_LIMIT_S,
            "expected_samples": _sample_count(L_CASE)})
    # D. BIi-L two-arm contrast: 2 units (settings M / H),
    # state samples preserved.
    for setting in ("M", "H"):
        plan.append({
            "unit_id": "D-twoarm-%s-setting%s" % (L_CASE,
                                                  setting),
            "group": "D",
            "purpose": ("F480-2: re-acquire the BIi-L "
                        "two-arm contrast state samples at "
                        "setting %s so the setting-change "
                        "spread can be recomputed from "
                        "preserved states" % setting),
            "kind": "two_arm",
            "args": {"case_id": L_CASE, "setting": setting},
            "cap_s": SINGLE_RUN_LIMIT_S,
            "expected_samples": _sample_count(L_CASE)})
    # E. The F480-1 linked-control unit, registered
    # EXACTLY as E.L.I.S. specified in EVP-481 section 3.1
    # (the frozen case table is not modified; the unit is
    # registered in this supplement's own manifest).
    plan.append({
        "unit_id": "E-linked-B2-1e-09@I-M",
        "group": "E",
        "purpose": "F480-1 missing linked-control comparison",
        "kind": "a1",
        "args": {"case_id": "B2-1e-09@I-M", "setting": "M",
                 "mode": "link", "routes": [1]},
        "expected_periods": 5,
        "expected_samples": 41,
        "cap_s": 3600})
    return plan


# ----------------------------------------------------------------------
# static verification (no unit is executed)
# ----------------------------------------------------------------------

def check_parent_identity():
    """The parent run's evidence files are exactly the
    authorized ones (hashes measured, never assumed)."""
    problems = []
    got_r = bii_run.sha256_file(bii_run.RESULTS_PATH)
    if got_r != PARENT_RESULTS_SHA256:
        problems.append("parent results hash mismatch: "
                        "%s != %s" % (got_r,
                                      PARENT_RESULTS_SHA256))
    got_m = bii_run.sha256_file(bii_run.MANIFEST_PATH)
    if got_m != PARENT_RUN_ID:
        problems.append("parent manifest hash (= run_id) "
                        "mismatch: %s != %s"
                        % (got_m, PARENT_RUN_ID))
    return problems


def load_parent_manifest():
    """The parent run's pre-start manifest, loaded after
    the identity check (read-only)."""
    problems = check_parent_identity()
    if problems:
        raise SupplementError("parent identity check "
                              "failed: " + "; ".join(problems))
    return bii_run.load_json(bii_run.MANIFEST_PATH)


def check_unit_a1_accepts_e_unit():
    """Static confirmation that the approved runner's
    _unit_a1 accepts the F480-1 linked-control unit
    specification of EVP-481 section 3.1: it reads exactly
    the keys case_id / setting / mode / routes, requires
    exactly one route, and passes mode through to
    _canonical_record; and the formal runner itself already
    invoked _unit_a1 with mode 'link' for the linked-control
    cases of the frozen case table (the _case_sm call), so
    'link' is an accepted mode of the approved code path.
    Returns a list of problems (empty when accepted)."""
    problems = []
    e_args = {"case_id": "B2-1e-09@I-M", "setting": "M",
              "mode": "link", "routes": [1]}
    src = inspect.getsource(bii_run._unit_a1)
    for key in ("case_id", "setting", "mode", "routes"):
        if ('args["%s"]' % key) not in src \
                and ("args.get(\"%s\"" % key) not in src \
                and ("args.get('%s'" % key) not in src:
            problems.append("_unit_a1 does not read args "
                            "key %r" % key)
    tree = ast.parse(src)
    found_len_check = False
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare) \
                and isinstance(node.left, ast.Call) \
                and isinstance(node.left.func, ast.Name) \
                and node.left.func.id == "len":
            found_len_check = True
    if not found_len_check:
        problems.append("_unit_a1: the exactly-one-route "
                        "length check was not found")
    if len(e_args["routes"]) != 1:
        problems.append("E unit: routes must hold exactly "
                        "one route")
    extra = set(e_args) - {"case_id", "setting", "mode",
                           "routes"}
    if extra:
        problems.append("E unit: unexpected args keys %s"
                        % sorted(extra))
    runner_src = inspect.getsource(bii_run)
    if '"mode": "link"' not in runner_src:
        problems.append("the approved runner's own "
                        "linked-control invocation "
                        "(mode 'link') was not found")
    # the case itself: registered in the frozen case table
    # with 5 periods / 41 sample times, and NOT in
    # linked_control_cases (the F480-1 finding itself).
    doc = bii_run._doc_f()
    case_f = bii_run._case_f(doc, "B2-1e-09@I-M")
    if int(case_f["n_periods"]) != 5:
        problems.append("B2-1e-09@I-M: n_periods is %s, "
                        "expected 5" % case_f["n_periods"])
    if _sample_count("B2-1e-09@I-M") != 41:
        problems.append("B2-1e-09@I-M: sample count is not "
                        "41")
    if "B2-1e-09@I-M" in doc["linked_control_cases"]:
        problems.append("B2-1e-09@I-M is unexpectedly "
                        "present in linked_control_cases "
                        "(the F480-1 premise changed)")
    if "B2-1e-09@I-S" not in doc["linked_control_cases"]:
        problems.append("B2-1e-09@I-S missing from "
                        "linked_control_cases (the formal "
                        "run's linked record premise changed)")
    return problems


# ----------------------------------------------------------------------
# identity verification (F482-2)
# ----------------------------------------------------------------------

def _file_hash_problem(path, expected, label):
    """One file-identity check: None when the file at path
    hashes to expected, otherwise a problem string. Factored
    to take the path explicitly so the regression tests can
    exercise the rejection branch on a tampered COPY without
    touching the real file."""
    if not os.path.exists(path):
        return "%s: file missing (%s)" % (label, path)
    got = bii_run.sha256_file(path)
    if got != expected:
        return "%s: hash mismatch (%s != %s)" \
            % (label, got, expected)
    return None


def _fixed_inputs_mapping():
    """The 22 fixed inputs as the manifests record them:
    basename -> pinned SHA-256."""
    return {os.path.basename(p): h
            for p, h in bii_run.FIXED_HASHES.items()}


def _environment_problems(parent_env, supp_env):
    """The F482-2 environment agreement checks, as a pure
    function of the two records: both records must match the
    CURRENT environment (the approved environment_matches,
    which excludes the volatile fields), and the two records
    must agree with each other on every non-volatile field.
    Returns a list of problems."""
    problems = []
    for label, saved in (("parent run", parent_env),
                         ("supplement manifest", supp_env)):
        if not isinstance(saved, dict) or not saved:
            problems.append("environment record of the %s "
                            "is missing or empty" % label)
            continue
        for d in bii_run.environment_matches(saved):
            problems.append("environment (%s): %s"
                            % (label, d))
    if isinstance(parent_env, dict) \
            and isinstance(supp_env, dict):
        keys = (set(parent_env) | set(supp_env)) \
            - set(ENV_VOLATILE_FIELDS)
        for key in sorted(keys):
            if parent_env.get(key) != supp_env.get(key):
                problems.append(
                    "environment records disagree on %s: "
                    "parent=%r supplement=%r"
                    % (key, parent_env.get(key),
                       supp_env.get(key)))
    return problems


def verify_identity(finalized=None):
    """The F482-2 identity checks (no unit is executed):

      * the approved runner and the dedicated RHS, as they
        currently lie on disk, against the parent manifest's
        sources_under_audit;
      * the 22 fixed inputs against BOTH the parent manifest
        and the supplement manifest (and, through
        verify_fixed_hashes, against the approved runner's
        own pins);
      * the initial-state / GM provenance sources, via the
        approved runner's _verify_provenance_sources against
        the parent manifest;
      * the execution environment: the parent run's record
        and the supplement manifest's record must both match
        the current environment and each other. When a
        finalized manifest is in play, the FINALIZED
        manifest's environment record is the one checked
        (F483-1: the authorized document's record, not a
        freshly built one);
      * when a finalized supplement manifest is given (or
        the finalized file exists and is loaded by the
        caller), this supplement runner against the
        finalized manifest's recorded hash, and the
        finalized manifest's unit plan / fixed inputs /
        parent identity against the live values.

    Returns a list of problems (empty when all agree)."""
    problems = []
    parent_man = load_parent_manifest()
    # approved sources against the parent manifest
    sua = parent_man.get("sources_under_audit", {})
    for path, label in ((bii_run.SELF_PATH,
                         "approved runner"),
                        (bii_run.RHS_PATH, "dedicated RHS")):
        base = os.path.basename(path)
        expected = sua.get(base)
        if expected is None:
            problems.append("parent manifest has no "
                            "sources_under_audit entry for %s"
                            % base)
            continue
        p = _file_hash_problem(path, expected, label)
        if p:
            problems.append(p)
    # fixed inputs against both manifests
    mapping = _fixed_inputs_mapping()
    if parent_man.get("fixed_inputs") != mapping:
        problems.append("parent manifest fixed_inputs do "
                        "not equal the approved runner's 22 "
                        "pinned hashes")
    supp_man = build_manifest()
    if supp_man["fixed_inputs"] != mapping:
        problems.append("supplement manifest fixed_inputs "
                        "do not equal the 22 pinned hashes")
    # provenance sources (initial state / GM)
    try:
        bii_run._verify_provenance_sources(parent_man)
    except bii_run.StageFail as exc:
        problems.append("provenance: %s" % exc)
    # environment agreement (F483-1: when a finalized
    # manifest is in play, ITS environment record is
    # checked directly -- that is the document the
    # authorization binds to)
    if finalized is not None:
        supp_env = finalized.get("environment")
    else:
        supp_env = supp_man["environment"]
    problems += _environment_problems(
        parent_man.get("environment"), supp_env)
    # the finalized manifest, when one is in play
    if finalized is not None:
        rec = finalized.get("supplement_runner", {})
        if rec.get("sha256") != bii_run.sha256_file(SELF_PATH):
            problems.append("finalized manifest: the "
                            "supplement runner's recorded "
                            "hash does not match the current "
                            "supplement runner file")
        if finalized.get("fixed_inputs") != mapping:
            problems.append("finalized manifest: "
                            "fixed_inputs differ from the 22 "
                            "pinned hashes")
        if finalized.get("execution_units") \
                != build_unit_plan():
            problems.append("finalized manifest: the unit "
                            "plan differs from this runner's "
                            "build_unit_plan()")
        if finalized.get("parent_run_id") != PARENT_RUN_ID \
                or finalized.get("parent_results_sha256") \
                != PARENT_RESULTS_SHA256:
            problems.append("finalized manifest: the parent "
                            "identity fields differ from the "
                            "authorized parent run")
        if finalized.get("approved_runner", {}).get(
                "sha256") != bii_run.sha256_file(
                bii_run.SELF_PATH):
            problems.append("finalized manifest: the "
                            "approved runner's recorded hash "
                            "does not match the current file")
    return problems


def verify_static(finalized=None):
    """All no-execution checks: the 22 fixed inputs, the
    parent identity, the E-unit acceptance, the plan shape,
    and the F482-2 identity verification. Returns
    (problems, facts)."""
    problems = []
    problems += ["fixed input: " + p
                 for p in bii_run.verify_fixed_hashes()]
    problems += check_parent_identity()
    problems += check_unit_a1_accepts_e_unit()
    problems += verify_identity(finalized=finalized)
    plan = build_unit_plan()
    if len(plan) != 48:
        problems.append("unit plan holds %d units, "
                        "expected 48" % len(plan))
    counts = {}
    for u in plan:
        counts[u["group"]] = counts.get(u["group"], 0) + 1
    for grp, want in (("A", 36), ("B", 6), ("C", 3),
                      ("D", 2), ("E", 1)):
        if counts.get(grp) != want:
            problems.append("unit plan group %s holds %s "
                            "units, expected %d"
                            % (grp, counts.get(grp), want))
    ids = [u["unit_id"] for u in plan]
    if len(set(ids)) != len(ids):
        problems.append("unit plan: duplicate unit_id")
    for u in plan:
        try:
            json.dumps(u)
        except (TypeError, ValueError) as exc:
            problems.append("unit %s is not JSON-"
                            "serializable: %s"
                            % (u["unit_id"], exc))
    facts = {"fixed_inputs": len(bii_run.FIXED_HASHES),
             "plan_units": len(plan),
             "plan_groups": counts}
    return problems, facts


# ----------------------------------------------------------------------
# supplement manifest (F482-1: deterministic, finalized)
# ----------------------------------------------------------------------

def _stable_environment():
    """The environment identity record: the approved
    capture_environment() WITHOUT the volatile fields (pid,
    monotonic probe, liveness check). Those fields
    legitimately change between captures; they never enter
    the manifest's identity, and agreement of the rest is
    re-verified at run time (F482-2)."""
    env = bii_run.capture_environment()
    return {k: v for k, v in env.items()
            if k not in ENV_VOLATILE_FIELDS}


def build_manifest():
    """The supplement manifest, in its finalized form. The
    document is DETERMINISTIC: two builds in the same
    environment are byte-identical, because no wall-clock
    time, PID or monotonic observation enters it. Its
    SHA-256 over the canonical bytes is the
    supplement_run_id; the manifest therefore does NOT
    carry its own hash, and the authorization state is
    managed in the separate authorization file (the
    NOT_AUTHORIZED block below records the state at
    finalization time, as EVP-482 permits)."""
    fixed = _fixed_inputs_mapping()
    auth = {
        "status": "NOT_AUTHORIZED",
        "note": ("state at manifest finalization: "
                 "EVP/1-20261211-481-R authorized the "
                 "creation of the supplement runner, the "
                 "supplement manifest design and isolated "
                 "mock / regression tests only, and "
                 "EVP/1-20261211-482-R authorized this "
                 "limited correction; the supplementary "
                 "integration itself is NOT_AUTHORIZED and "
                 "requires a separate limited authorization, "
                 "recorded in the separate authorization "
                 "file and checked against this finalized "
                 "manifest's SHA-256. The parent run's "
                 "authorization (%s) applies to the parent "
                 "run only and is not reused."
                 % PARENT_AUTHORIZATION_VERDICT),
        "parent_authorization_reused": False}
    man = {
        "kind": "G03-DIFF GD-2b B-ii limited supplement "
                "manifest",
        "specification": ("G03_DIFF_BII_FORMAL_SPEC_v6 + "
                          "G03_DIFF_BII_FORMAL_SPEC_v6_"
                          "ADDENDUM_EVP477"),
        "purpose": {
            "F480-1": ("the linked-control comparison for "
                       "B2-1e-09@I-M, missing from the "
                       "formal run because the frozen case "
                       "table's linked_control_cases does "
                       "not list it"),
            "F480-2": ("the section 4.3 evidence the "
                       "formal run did not preserve: S/M "
                       "multiprecision reference state "
                       "samples, the full per-method "
                       "reference error indicators, BIi-L "
                       "M1/H1 state samples, BIi-L step "
                       "statistics, and the S/M and BIi-L "
                       "two-arm state samples"),
            "form": ("a separate evidence set under a new "
                     "supplement_run_id; the parent run's "
                     "results are neither re-run nor "
                     "modified, and supplement values are "
                     "never presented as parent-run values")},
        "parent_run_id": PARENT_RUN_ID,
        "parent_results_sha256": PARENT_RESULTS_SHA256,
        "parent_manifest_sha256": PARENT_RUN_ID,
        "supplement_runner": {
            "file": os.path.basename(SELF_PATH),
            "sha256": bii_run.sha256_file(SELF_PATH)},
        "approved_runner": {
            "file": "g03diff_gd2b_bii_run.py",
            "sha256": bii_run.sha256_file(bii_run.SELF_PATH),
            "note": ("reused by import (child units, "
                     "fixed-input verification, environment "
                     "and provenance checks, multiprecision "
                     "helpers, process observation, the "
                     "single-instance lock); not modified. "
                     "The monitoring loop is the supplement-"
                     "local variant of F482-3 (see "
                     "_run_unit_supp); the approved "
                     "_run_unit itself is not called, "
                     "because it consumes the child's "
                     "files on success")},
        "fixed_inputs": fixed,
        "execution_units": build_unit_plan(),
        "environment": _stable_environment(),
        "environment_note": (
            "the volatile fields (pid, monotonic probe, "
            "process liveness check) are excluded from this "
            "record and from the manifest's identity; "
            "agreement of the remaining fields with the "
            "parent run's record and with the execution "
            "environment is a run precondition, verified "
            "through the approved environment_matches "
            "(F482-2)"),
        "monitoring": {
            "single_run_limit_s": SINGLE_RUN_LIMIT_S,
            "reference_limit_s": REFERENCE_LIMIT_S,
            "stage_limit_s": STAGE_LIMIT_S,
            "clock": ("CLOCK_MONOTONIC via time.monotonic "
                      "(the approved watchdog's deadline "
                      "clock)")},
        "evidence_layout": {
            "root": "supplement/<supplement_run_id>/",
            "files": ["manifest.json", "authorization.json",
                      "results.json", "run_state.json",
                      "evidence_manifest.json",
                      "comparison_with_original.json",
                      "report.md", "units/"],
            "units": ("units/<unit_id>/ holds args.json, "
                      "output.json (the unit payload, "
                      "preserved verbatim), watch.json (the "
                      "watchdog record), log.txt, and the "
                      "child's own files child_args.json / "
                      "child_output.json / child_log.txt, "
                      "kept on success and on failure; "
                      "nothing is deleted, so every "
                      "aggregated value can be traced back "
                      "to the raw unit output")},
        "authorization": auth,
        "supplement_run_id_rule": (
            "the supplement_run_id is the SHA-256 of the "
            "finalized manifest FILE (the canonical bytes "
            "written by the finalize command to "
            "g03diff_gd2b_bii_supplement_manifest.json). "
            "The run command loads that file, derives the "
            "run_id from its bytes, and never rebuilds or "
            "modifies the manifest")}
    return man


def manifest_run_id(man):
    """The run_id a manifest document WOULD have if
    finalized as-is: the SHA-256 of its canonical bytes.
    For a finalized manifest this equals the file hash."""
    return hashlib.sha256(
        bii_run.canonical_bytes(man)).hexdigest()


def finalize_manifest(path=FINALIZED_MANIFEST_PATH):
    """F482-1 step 1-2: build the manifest deterministically
    and save it as the finalized manifest file. Returns
    (path, supplement_run_id). The file's SHA-256 IS the
    supplement_run_id."""
    man = build_manifest()
    with open(path, "wb") as fh:
        fh.write(bii_run.canonical_bytes(man))
    return path, bii_run.sha256_file(path)


def load_finalized_manifest(path=FINALIZED_MANIFEST_PATH):
    """Load the finalized manifest file and derive the
    supplement_run_id from its BYTES. Raises SupplementError
    when the file is absent or its content is not the
    canonical form (a hand-edited finalized manifest is not
    the document that was finalized). Returns
    (man, supplement_run_id)."""
    if not os.path.exists(path):
        raise SupplementError(
            "no finalized supplement manifest (%s); run the "
            "finalize command first (F482-1)"
            % os.path.basename(path))
    run_id = bii_run.sha256_file(path)
    man = bii_run.load_json(path)
    if manifest_run_id(man) != run_id:
        raise SupplementError(
            "the finalized manifest file is not in "
            "canonical form (its content re-serializes to a "
            "different hash); re-finalize it (F482-1)")
    return man, run_id


def check_supplement_authorization(man, run_id,
                                   auth_path=None,
                                   base_dir=None):
    """The supplement's own authorization gate, mirroring
    the formal runner's check_authorization strictness and
    bound to the FINALIZED manifest: authorized must be the
    JSON boolean true; the scope must match; the recorded
    manifest hash must equal the finalized file's SHA-256
    (the supplement_run_id); and the verdict file itself is
    fixed and verified -- it must exist, its SHA-256 must
    match, and the verdict ID recorded in the authorization
    must actually appear in the verdict text, so the
    authorization corresponds to the verdict document, not
    only to its identifier string (F482-1). Returns
    (ok, record_or_reason). The parent run's authorization
    file is never consulted here."""
    if auth_path is None:
        auth_path = SUPPLEMENT_AUTH_PATH
    if base_dir is None:
        base_dir = HERE
    if not os.path.exists(auth_path):
        return False, ("no supplement authorization file "
                       "(%s); the supplementary integration "
                       "is NOT_AUTHORIZED (EVP-481)"
                       % os.path.basename(auth_path))
    try:
        doc = bii_run.load_json(auth_path)
    except Exception as exc:  # noqa: BLE001
        return False, "supplement authorization unreadable: " \
            "%s" % exc
    if not bii_run.is_strict_true(doc.get("authorized")):
        return False, ("supplement authorization: "
                       "'authorized' is not strictly true")
    if not isinstance(doc.get("verdict"), str) \
            or not doc["verdict"]:
        return False, ("supplement authorization: 'verdict' "
                       "missing")
    if doc.get("scope") != SUPPLEMENT_SCOPE:
        return False, ("supplement authorization: scope "
                       "mismatch")
    if doc.get("manifest_sha256") != run_id:
        return False, ("supplement authorization: manifest "
                       "hash mismatch (the authorization "
                       "does not name the finalized "
                       "manifest's SHA-256)")
    vf = doc.get("verdict_file")
    if not isinstance(vf, str) or not vf:
        return False, ("supplement authorization: no "
                       "verdict_file")
    vf_path = os.path.normpath(os.path.join(base_dir, vf))
    if not os.path.exists(vf_path):
        return False, ("supplement authorization: verdict "
                       "file missing")
    if bii_run.sha256_file(vf_path) \
            != doc.get("verdict_file_sha256"):
        return False, ("supplement authorization: verdict "
                       "file hash mismatch")
    with open(vf_path, encoding="utf-8") as fh:
        verdict_text = fh.read()
    if doc["verdict"] not in verdict_text:
        return False, ("supplement authorization: the "
                       "verdict ID %s does not appear in "
                       "the verdict file; the authorization "
                       "does not correspond to the verdict "
                       "text" % doc["verdict"])
    return True, doc


# ----------------------------------------------------------------------
# parent record access (read-only, identity-checked)
# ----------------------------------------------------------------------

def load_parent_results():
    """Load the parent run's results document after
    verifying its SHA-256 against the authorized value.
    The file is only read, never written."""
    problems = check_parent_identity()
    if problems:
        raise SupplementError("parent identity check "
                              "failed: " + "; ".join(problems))
    return bii_run.load_json(bii_run.RESULTS_PATH)


def parent_case_record(parent, case_id):
    return parent["stages"][_stage_of(case_id)]["cases"][case_id]


# ----------------------------------------------------------------------
# section 4.3 recomputation
# ----------------------------------------------------------------------

def group_metrics(num, ref, case_f):
    """Per-group error indicators of num against ref (both
    (n, 12) sample arrays), specification v6 section 4.3
    form: the group RMS (the same core.group_rms_errors
    the formal judgment uses) AND, as separate items, the
    Frobenius norm and the maximum absolute error. All
    values are dimensionless: each group's components are
    normalised by that group's scale (scales4: a, S_u,
    S_delta_r, S_delta_u) before aggregation; aggregation
    is over all sample times and the group's 3 components.
    """
    num = np.asarray(num, dtype=float)
    ref = np.asarray(ref, dtype=float)
    scales = run.scales4(case_f)
    g = core.group_rms_errors(num, ref, scales)
    diff = num - ref
    out = {}
    for i, name in enumerate(GROUPS):
        sl = _GROUP_SLICE[name]
        scale = float(scales[i])
        nd = diff[:, sl] / scale
        out[name] = {
            "rms_max": float(np.max(g[name])),
            "rms_endpoint": float(g[name][-1]),
            "frobenius": float(np.sqrt(np.sum(nd ** 2))),
            "max_abs": float(np.max(np.abs(nd))),
            "normalization": {
                "scale": _GROUP_SCALE_NAME[name],
                "scale_value": scale,
                "aggregation": ("all sample times x the "
                                "group's 3 components, "
                                "after per-component "
                                "normalisation by the "
                                "group scale")}}
    out["definitions"] = {
        "rms": ("per sample, the RMS over the group's 3 "
                "normalised components; rms_max is its "
                "maximum over samples (the formal judgment "
                "form)"),
        "frobenius": ("sqrt of the sum, over all samples "
                      "and the group's 3 components, of "
                      "the squared normalised error"),
        "max_abs": ("the maximum absolute normalised "
                    "component error over all samples")}
    return out


def dlambda_series(num, base_ref, delta_ref, case_f):
    """The per-sample-time delta-lambda series (F482-5):
    for each sample time, the numerical delta-lambda, the
    reference delta-lambda and their absolute difference,
    computed by the SAME core.delta_lambda_arcsec the
    formal runner's judge_global uses (the judge retains
    only the maximum; this series retains every sample).
    Formed from already-acquired state samples -- no
    additional integration."""
    num = np.asarray(num, dtype=float)
    base_ref = np.asarray(base_ref, dtype=float)
    delta_ref = np.asarray(delta_ref, dtype=float)
    ts = bii_run._sample_times(case_f)
    samples = []
    worst = 0.0
    for j in range(num.shape[0]):
        dl_num = core.delta_lambda_arcsec(
            num[j, 0:3], num[j, 6:9], run.EPS_RAD)
        dl_ref = core.delta_lambda_arcsec(
            base_ref[j, 0:3], delta_ref[j, 0:3], run.EPS_RAD)
        err = abs(float(dl_num) - float(dl_ref))
        worst = max(worst, err)
        samples.append({
            "index": j,
            "t_days": float(ts[j]),
            "dlambda_num_arcsec": float(dl_num),
            "dlambda_ref_arcsec": float(dl_ref),
            "abs_err_arcsec": err})
    return {
        "unit": "arcsec",
        "time_unit": "day",
        "method": ("core.delta_lambda_arcsec applied per "
                   "sample to (base_r, delta_r) of the "
                   "numerical samples and of the reference "
                   "(3) samples; abs_err = |dlambda_num - "
                   "dlambda_ref| -- the judge_global "
                   "computation, retained per sample "
                   "(F482-5)"),
        "max_abs_err_arcsec": worst,
        "samples": samples}


def dlambda_series_unreferenced(num, case_f):
    """The per-sample-time delta-lambda VALUES of one
    method's own samples, with NO reference (F483-5):
    for BIi-L no reference (3) is taken, so no reference
    delta-lambda and no error can be formed; those fields
    are recorded as null, never filled in. The values
    themselves are computed by the same
    core.delta_lambda_arcsec from the acquired state
    samples -- no additional integration. The series
    forms no judgement: BIi-L reference accuracy remains
    NOT_ASSESSABLE, exactly as in the formal record."""
    num = np.asarray(num, dtype=float)
    ts = bii_run._sample_times(case_f)
    samples = []
    for j in range(num.shape[0]):
        dl_num = core.delta_lambda_arcsec(
            num[j, 0:3], num[j, 6:9], run.EPS_RAD)
        samples.append({
            "index": j,
            "t_days": float(ts[j]),
            "dlambda_num_arcsec": float(dl_num),
            "dlambda_ref_arcsec": None,
            "abs_err_arcsec": None})
    return {
        "unit": "arcsec",
        "time_unit": "day",
        "method": ("core.delta_lambda_arcsec applied per "
                   "sample to (base_r, delta_r) of the "
                   "method's own samples; no reference "
                   "exists for BIi-L, so the reference "
                   "value and the error are null "
                   "(F483-5)"),
        "reference": None,
        "max_abs_err_arcsec": None,
        "judgment_impact": ("none: the series records the "
                            "method's own delta-lambda "
                            "values only; it forms no "
                            "error and no judgement, and "
                            "BIi-L reference accuracy "
                            "remains NOT_ASSESSABLE"),
        "samples": samples}


def _ref_scales(case_id):
    """The multiprecision scales of _refs_for_case,
    obtained the same way (the decimal case table)."""
    dec = bii_rhs.load_case_table_decimal()
    case_dec = None
    for c in dec["cases"]:
        if c["case_id"] == case_id:
            case_dec = c
    return {
        "S_delta_r": bii_rhs.decimal_to_mpf(
            case_dec["S_delta_r"]),
        "S_delta_u": bii_rhs.decimal_to_mpf(
            case_dec["S_delta_u"]),
        "a": bii_rhs.decimal_to_mpf(dec["orbit"]["a"]),
        "S_u": bii_rhs.decimal_to_mpf(dec["orbit"]["S_u"])}


def _selfcheck(rows_a, rows_b, scales, bound_m):
    """One reference self-difference check, the
    _refs_for_case form (multiprecision; criterion
    0.01 * bound_m, unchanged)."""
    from mpmath import mpf
    worst = bii_run._mp_delta_self(rows_a, rows_b,
                                   scales["S_delta_r"],
                                   scales["S_delta_u"])
    return {"self_diff_dimless_max": float(worst),
            "self_diff_dimless_max_mp": bii_run._mp_str(worst),
            "criterion": 0.01 * bound_m,
            "pass": bool(worst <= mpf(0.01 * bound_m)),
            "computation": "multiprecision subtraction of "
                           "the mpf responses (the "
                           "approved runner's "
                           "_mp_delta_self; supplement "
                           "recomputation)"}


def _reference_analysis(case_id, ref_payloads):
    """Validate one case's six reference payloads as a set
    and compute the reference self-checks, the
    identification floor and D_nonlinear. This is the
    mandatory gate evaluated as soon as a case's A units
    are complete (F482-4), and its result is reused by the
    recomputation. An invalid set raises (the approved
    runner's _validate_ref_inputs), which the caller treats
    as a stop. ref_payloads: {(kind, variant): payload}."""
    doc = bii_run._doc_f()
    case_f = bii_run._case_f(doc, case_id)
    n = len(bii_run._sample_times(case_f))
    scales = _ref_scales(case_id)
    ref3_raw = {}
    var_raw = {}
    ref_seconds = {"ref3": {}, "varmp": {}}
    for name, dps, tol in REF_VARIANTS:
        p3 = ref_payloads[("ref3", name)]
        pv = ref_payloads[("refvar", name)]
        ref3_raw[name] = p3["samples"]
        var_raw[name] = pv["samples"]
        ref_seconds["ref3"]["%s_dps%d_tol%d" % (name, dps, tol)] = \
            p3["seconds"]
        ref_seconds["varmp"]["%s_dps%d_tol%d" % (name, dps, tol)] = \
            pv["seconds"]
    # The approved runner's bulk boundary validation,
    # applied to the supplement's reference set as a set
    # (an invalid set raises and reaches nothing below).
    bii_run._validate_ref_inputs(case_id, n, ref3_raw,
                                 var_raw, scales)
    bound_m = doc["settings"]["M"]["rtol_delta"] \
        * doc["common"]["K_g"]
    ref3_mp = {name: bii_run._mp_matrix(ref3_raw[name],
                                        "delta")
               for name, _d, _t in REF_VARIANTS}
    var_mp = {name: bii_run._mp_matrix(var_raw[name], "z")
              for name, _d, _t in REF_VARIANTS}
    checks = {
        "ref3_self_digits": _selfcheck(ref3_mp["main"],
                                       ref3_mp["digits"],
                                       scales, bound_m),
        "ref3_self_integ": _selfcheck(ref3_mp["digits"],
                                      ref3_mp["setting"],
                                      scales, bound_m),
        "varmp_self_digits": _selfcheck(var_mp["main"],
                                        var_mp["digits"],
                                        scales, bound_m),
        "varmp_self_integ": _selfcheck(var_mp["digits"],
                                       var_mp["setting"],
                                       scales, bound_m)}
    pairs = [bii_run._mp_dmax(ref3_mp["main"],
                              ref3_mp["digits"],
                              scales["a"], scales["S_u"]),
             bii_run._mp_dmax(ref3_mp["digits"],
                              ref3_mp["setting"],
                              scales["a"], scales["S_u"]),
             bii_run._mp_dmax(var_mp["main"],
                              var_mp["digits"],
                              scales["a"], scales["S_u"]),
             bii_run._mp_dmax(var_mp["digits"],
                              var_mp["setting"],
                              scales["a"], scales["S_u"])]
    floor_r = max(p[0] for p in pairs)
    floor_u = max(p[1] for p in pairs)
    floor = {"r": float(floor_r), "u": float(floor_u),
             "r_mp": bii_run._mp_str(floor_r),
             "u_mp": bii_run._mp_str(floor_u),
             "definition": "max over both references' self "
                           "differences (digits and "
                           "integration setting directions), "
                           "D normalisation (a, S_u); "
                           "identifiable only above 10x "
                           "this floor (section 3.1); "
                           "computed in multiprecision"}
    d_nonlinear = bii_run._mp_d_nonlinear(
        ref3_mp["main"], var_mp["main"], scales["a"],
        scales["S_u"])
    identification = {
        "r": bii_run._identification_mp(
            d_nonlinear["D_r_max_mp"], floor["r_mp"]),
        "u": bii_run._identification_mp(
            d_nonlinear["D_u_max_mp"], floor["u_mp"]),
        "basis": "D > 10 * F in multiprecision "
                 "(section 3.1; the approved runner's "
                 "_identification_mp)"}
    return {"checks": checks, "seconds": ref_seconds,
            "floor": floor, "d_nonlinear": d_nonlinear,
            "identification": identification,
            "ref3_raw": ref3_raw, "var_raw": var_raw,
            "scales": scales, "case_f": case_f}


def recompute_sm_case(case_id, ref_payloads, two_payload,
                      parent_rec, analysis=None):
    """Recompute one S/M case's section 4.3 record from
    the supplement's preserved reference payloads and the
    parent run's preserved A1 / A2 samples.

    ref_payloads: {(kind, variant_name): payload} for the
    6 A units of this case. two_payload: the B unit
    payload. parent_rec: the parent results' case record
    (its method1_A1 / method2_A1 / A2 samples are the
    inputs; the A1 / A2 integrations are NOT re-run).
    analysis: the _reference_analysis result for this case
    (computed here when not supplied)."""
    if analysis is None:
        analysis = _reference_analysis(case_id, ref_payloads)
    case_f = analysis["case_f"]
    checks = analysis["checks"]
    floor = analysis["floor"]
    d_nonlinear = analysis["d_nonlinear"]
    identification = analysis["identification"]
    ref_seconds = analysis["seconds"]
    ref3_raw = analysis["ref3_raw"]
    var_raw = analysis["var_raw"]
    ref3_base = bii_run._mp_arr(ref3_raw["main"], "base")
    ref3_delta = bii_run._mp_arr(ref3_raw["main"], "delta")
    var_base = bii_run._mp_arr(var_raw["main"], "base")
    var_z = bii_run._mp_arr(var_raw["main"], "z")
    ref12_finite = np.concatenate([ref3_base, ref3_delta],
                                  axis=1)
    ref12_var = np.concatenate([var_base, var_z], axis=1)
    refs = {"ref3": {"base": ref3_base, "delta": ref3_delta},
            "varmp": {"base": var_base, "z": var_z},
            "checks": checks}
    m1 = np.asarray(parent_rec["method1_A1"]["samples"],
                    dtype=float)
    m2 = np.asarray(parent_rec["method2_A1"]["samples"],
                    dtype=float)
    judgment_m1 = run.judge_global(m1, ref3_base,
                                   ref3_delta, case_f, "M")
    d_rec = run.d_quantities(case_f, m1, m2, refs)
    d_rec["D_nonlinear"] = d_nonlinear
    d_rec["identification_floor"] = floor
    # Method (2): the two differences are kept DISTINCT.
    # Against the finite-response reference the difference
    # contains the physical nonlinear residual by
    # construction; against the variational reference it is
    # the method's numerical error (the d_quantities D_var
    # path). Neither is relabelled as the other.
    m2_vs_finite = group_metrics(m2, ref12_finite, case_f)
    m2_vs_finite["note"] = (
        "method (2) samples minus the finite-response "
        "reference (3): this difference CONTAINS the "
        "physical nonlinear residual D_nonlinear by "
        "construction and is not the integrator error")
    m2_vs_var = group_metrics(m2, ref12_var, case_f)
    m2_vs_var["note"] = (
        "method (2) samples minus the variational "
        "reference: the numerical error of method (2) "
        "against its own linear problem (the D_var "
        "comparison path)")
    # A2 controls: recomputed from the parent run's
    # preserved A2 samples against the supplement's
    # references. Control records only -- no new mandatory
    # pass/fail condition is introduced (EVP-481).
    a2_1 = np.asarray(
        parent_rec["method1_A2_control"]["samples"],
        dtype=float)
    a2_2 = np.asarray(
        parent_rec["method2_A2_control"]["samples"],
        dtype=float)
    a2_rec = {
        "control_record": True,
        "mandatory_gate": None,
        "note": ("A2 errors recomputed as control records "
                 "only; no new mandatory pass/fail "
                 "condition (EVP-481 section 4.4)"),
        "route1_vs_finite_reference": group_metrics(
            a2_1, ref12_finite, case_f),
        "route2_vs_variational_reference": group_metrics(
            a2_2, ref12_var, case_f)}
    # Two-arm contrast from the B unit's preserved
    # base / delta (the formal run kept only the judgment).
    two_rec = {k: v for k, v in two_payload.items()
               if k not in ("base", "delta")}
    dl_two = None
    if two_payload["success"]:
        num12 = np.concatenate(
            [np.asarray(two_payload["base"], dtype=float),
             np.asarray(two_payload["delta"], dtype=float)],
            axis=1)
        two_rec["judgment"] = run.judge_global(
            num12, ref3_base, ref3_delta, case_f, "M")
        imp = {}
        for grp in GROUPS:
            denom = judgment_m1["groups"][grp]["max"]
            imp[grp] = (two_rec["judgment"]["groups"][grp]
                        ["max"] / denom) if denom > 0 else None
        two_rec["error_ratio_vs_method1"] = imp
        two_rec["metrics_vs_ref3"] = group_metrics(
            num12, ref12_finite, case_f)
        dl_two = dlambda_series(num12, ref3_base,
                                ref3_delta, case_f)
    return {
        "case_id": case_id, "group": "B-ii",
        "interval": case_f["interval"],
        "references": {"checks": checks,
                       "seconds": ref_seconds},
        "reference_checks_pass":
            gate.reference_checks_pass(checks),
        "identification_floor": floor,
        "identification": identification,
        "judgment_vs_ref3_method1": judgment_m1,
        "method1_metrics_vs_ref3": group_metrics(
            m1, ref12_finite, case_f),
        "method2_errors": {
            "vs_finite_reference": m2_vs_finite,
            "vs_variational_reference": m2_vs_var},
        "A2_control": a2_rec,
        "D": d_rec,
        "two_arm": two_rec,
        "dlambda_series": {
            "method1": dlambda_series(m1, ref3_base,
                                      ref3_delta, case_f),
            "method2": dlambda_series(m2, ref3_base,
                                      ref3_delta, case_f),
            "a2_route1": dlambda_series(a2_1, ref3_base,
                                        ref3_delta, case_f),
            "a2_route2": dlambda_series(a2_2, ref3_base,
                                        ref3_delta, case_f),
            "two_arm": dl_two}}


def recompute_l_case(a1_payloads, two_payloads, parent_rec):
    """Recompute the BIi-L record from the C units' full
    _unit_a1 records and the D units' preserved two-arm
    samples. a1_payloads: {(setting, route): payload};
    two_payloads: {setting: payload}. The self-convergence
    and the setting-change spread are group-RMS maxima of
    the preserved states (the formal stage's conv_max
    form); D_21 is recomputed by run.d_quantities from
    the preserved M1 samples, giving the full 201-sample
    series the formal record could not be re-derived
    from. Reference accuracy remains NOT_ASSESSABLE for
    BIi-L (no reference (3) is taken), exactly as in the
    formal record. Each method's own per-sample
    delta-lambda values are recorded from the acquired
    state samples (F483-5), with the reference value and
    the error null: no reference delta-lambda exists for
    BIi-L, so no error series can be formed."""
    doc = bii_run._doc_f()
    case_f = bii_run._case_f(doc, L_CASE)
    chains = {}
    for (setting, route), payload in a1_payloads.items():
        rec = payload["route%d" % route]
        chains[(setting, route)] = rec
    m1 = np.asarray(chains[("M", 1)]["samples"], dtype=float)
    m2 = np.asarray(chains[("M", 2)]["samples"], dtype=float)
    h1 = np.asarray(chains[("H", 1)]["samples"], dtype=float)
    sc = run.scales4(case_f)

    def conv_max(x, y):
        g = core.group_rms_errors(x, y, sc)
        return {name: float(np.max(g[name]))
                for name in GROUPS}

    self_conv = conv_max(m1, h1)
    d = run.d_quantities(case_f, m1, m2,
                         {"ref3": None, "varmp": None,
                          "checks": {}})
    ta = {}
    for setting, payload in two_payloads.items():
        ta[setting] = np.concatenate(
            [np.asarray(payload["base"], dtype=float),
             np.asarray(payload["delta"], dtype=float)],
            axis=1)
    spread = conv_max(ta["M"], ta["H"])
    steps = {}
    for (setting, route), rec in chains.items():
        steps["setting%s_route%d" % (setting, route)] = {
            "status": rec["status"],
            "stop_reason": rec["stop_reason"],
            "n_accept": rec["n_accept"],
            "n_reject": rec["n_reject"],
            "n_rhs": rec["n_rhs"],
            "wall_s": rec["wall_s"],
            "note": ("the full per-step records "
                     "(steps_accepted / steps_rejected) "
                     "are preserved entire in the unit's "
                     "output.json under supplement/"
                     "<supplement_run_id>/units/")}
    return {
        "case_id": L_CASE, "group": "B-ii",
        "interval": "I-L",
        "reference_accuracy": "NOT_ASSESSABLE (no "
                              "reference (3) for BIi-L; "
                              "the supplement does not "
                              "change this)",
        "self_convergence_M1_vs_H1": self_conv,
        "two_arm_setting_change_spread": spread,
        "D": d,
        "dlambda_series": {
            "method1_M1": dlambda_series_unreferenced(
                m1, case_f),
            "method2_M1": dlambda_series_unreferenced(
                m2, case_f),
            "method1_H1": dlambda_series_unreferenced(
                h1, case_f),
            "two_arm_M": dlambda_series_unreferenced(
                ta["M"], case_f),
            "two_arm_H": dlambda_series_unreferenced(
                ta["H"], case_f)},
        "step_statistics": steps,
        "unit_statuses": {
            "method1_A1_M1": chains[("M", 1)]["status"],
            "method2_A1_M1": chains[("M", 2)]["status"],
            "method1_A1_H1": chains[("H", 1)]["status"]}}


def process_e_unit(payload, parent):
    """The F480-1 linked-control record for
    B2-1e-09@I-M. There is no parent counterpart -- that
    absence is the item being closed -- so nothing is
    compared; the record is preserved and its shape is
    validated against the EVP-481 specification (5
    periods, 41 samples)."""
    rec = payload["route1"]
    n = len(rec["samples"])
    return {
        "case_id": "B2-1e-09@I-M",
        "purpose": "F480-1 missing linked-control "
                   "comparison",
        "linked_A1": rec,
        "samples": n,
        "expected_samples": 41,
        "expected_periods": 5,
        "sample_count_matches": bool(n == 41),
        "status": rec["status"],
        "parent_counterpart": None,
        "note": ("no parent-run counterpart exists (the "
                 "frozen case table's linked_control_"
                 "cases does not list B2-1e-09@I-M); this "
                 "record is newly acquired supplement "
                 "evidence, not a recovered parent value")}


# ----------------------------------------------------------------------
# comparison with the parent run's record
# ----------------------------------------------------------------------

def _cmp_scalar(a, b):
    """Compare two scalars for equality -- as floats and,
    when either side carries a multiprecision string, in
    multiprecision (F482-5: a difference of 1e-30 on the
    value 1 must not vanish in float64). The float64
    aggregate comparison is kept as its own item; the
    multiprecision comparison is the one that decides
    exactness for the *_mp fields. The multiprecision
    comparison works at 200 digits (F483-5), the approved
    helpers' working precision. A difference is
    recorded, never a pass/fail: the supplement is a
    separate measurement under the same conditions, and
    no new equality threshold is introduced (EVP-481)."""
    def _as_float(x):
        if x is None:
            return None
        if isinstance(x, str):
            try:
                return float(x)
            except ValueError:
                return "TEXT"
        return float(x)

    out = {}
    fa, fb = _as_float(a), _as_float(b)
    if fa == "TEXT" or fb == "TEXT":
        # a non-numeric string (e.g. a computation note):
        # compared as text, never forced through float
        out["text"] = {"kind": "exact"} if a == b else {
            "kind": "differs", "value_supplement": a,
            "value_parent": b}
        return out
    if fa is None or fb is None:
        out["float64"] = {"kind": "not_comparable",
                          "note": "missing on one side"}
    elif fa == fb:
        out["float64"] = {"kind": "exact"}
    else:
        out["float64"] = {"kind": "differs",
                          "value_supplement": fa,
                          "value_parent": fb,
                          "abs_diff": abs(fa - fb)}
    if isinstance(a, str) or isinstance(b, str):
        from mpmath import mp, mpf
        # F483-5: the comparison works at 200 digits, the
        # approved multiprecision helpers' working
        # precision (_mp_matrix / _validate_ref_inputs use
        # mp.workdps(200)); the parent record's strings
        # carry 125 significant digits, and a 50-digit
        # comparison misclassified a 1e-80 difference as
        # exact.
        with _mp_work(mp, 200):
            va = mpf(a) if a is not None else None
            vb = mpf(b) if b is not None else None
            if va is None or vb is None:
                out["multiprecision"] = {
                    "kind": "not_comparable",
                    "note": "missing on one side"}
            elif va == vb:
                out["multiprecision"] = {"kind": "exact"}
            else:
                out["multiprecision"] = {
                    "kind": "differs",
                    "value_supplement": str(va),
                    "value_parent": str(vb),
                    "abs_diff_mp": str(abs(va - vb))}
    return out


@contextlib.contextmanager
def _mp_work(mp_mod, dps):
    prev = mp_mod.dps
    mp_mod.dps = dps
    try:
        yield
    finally:
        mp_mod.dps = prev


def _cmp_bool(a, b):
    """Compare two booleans under the house rule that
    UNKNOWN (None) is never conflated with False (F482-5):
    None matches only None; a None on exactly one side is
    not_comparable, recorded as such."""
    if a is None and b is None:
        return {"kind": "both_unknown"}
    if a is None or b is None:
        return {"kind": "not_comparable",
                "value_supplement": a,
                "value_parent": b,
                "note": "UNKNOWN (None) is not False; "
                        "the two are distinguished, not "
                        "conflated (F482-5)"}
    return {"kind": "exact"} if a == b else {
        "kind": "differs", "value_supplement": a,
        "value_parent": b}


def _cmp_dict(supp, parent, prefix=""):
    out = {}
    if not isinstance(supp, dict) \
            or not isinstance(parent, dict):
        return out
    for key in sorted(set(supp) | set(parent)):
        path = prefix + key
        if key not in supp or key not in parent:
            out[path] = {"kind": "only_in_one",
                         "in_supplement": key in supp,
                         "in_parent": key in parent}
            continue
        a, b = supp[key], parent[key]
        if isinstance(a, bool) or isinstance(b, bool):
            out[path] = _cmp_bool(a, b)
        elif isinstance(a, (int, float, str)) \
                and isinstance(b, (int, float, str)):
            out[path] = _cmp_scalar(a, b)
        elif isinstance(a, dict) and isinstance(b, dict):
            out.update(_cmp_dict(a, b, prefix=path + "."))
        elif isinstance(a, list) and isinstance(b, list):
            if len(a) != len(b):
                out[path] = {"kind": "length_differs",
                             "len_supplement": len(a),
                             "len_parent": len(b)}
            elif len(a) == 0:
                out[path] = {"kind": "exact"}
            elif isinstance(a[0], (int, float)) \
                    and isinstance(b[0], (int, float)):
                arr_a = np.asarray(a, dtype=float)
                arr_b = np.asarray(b, dtype=float)
                d = float(np.max(np.abs(arr_a - arr_b)))
                out[path] = {"kind": "exact" if d == 0.0
                             else "differs",
                             "max_abs_diff": d}
            else:
                out[path] = {"kind": "length_matches",
                             "len": len(a)}
        else:
            out[path] = {"kind": "type_differs"}
    return out


def build_comparison(supplement_cases, parent):
    """Field-by-field comparison of the recomputed
    supplement values against the parent run's recorded
    values. Scalar aggregates are compared numerically;
    the multiprecision-carrying fields are compared in
    multiprecision (F482-5); sample arrays are compared by
    their maximum absolute difference. Differences are
    recorded with values and units -- never rounded away,
    never retried until they agree (EVP-481 comparison
    rules)."""
    comp = {"rule": ("comparison is descriptive: exact / "
                     "differs with the recorded "
                     "difference; a numerical difference "
                     "is not by itself a failure (no new "
                     "threshold is introduced), and "
                     "supplement values are never "
                     "presented as parent-run values "
                     "(EVP-481). Fields the parent run "
                     "did not preserve at all are listed "
                     "under absent_in_parent, which is "
                     "the F480-2 gap itself."),
            "cases": {}}
    for case_id, rec in supplement_cases.items():
        parent_rec = parent_case_record(parent, case_id)
        entry = {}
        if "references" in rec:
            checks_parent = parent_rec["references"]["checks"]
            entry["reference_checks"] = {}
            for name in ("ref3_self_digits",
                         "ref3_self_integ",
                         "varmp_self_digits",
                         "varmp_self_integ"):
                entry["reference_checks"][name] = {
                    "self_diff_dimless_max":
                        _cmp_scalar(
                            rec["references"]["checks"][name]
                            ["self_diff_dimless_max"],
                            checks_parent[name]
                            ["self_diff_dimless_max"]),
                    "self_diff_dimless_max_mp":
                        _cmp_scalar(
                            rec["references"]["checks"][name]
                            ["self_diff_dimless_max_mp"],
                            checks_parent[name]
                            .get("self_diff_dimless_max_mp")),
                    "pass": _cmp_bool(
                        rec["references"]["checks"][name]
                        ["pass"],
                        checks_parent[name]["pass"])}
            entry["reference_seconds_note"] = (
                "reference seconds are a new measurement's "
                "cost, not a quantity to equal the "
                "parent's; they are recorded in the "
                "supplement results, not compared")
            entry["judgment_vs_ref3_method1"] = _cmp_dict(
                rec["judgment_vs_ref3_method1"],
                parent_rec["judgment_vs_ref3"])
            # F483-5: the two-arm improvement ratios are
            # compared as well (they were dropped from the
            # comparison in the EVP-483 submission; the
            # parent record preserves them).
            two_s = rec.get("two_arm") or {}
            two_p = parent_rec.get("two_arm") or {}
            entry["two_arm"] = {
                "success": _cmp_bool(two_s.get("success"),
                                     two_p.get("success")),
                "error_ratio_vs_method1": _cmp_dict(
                    two_s.get("error_ratio_vs_method1")
                    or {},
                    two_p.get("error_ratio_vs_method1")
                    or {})}
            if two_s.get("judgment") is not None \
                    and two_p.get("judgment") is not None:
                entry["two_arm"]["judgment"] = _cmp_dict(
                    two_s["judgment"], two_p["judgment"])
            entry["dlambda_series"] = {
                "unit": "arcsec",
                "methods_recorded": sorted(
                    k for k, v in
                    rec["dlambda_series"].items()
                    if v is not None),
                "note": ("the per-sample delta-lambda "
                         "series (methods (1), (2), the "
                         "A2 routes and the two-arm "
                         "contrast) are recorded in the "
                         "supplement results; the parent "
                         "record retains only the "
                         "judgement maximum "
                         "(dlambda_max_abs_err_arcsec, "
                         "compared under "
                         "judgment_vs_ref3_method1). The "
                         "series is new supplement "
                         "evidence (F480-2); it changes "
                         "no judgement (F483-5)")}
            d_parent = parent_rec["D"]
            entry["D"] = {}
            for key in ("D_var", "D_21"):
                entry["D"][key] = _cmp_dict(rec["D"][key],
                                            d_parent[key])
            entry["D"]["D_nonlinear"] = _cmp_dict(
                rec["D"]["D_nonlinear"],
                d_parent["D_nonlinear"])
            entry["D"]["D_nonlinear_mp"] = {
                "D_r_max_mp": _cmp_scalar(
                    rec["D"]["D_nonlinear"]["D_r_max_mp"],
                    d_parent["D_nonlinear"].get("D_r_max_mp")),
                "D_u_max_mp": _cmp_scalar(
                    rec["D"]["D_nonlinear"]["D_u_max_mp"],
                    d_parent["D_nonlinear"].get("D_u_max_mp"))}
            entry["identification_floor"] = {
                "r": _cmp_scalar(rec["identification_floor"]
                                 ["r"],
                                 d_parent["identification_"
                                          "floor"]["r"]),
                "u": _cmp_scalar(rec["identification_floor"]
                                 ["u"],
                                 d_parent["identification_"
                                          "floor"]["u"]),
                "r_mp": _cmp_scalar(
                    rec["identification_floor"]["r_mp"],
                    d_parent["identification_floor"]
                    .get("r_mp")),
                "u_mp": _cmp_scalar(
                    rec["identification_floor"]["u_mp"],
                    d_parent["identification_floor"]
                    .get("u_mp"))}
            if d_parent.get("identification") is not None:
                entry["identification"] = _cmp_dict(
                    rec["identification"],
                    d_parent["identification"])
            else:
                entry["identification"] = {
                    "kind": "absent_in_parent",
                    "value_supplement": rec["identification"],
                    "note": ("the parent record carries "
                             "no per-case identification "
                             "dict (the verdicts were "
                             "recorded at stage level); "
                             "the supplement's per-case "
                             "identification is new "
                             "evidence, recorded, not "
                             "compared")}
            entry["absent_in_parent"] = [
                "references' full multiprecision sample "
                "sets (the parent run preserved only the "
                "self-check aggregates)",
                "method1 / method2 Frobenius and "
                "max-absolute-error indicators (section "
                "4.3, not in the parent record)",
                "method (2) error indicators against the "
                "finite-response reference (not in the "
                "parent record)",
                "A2 error indicators (the parent record "
                "keeps only the A2 samples)",
                "two_arm base / delta state samples "
                "(the parent record keeps only the "
                "two-arm judgment)",
                "the per-sample delta-lambda series "
                "(the parent record keeps only the "
                "judgment maximum)"]
        else:
            entry["self_convergence_M1_vs_H1"] = _cmp_dict(
                rec["self_convergence_M1_vs_H1"],
                parent_rec["self_convergence_M1_vs_H1"])
            entry["two_arm_setting_change_spread"] = \
                _cmp_dict(
                    rec["two_arm_setting_change_spread"],
                    parent_rec["two_arm_setting_change_"
                               "spread"])
            # F483-5: the BIi-L D_21 maxima AND the full
            # 201-sample series are compared -- the
            # parent record DOES preserve D_r_series /
            # D_u_series (201 points each); an earlier
            # version of this comparison wrongly listed
            # the series as absent in the parent.
            entry["D"] = {
                "D_21": _cmp_dict(rec["D"]["D_21"],
                                  parent_rec["D"]["D_21"]),
                "note": ("D_var and D_nonlinear are not "
                         "compared for BIi-L: without a "
                         "reference (3) the supplement's "
                         "values are NOT_ASSESSABLE "
                         "(None), as in the formal "
                         "record's own construction")}
            entry["dlambda_series"] = {
                "unit": "arcsec",
                "methods_recorded": sorted(
                    rec["dlambda_series"].keys()),
                "reference": None,
                "note": ("each method's own per-sample "
                         "delta-lambda values are "
                         "recorded in the supplement "
                         "results (F483-5); no reference "
                         "exists for BIi-L, so the "
                         "reference value and the error "
                         "are null, no judgement is "
                         "formed from the series, and "
                         "BIi-L reference accuracy "
                         "remains NOT_ASSESSABLE")}
            entry["absent_in_parent"] = [
                "BIi-L M1 / H1 full A1 records (status, "
                "samples, step statistics); the parent "
                "record keeps statuses and the conv_max "
                "aggregates only",
                "BIi-L two-arm state samples (the parent "
                "record keeps only the spread aggregate)"]
        comp["cases"][case_id] = entry
    return comp


# ----------------------------------------------------------------------
# the supplement-local monitoring loop (F482-3, rewritten
# under F483-2)
#
# The loop below is a direct port of the approved
# _run_unit's poll loop: the effective deadline
# (D_effective = min(t0 + cap, D_stage)), the stop
# timings (SIGTERM at D_effective - DELTA_MARGIN_S,
# SIGKILL after TERM_GRACE_S, the stop-confirmation
# window until D_effective itself), guarantee G2's
# two-part confirmation (leader reaped AND no live group
# member observed), the single-acquisition confirmation
# instant, the three-state termination record, the
# deadline-exceeded judgement at confirmation, and the
# watch field names are the approved implementation's,
# copied without redesign. (The EVP-482 variant, which
# simplified the deadline and confirmation rules and
# called two helper functions that do not exist in the
# approved module, was removed under EVP-483 F483-2.)
#
# The differences from the approved _run_unit are
# EXACTLY these:
#
#   (1) child file placement: the child's args / output /
#       log live in the supplement's per-unit evidence
#       directory (units/<unit_id>/child_args.json,
#       child_output.json, child_log.txt), not under the
#       moon_decomp directory root, so the approved
#       runner's namespace and the parent run's evidence
#       are untouched;
#   (2) no deletion: the approved _run_unit deletes the
#       child's args / output / log files after a
#       successful read (the F480-2 mechanism); the
#       supplement keeps them on success AND on failure,
#       and additionally returns the child's complete
#       document set (ok / meta / payload / error) to the
#       caller -- attached to the raised exception on
#       failure -- so the executor can preserve the
#       evidence verbatim;
#   (3) running-record destination: the live PGID and
#       the leader's /proc start time are persisted to
#       the supplement's own run_state.json (with the
#       unit's terminal state after it ends, and the
#       STOP_UNCONFIRMED record on an unconfirmed stop),
#       not into the formal results document;
#   (4) pre-start block: before a unit starts, an
#       unresolved STOP_UNCONFIRMED in the supplement's
#       own run_state refuses the start (the approved
#       runner gates through its stage records and its
#       next-start recovery; the supplement's cross-run
#       gate is _cross_run_blockers);
#   (5) child launch: _start_child_supp mirrors the
#       approved _start_child (same command form -- the
#       approved runner's own file with its _child entry
#       point, start_new_session, stdout and stderr to
#       the log file); the args file is written by the
#       loop itself, as in the approved _run_unit;
#   (6) unit cap: the approved callers pass cap_s to
#       _run_unit; here the executor passes only the
#       stage deadline, and the loop selects the same
#       values itself (REFERENCE_LIMIT_S for ref3 /
#       refvar, SINGLE_RUN_LIMIT_S otherwise).
#
# The stage deadline arrives as an absolute monotonic
# instant, as the approved callers pass it. The
# single-instance lock is the approved runner's own
# (bii_run._acquire_lock), shared with the formal
# runner, and is taken by the run command, as in the
# approved runner.
# ----------------------------------------------------------------------

def _load_run_state(run_dir):
    path = os.path.join(run_dir, "run_state.json")
    if os.path.exists(path):
        return bii_run.load_json(path)
    return None


def _save_run_state(run_dir, state):
    bii_run.save_json_atomic(
        os.path.join(run_dir, "run_state.json"), state)


def _clear_stop_unconfirmed(run_dir):
    """The operator-confirmed resolution path for a
    persisted STOP_UNCONFIRMED: verify from the recorded
    PGID that the process group is in fact gone (the
    approved _group_live_members), and only then clear
    the block. Returns (ok, reason)."""
    state = _load_run_state(run_dir)
    if not state or state.get("state") \
            != "STOP_UNCONFIRMED":
        return False, ("no STOP_UNCONFIRMED record in %s"
                       % run_dir)
    watch = state.get("stop_unconfirmed") or {}
    pgid = watch.get("pgid")
    if pgid is None:
        return False, ("the STOP_UNCONFIRMED record has "
                       "no PGID to verify against")
    members = bii_run._group_live_members(int(pgid))
    if members is None:
        return False, ("the process group %s cannot be "
                       "observed; the block is kept"
                       % pgid)
    if members:
        return False, ("the process group %s still has "
                       "live members %s; the block is kept"
                       % (pgid, members))
    state["state"] = "STOP_RESOLVED"
    state["stop_resolution"] = {
        "pgid": int(pgid),
        "live_members_at_resolution": [],
        "note": ("the recorded process group was "
                 "confirmed gone through the approved "
                 "_group_live_members before the block "
                 "was cleared")}
    _save_run_state(run_dir, state)
    return True, ("STOP_UNCONFIRMED for PGID %s resolved: "
                  "the group is confirmed gone" % pgid)


def _formal_unresolved_problems(results_path=None):
    """Unresolved stop records on the FORMAL side
    (F483-3): the parent run's results are read (never
    written); a stage or pre-start record left RUNNING /
    STOP_UNCONFIRMED / PARENT_LOST, a unit whose
    termination was never confirmed, or a blocked
    recovery record each block a supplement start. An
    unreadable formal record blocks as well -- an
    unresolved formal stop must be excludable, not
    assumed away."""
    if results_path is None:
        results_path = bii_run.RESULTS_PATH
    if not os.path.exists(results_path):
        return ["the formal run's results record is "
                "missing; an unresolved formal stop "
                "cannot be excluded (F483-3)"]
    try:
        doc = bii_run.load_json(results_path)
    except Exception as exc:  # noqa: BLE001
        return ["the formal run's results record is "
                "unreadable (%s); an unresolved formal "
                "stop cannot be excluded (F483-3)" % exc]
    problems = []
    records = {}
    for name, rec in (doc.get("stages") or {}).items():
        records["stage %s" % name] = rec
    if isinstance(doc.get("prestart_record"), dict):
        records["the pre-start record"] = \
            doc["prestart_record"]
    for label, rec in records.items():
        if not isinstance(rec, dict):
            continue
        if rec.get("status") in ("RUNNING",
                                 "STOP_UNCONFIRMED",
                                 "PARENT_LOST"):
            problems.append(
                "the formal run has an unresolved "
                "record: %s is %s (F483-3)"
                % (label, rec.get("status")))
        for u in rec.get("units") or []:
            if isinstance(u, dict) \
                    and u.get("termination_confirmed") \
                    is not True \
                    and u.get(
                        "termination_confirmation_state") \
                    == "stop_unconfirmed":
                problems.append(
                    "the formal run has a unit whose "
                    "termination was never confirmed "
                    "(%s, pgid %s) (F483-3)"
                    % (label, u.get("pgid")))
    if (doc.get("recovery") or {}).get("blocked") is True:
        problems.append("the formal run's recovery "
                        "record is blocked (F483-3)")
    return problems


def _recover_stale_run(run_dir, state):
    """Recovery confirmation for one supplement run whose
    run_state says RUNNING (F483-3): the caller holds the
    shared lock, so the parent that wrote the record is
    gone (a live owner would hold the lock). The recorded
    group is observed through the approved
    _group_live_members; a surviving group is terminated
    through the approved _terminate_group (with its
    PGID-reuse identity check). On confirmation the
    resolution is recorded into the run's own run_state
    and its evidence manifest is refreshed. Returns
    (resolved, note)."""
    pgid = state.get("pgid")
    if pgid is None:
        return False, ("the RUNNING record has no PGID "
                       "to verify against")
    members = bii_run._group_live_members(int(pgid))
    if members is None:
        return False, ("the process group %s cannot be "
                       "observed; recovery is not "
                       "confirmed" % pgid)
    term_rec = None
    if members:
        term_rec = bii_run._terminate_group(
            int(pgid), state.get("child_start_time"))
        if term_rec.get("confirmed") is not True:
            return False, ("the recorded process group "
                           "%s could not be confirmed "
                           "gone" % pgid)
    state["state"] = "RECOVERED"
    state["recovery"] = {
        "checked_at": bii_run._now_iso(),
        "pgid": int(pgid),
        "live_members_at_check": members,
        "termination": term_rec,
        "note": ("the parent that started this run is "
                 "gone (the shared lock was free); the "
                 "recorded process group is confirmed "
                 "gone, so the run no longer blocks a "
                 "later start. The run itself remains "
                 "incomplete (F483-3)")}
    _save_run_state(run_dir, state)
    rp = os.path.join(run_dir, "results.json")
    results = None
    if os.path.exists(rp):
        try:
            results = bii_run.load_json(rp)
        except Exception:  # noqa: BLE001
            results = None
    _write_evidence_manifest(run_dir,
                             results or {"status": None})
    return True, ("the RUNNING record was recovered: "
                  "the recorded process group %s is "
                  "confirmed gone" % pgid)


def _one_run_blockers(run_dir):
    """The start gate for ONE existing supplement run
    (F483-3). The decision is taken from the run's own
    recovery record (_recovery_block): the same persisted
    run_state / results the status command reports are
    what refuse a start -- the recovery record is
    connected to the refusal decision, not a report
    alone. A normally finished or resolved run permits
    a start; STOP_UNCONFIRMED blocks until clear-stop
    records the resolution; RUNNING with a lost parent
    blocks until the recovery confirmation above; a
    corrupt or unreadable state record blocks."""
    try:
        block = _recovery_block(run_dir)
    except Exception as exc:  # noqa: BLE001
        return ["supplement run %s: the recovery record "
                "is unreadable (%s); a start is refused "
                "(F483-3)" % (run_dir, exc)]
    if block is None:
        return []
    state = block.get("run_state")
    results_status = block.get("results_status")
    if state is None:
        if results_status == "RUNNING":
            return ["supplement run %s: the results "
                    "record is RUNNING but no run_state "
                    "record exists; a live child cannot "
                    "be excluded, so a start is refused "
                    "(F483-3)" % run_dir]
        return []
    if not isinstance(state, dict):
        return ["supplement run %s: the run_state "
                "record is not an object; a start is "
                "refused (F483-3)" % run_dir]
    st = state.get("state")
    if st == "STOP_UNCONFIRMED":
        return ["supplement run %s: an unresolved "
                "STOP_UNCONFIRMED (PGID %s) blocks every "
                "later start until the resolution is "
                "recorded through clear-stop (F483-3)"
                % (run_dir, (state.get("stop_unconfirmed")
                             or {}).get("pgid"))]
    if st == "RUNNING":
        resolved, note = _recover_stale_run(run_dir,
                                            state)
        if resolved:
            return []
        return ["supplement run %s: %s (F483-3)"
                % (run_dir, note)]
    if st in ("UNIT_COMPLETED", "UNIT_FAILED",
              "STOP_RESOLVED", "RECOVERED"):
        return []
    return ["supplement run %s: the run_state holds "
            "the unknown state %r; a start is refused "
            "(F483-3)" % (run_dir, st)]


def _cross_run_blockers(root=None,
                        formal_results_path=None):
    """The cross-run start gate (F483-3), evaluated under
    the shared lock before any child is started: every
    existing supplement run must permit a new start, and
    the formal run must carry no unresolved stop record.
    Returns the list of blocking problems (empty when a
    start is permitted)."""
    if root is None:
        root = SUPPLEMENT_ROOT
    problems = []
    if os.path.isdir(root):
        for name in sorted(os.listdir(root)):
            run_dir = os.path.join(root, name)
            if os.path.isdir(run_dir):
                problems += _one_run_blockers(run_dir)
    problems += _formal_unresolved_problems(
        formal_results_path)
    return problems


def _start_child_supp(kind, args_path, out_path, log_path):
    """Launch one unit's child: the APPROVED runner's
    _child entry point, with the child's files inside the
    supplement's per-unit evidence directory. Mirrors the
    approved _start_child exactly (start_new_session,
    stdout and stderr to the log file); the caller writes
    the args file, as the approved _run_unit does."""
    logf = open(log_path, "wb")
    return subprocess.Popen(
        [sys.executable, bii_run.SELF_PATH, "_child",
         kind, args_path, out_path],
        stdout=logf, stderr=subprocess.STDOUT,
        start_new_session=True)


def _run_unit_supp(res, stage, kind, payload, deadline,
                   run_dir, unit_dir, tag):
    """The supplement-local monitoring loop (F483-2): the
    approved _run_unit's poll loop, ported unchanged in
    its deadline, stop and confirmation semantics, with
    the differences enumerated in the section header
    above (child files inside the unit's evidence
    directory and kept, the running record in the
    supplement's own run_state.json, the child's complete
    document set returned / attached). `deadline` is the
    stage deadline as an absolute monotonic instant, as
    the approved callers pass it; the unit cap is the
    approved callers' value for the kind. On success it
    returns (payload, watch, child_docs); on failure it
    raises the approved exceptions (UnitFail /
    StopUnconfirmed with .child_docs attached, StageFail).
    """
    os.makedirs(unit_dir, exist_ok=True)
    state = _load_run_state(run_dir)
    if state and state.get("state") == "STOP_UNCONFIRMED":
        raise bii_run.StageFail(
            "a previous supplement unit ended "
            "STOP_UNCONFIRMED (PGID %s); later units are "
            "blocked until the recorded process group is "
            "confirmed gone (F482-3 / F483-3)"
            % (state.get("stop_unconfirmed") or {})
            .get("pgid"), kind="stop_unconfirmed_block")
    cap_s = REFERENCE_LIMIT_S if kind in ("ref3", "refvar") \
        else SINGLE_RUN_LIMIT_S
    t0 = time.monotonic()
    eff_deadline = min(t0 + float(cap_s), float(deadline))
    deadline_s = eff_deadline - t0
    # which bound produced the effective deadline is
    # recorded with the watch (the approved EVP-470 R4-B
    # form)
    deadline_source = "stage" \
        if float(deadline) <= t0 + float(cap_s) else "unit"
    if deadline_s <= DELTA_MARGIN_S + TERM_GRACE_S:
        raise bii_run.StageFail(
            "time budget exhausted before unit " + tag,
            kind="stage_deadline" if deadline_source == "stage"
            else "unit_deadline")
    args_path = os.path.join(unit_dir, "child_args.json")
    out_path = os.path.join(unit_dir, "child_output.json")
    log_path = os.path.join(unit_dir, "child_log.txt")
    full_args = dict(payload)
    full_args["expected_parent_pid"] = os.getpid()
    bii_run.save_json_atomic(args_path, full_args)
    proc = _start_child_supp(kind, args_path, out_path,
                             log_path)
    pgid = proc.pid
    leader_start = bii_run._proc_start_time(pgid)
    # the running record (difference (3)): the live PGID
    # and the leader's start time in the supplement's own
    # run_state.json, written before the first poll, so an
    # abnormal exit of THIS process leaves a recoverable
    # record (F482-3)
    _save_run_state(run_dir, {
        "state": "RUNNING", "unit": tag, "kind": kind,
        "pgid": pgid, "child_start_time": leader_start,
        "started_at": bii_run._now_iso(),
        "note": ("the live unit record; a unit recorded "
                 "RUNNING whose parent is gone is "
                 "recovered by the cross-run gate before "
                 "any later start (F483-3)")})
    watch = {"kind": kind, "pgid": pgid,
             "started_at": bii_run._now_iso(),
             "deadline_s": deadline_s, "cap_s": float(cap_s),
             "deadline_source": deadline_source,
             "leader_start_time": leader_start}
    term_at = eff_deadline - DELTA_MARGIN_S
    t_request = None
    t_kill = None
    rc = None
    last_members = None
    # set exactly once, at the extinction observation in
    # the poll loop; that single value is the confirmation
    # instant for the deadline judgement and for every
    # recorded t_confirmed_s alike (the approved EVP-473
    # form)
    t_confirmed = None
    while True:
        rc = proc.poll()
        if rc is not None:
            members = bii_run._group_live_members(pgid)
            if members == []:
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
                    _save_run_state(run_dir, {
                        "state": "STOP_UNCONFIRMED",
                        "unit": tag, "kind": kind,
                        "stop_unconfirmed": watch,
                        "note": ("the stop of this unit "
                                 "was confirmed only after "
                                 "the window closed; the "
                                 "group is now confirmed "
                                 "gone, but the unit "
                                 "remains incomplete and "
                                 "later starts are blocked "
                                 "until the resolution is "
                                 "recorded through "
                                 "clear-stop (F483-3)")})
                    exc = bii_run.StopUnconfirmed(
                        "unit %s (pgid %d): the process "
                        "group's extinction was confirmed "
                        "only after the stop-confirmation "
                        "window closed; STOP_UNCONFIRMED "
                        "(resolved: the group is now "
                        "confirmed gone; the unit remains "
                        "incomplete)"
                        % (tag, pgid), watch=watch)
                    exc.child_docs = _read_child_docs(
                        unit_dir)
                    raise exc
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
            # deadline itself; the last observed group
            # state is preserved as the stop evidence
            observed = bii_run._group_live_members(pgid)
            if observed is not None:
                last_members = observed
            watch.update({
                "t_request_s": t_request - t0,
                "t_kill_s": t_kill - t0,
                "t_confirmed_s": None,
                "exit_code": None, "stop_triggered": True,
                "termination_confirmed": False,
                "termination_confirmed_within_window":
                    False,
                "termination_confirmation_state":
                    "stop_unconfirmed",
                "deadline_exceeded": True,
                "failure_kind": "stop_unconfirmed",
                "last_observed_group_state": {
                    "members": last_members,
                    "observed_at": bii_run._now_iso()}})
            _save_run_state(run_dir, {
                "state": "STOP_UNCONFIRMED",
                "unit": tag, "kind": kind,
                "stop_unconfirmed": watch,
                "note": ("the stop of this unit could "
                         "not be confirmed inside the "
                         "window; later starts are "
                         "blocked until the recorded "
                         "process group is confirmed "
                         "gone (clear-stop, F483-3)")})
            exc = bii_run.StopUnconfirmed(
                "unit %s (pgid %d): termination not "
                "confirmed inside the window; "
                "STOP_UNCONFIRMED" % (tag, pgid),
                watch=watch)
            exc.child_docs = _read_child_docs(unit_dir)
            raise exc
        time.sleep(POLL_INTERVAL_S)
    if t_confirmed is None:
        # unreachable in the current loop structure (the
        # loop leaves only through the extinction branch,
        # which sets t_confirmed, or by raising); the
        # guard is the approved one
        t_confirmed = time.monotonic()
    watch.update({
        "t_request_s": (t_request - t0) if t_request
        else None,
        "t_kill_s": (t_kill - t0) if t_kill else None,
        "t_confirmed_s": t_confirmed - t0,
        "exit_code": rc,
        "stop_triggered": t_request is not None,
        "termination_confirmed": True,
        "termination_confirmed_within_window":
            bool(t_confirmed <= eff_deadline),
        "termination_confirmation_state":
            "confirmed_within_window"
            if t_confirmed <= eff_deadline
            else "confirmed_after_window"})
    # the effective deadline is ALSO checked at
    # termination confirmation (the approved EVP-470 R4-B
    # form): a unit whose exit is first observed after the
    # effective deadline, or for which the stop procedure
    # ran, is a deadline exceedance, never a normal
    # completion
    if t_request is not None or t_confirmed > eff_deadline:
        watch["deadline_exceeded"] = True
        watch["failure_kind"] = "deadline_exceeded"
        _save_run_state(run_dir, {
            "state": "UNIT_FAILED", "unit": tag,
            "kind": kind, "last_watch": watch})
        exc = bii_run.UnitFail(
            "unit %s exceeded its effective deadline "
            "(deadline_exceeded; source=%s; the stop "
            "procedure was %s)"
            % (tag, deadline_source,
               "executed" if t_request is not None
               else "not triggered before the exit was "
                    "observed"),
            watch, kind="deadline_exceeded")
        exc.child_docs = _read_child_docs(unit_dir)
        raise exc
    watch["deadline_exceeded"] = False
    payload = None
    error = None
    if os.path.exists(out_path):
        try:
            doc = bii_run.load_json(out_path)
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
            watch["log_tail"] = tail.decode("utf-8",
                                            "replace")
        _save_run_state(run_dir, {
            "state": "UNIT_FAILED", "unit": tag,
            "kind": kind, "last_watch": watch})
        exc = bii_run.UnitFail(
            "unit %s failed (exit %s): %s"
            % (tag, rc, error), watch, kind="unit_failure")
        exc.child_docs = _read_child_docs(unit_dir)
        raise exc
    # difference (2): the child's files are NOT deleted;
    # the complete document set is returned with the
    # payload
    child_docs = _read_child_docs(unit_dir)
    _save_run_state(run_dir, {
        "state": "UNIT_COMPLETED", "unit": tag,
        "kind": kind, "last_watch": watch})
    return payload, watch, child_docs


def _read_child_docs(unit_dir):
    """The child's complete output document set, read
    from the per-unit evidence directory: present / ok /
    meta / payload / error. Read-only; nothing here is
    removed, on success or on failure."""
    out_path = os.path.join(unit_dir, "child_output.json")
    docs = {"present": False, "ok": None, "meta": None,
            "payload": None, "error": None}
    if os.path.exists(out_path):
        try:
            doc = bii_run.load_json(out_path)
        except Exception:  # noqa: BLE001 - corrupt output
            return docs
        docs["present"] = True
        docs["ok"] = doc.get("ok")
        docs["meta"] = doc.get("meta")
        docs["payload"] = doc.get("payload")
        docs["error"] = doc.get("error")
    return docs


def _real_executor(run_dir):
    """The real unit executor: the supplement-local
    monitoring loop over the approved child entry point.
    res is the supplement's own results accumulator
    (carrying the stage deadline); the approved runner's
    stage budget check runs inside the loop."""
    deadline_box = {"deadline": None}

    def run(res, unit, payload):
        if deadline_box["deadline"] is None:
            deadline_box["deadline"] = \
                time.monotonic() + STAGE_LIMIT_S
        unit_dir = os.path.join(run_dir, "units",
                                unit["unit_id"])
        return _run_unit_supp(
            res, "supplement", unit["kind"], payload,
            deadline_box["deadline"], run_dir, unit_dir,
            unit["unit_id"])

    return run


def _make_mock_executor(scenario):
    """The isolated-test executor: no child process is
    started and no integration runs. Each unit returns a
    synthetic payload shaped like the approved child
    units' output, so the plan execution, the per-unit
    validation, the recomputation, the comparison and the
    evidence layout are all exercised end to end. The
    `scenario` selects the injected fault for the F482-4 /
    F482-5 regression tests.

    The reference payloads are formed from the parent
    run's preserved method (1) A1 samples (base / delta
    split), so the recomputed formal judgement over them
    is a genuine pass -- the reference gate and the
    mandatory recomputation gate (F483-4) exercise their
    real decision path in the mock, not a bypass."""
    counters = {"a1_calls": 0}
    parent = load_parent_results()

    def _ref_rows(case_id, kind):
        rec = parent_case_record(parent, case_id)
        samples = rec["method1_A1"]["samples"]
        rows = []
        for row in samples:
            base = [repr(float(v)) for v in row[0:6]]
            resp = [repr(float(v)) for v in row[6:12]]
            if kind == "refvar":
                rows.append({"base": base, "z": resp})
            else:
                rows.append({"base": base, "delta": resp})
        return rows

    def run(res, unit, payload):
        kind = unit["kind"]
        cid = payload.get("case_id")
        if kind in ("ref3", "refvar"):
            samples = _ref_rows(cid, kind)
            watch = {"mock": True, "t_confirmed_s": 0.0}
            return {"samples": samples, "seconds": 0.0,
                    "dps": payload["dps"],
                    "tol_exp": payload["tol_exp"]}, \
                watch, None
        if kind == "two_arm":
            doc = bii_run._doc_f()
            case_f = bii_run._case_f(doc, cid)
            n = len(bii_run._sample_times(case_f))
            base = [[1.0, 0.0, 0.0, 0.0, 0.0, 0.0]
                    for _ in range(n)]
            delta = [[0.0] * 6 for _ in range(n)]
            watch = {"mock": True, "t_confirmed_s": 0.0}
            return {"success": True, "base": base,
                    "delta": delta,
                    "error_ratio": None,
                    "note": "mock"}, watch, None
        if kind == "a1":
            counters["a1_calls"] += 1
            doc = bii_run._doc_f()
            case_f = bii_run._case_f(doc, cid)
            n = len(bii_run._sample_times(case_f))
            samples = [[1.0, 0.0, 0.0, 0.0, 0.0, 0.0,
                        0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
                       for _ in range(n)]
            if scenario == "bad_sample_count" \
                    and counters["a1_calls"] == 1:
                samples = samples[:-1]
            if scenario == "none_sample_count" \
                    and counters["a1_calls"] == 1:
                samples = None
            if scenario == "nonfinite" \
                    and counters["a1_calls"] == 1:
                samples = [list(r) for r in samples]
                samples[0][0] = float("nan")
            status = "ok"
            if scenario == "bad_status" \
                    and counters["a1_calls"] == 1:
                status = "wall_exceeded"
            rec = {"status": status,
                   "stop_reason": None,
                   "samples": samples,
                   "n_accept": 1, "n_reject": 0,
                   "n_rhs": 10, "wall_s": 0.0,
                   "steps_accepted": [],
                   "steps_rejected": []}
            routes = payload.get("routes") or [1, 2]
            out = {}
            for route in routes:
                out["route%d" % route] = rec
            watch = {"mock": True, "t_confirmed_s": 0.0}
            return out, watch, None
        raise SupplementError("mock executor: unknown "
                              "kind %s" % kind)

    return run


# ----------------------------------------------------------------------
# per-unit payload validation (F482-4)
# ----------------------------------------------------------------------

def _check_finite_matrix(rows, n, width, label):
    """Shape and finiteness of one sample matrix: the row
    count must equal n (a None or unreadable count is a
    STOP, never a pass), every row must carry exactly
    `width` finite components."""
    if rows is None:
        return ["%s: the sample set is missing (None); "
                "the sample count is UNKNOWN, which stops "
                "the run (F482-4)" % label]
    try:
        arr = np.asarray(rows, dtype=float)
    except (TypeError, ValueError) as exc:
        return ["%s: the samples are not a numeric "
                "matrix (%s)" % (label, exc)]
    if arr.ndim != 2 or arr.shape[1] != width:
        return ["%s: the sample matrix has shape %s, "
                "expected (*, %d)"
                % (label, arr.shape, width)]
    if arr.shape[0] != n:
        return ["%s: the sample count is %d, expected %d"
                % (label, arr.shape[0], n)]
    if not np.all(np.isfinite(arr)):
        return ["%s: non-finite components (NaN or "
                "infinity) in the samples" % label]
    return []


def _validate_unit_payload(unit, payload):
    """Validate one completed unit's payload AT COMPLETION
    TIME (F482-4): shape, sample count (None stops),
    finiteness, the A1 completion status, the two-arm
    success flag. Returns a list of problems (empty when
    the payload is acceptable)."""
    problems = []
    if not isinstance(payload, dict):
        return ["the unit payload is not an object"]
    doc = bii_run._doc_f()
    case_id = unit["args"].get("case_id")
    kind = unit["kind"]
    if kind in ("ref3", "refvar"):
        case_f = bii_run._case_f(doc, case_id)
        n = len(bii_run._sample_times(case_f))
        samples = payload.get("samples")
        if samples is None:
            problems.append("reference unit: the sample "
                            "set is missing (None); the "
                            "sample count is UNKNOWN, "
                            "which stops the run (F482-4)")
            return problems
        if len(samples) != n:
            problems.append("reference unit: %d samples, "
                            "expected %d"
                            % (len(samples), n))
            return problems
        if kind == "refvar":
            keys = ("base", "z")
        else:
            keys = ("base", "delta")
        for row in samples:
            if not isinstance(row, dict):
                problems.append("reference unit: a sample "
                                "row is not an object")
                return problems
            for key in keys:
                vals = row.get(key)
                if vals is None or len(vals) != 6:
                    problems.append(
                        "reference unit: component %s is "
                        "missing or not of length 6" % key)
                    return problems
                for v in vals:
                    try:
                        fv = float(v)
                    except (TypeError, ValueError):
                        problems.append(
                            "reference unit: component "
                            "%s holds a non-numeric value "
                            "%r" % (key, v))
                        return problems
                    if not math.isfinite(fv):
                        problems.append(
                            "reference unit: component "
                            "%s holds a non-finite value"
                            % key)
                        return problems
        return problems
    if kind == "a1":
        case_f = bii_run._case_f(doc, case_id)
        n = len(bii_run._sample_times(case_f))
        routes = unit["args"].get("routes") or [1, 2]
        for route in routes:
            rec = payload.get("route%d" % route)
            label = "A1 route %d" % route
            if rec is None:
                problems.append("%s: the route record is "
                                "missing" % label)
                continue
            if rec.get("status") != "ok":
                problems.append(
                    "%s: the completion status is %r, "
                    "not 'ok' -- the child exited "
                    "normally but the numerical run did "
                    "not complete (F482-4)"
                    % (label, rec.get("status")))
            problems += _check_finite_matrix(
                rec.get("samples"), n, 12, label)
        return problems
    if kind == "two_arm":
        case_f = bii_run._case_f(doc, case_id)
        n = len(bii_run._sample_times(case_f))
        if payload.get("success") is not True:
            problems.append("two-arm unit: success is "
                            "%r, not true (F482-4)"
                            % (payload.get("success"),))
        problems += _check_finite_matrix(
            payload.get("base"), n, 6, "two-arm base")
        problems += _check_finite_matrix(
            payload.get("delta"), n, 6, "two-arm delta")
        return problems
    return ["unknown unit kind %s" % kind]


# ----------------------------------------------------------------------
# plan execution
# ----------------------------------------------------------------------

def _case_reference_gate(results_units, case_id, parent,
                         plan):
    """The mandatory per-case reference gate (F482-4,
    extended by F483-4): as soon as a case's six A units
    are complete, validate the reference set as a set, run
    its self-checks, and evaluate the EXISTING mandatory
    judgement that is already computable at that point --
    the formal judge_global of the parent run's preserved
    method (1) A1 samples against the newly acquired
    reference. A failed mandatory check stops the run
    BEFORE any later unit is launched. A mere numerical
    difference from the parent record is not a failure;
    the recomputed judgement's own pass/fail is.
    Returns (ok, analysis_or_reason)."""
    payloads = {}
    for name, dps_v, tol_v in REF_VARIANTS:
        for kind_ in ("ref3", "refvar"):
            uid = None
            for u in plan:
                if u["group"] == "A" \
                        and u["args"].get("case_id") \
                        == case_id \
                        and u["kind"] == kind_ \
                        and u["args"].get("dps") == dps_v \
                        and u["args"].get("tol_exp") \
                        == tol_v:
                    uid = u["unit_id"]
            ent = results_units.get(uid)
            if not ent or ent.get("status") != "completed" \
                    or ent.get("payload") is None:
                return False, ("reference gate for %s: "
                               "unit %s is not completed"
                               % (case_id, uid))
            payloads[(kind_, name)] = ent["payload"]
    try:
        analysis = _reference_analysis(case_id, payloads)
    except Exception as exc:  # noqa: BLE001
        return False, ("reference gate for %s: the "
                       "reference set validation failed: "
                       "%s: %s"
                       % (case_id, type(exc).__name__, exc))
    if not gate.reference_checks_pass(analysis["checks"]):
        return False, ("reference gate for %s: a "
                       "mandatory reference self-check "
                       "FAILED (recorded in the results; "
                       "no later unit is launched)"
                       % case_id)
    # F483-4: the recomputed existing mandatory judgement
    try:
        parent_rec = parent_case_record(parent, case_id)
        m1 = np.asarray(
            parent_rec["method1_A1"]["samples"],
            dtype=float)
        ref3_base = bii_run._mp_arr(
            analysis["ref3_raw"]["main"], "base")
        ref3_delta = bii_run._mp_arr(
            analysis["ref3_raw"]["main"], "delta")
        judgment = run.judge_global(
            m1, ref3_base, ref3_delta,
            analysis["case_f"], "M")
    except Exception as exc:  # noqa: BLE001
        return False, ("reference gate for %s: the "
                       "recomputed formal judgement could "
                       "not be evaluated: %s: %s"
                       % (case_id, type(exc).__name__, exc))
    analysis["gate_judgment"] = {
        "pass": judgment["pass"],
        "all_groups_pass": judgment["all_groups_pass"],
        "dlambda_pass": judgment["dlambda_pass"],
        "dlambda_max_abs_err_arcsec":
            judgment["dlambda_max_abs_err_arcsec"],
        "note": ("the formal run's existing mandatory "
                 "judgement (judge_global, unchanged "
                 "bounds), recomputed from the parent "
                 "run's preserved method (1) A1 samples "
                 "against this supplement's newly "
                 "acquired reference (F483-4)")}
    if not judgment["pass"]:
        return False, ("reference gate for %s: the "
                       "recomputed formal judgement "
                       "FAILED (judge_global pass=False; "
                       "recorded in the results; no "
                       "later unit is launched) (F483-4)"
                       % case_id)
    return True, analysis


def execute_plan(executor, parent, run_dir, plan=None,
                 on_unit_done=None):
    """Execute the 48-unit plan through `executor`
    (res, unit, payload) -> (payload, watch, child_docs).
    The plan is the FINALIZED manifest's unit list when
    the caller passes one (F483-1); it is never
    regenerated here. After EVERY unit, its payload is
    validated and the unit's evidence and the running
    results are persisted BEFORE the next unit starts
    (F482-4); the first problem stops the plan. A
    validation or preservation exception is itself
    recorded as a failed, incomplete run -- the results
    never stay at RUNNING (F483-4). A case's reference
    gate runs the moment its A units complete. The
    recomputation runs only after all 48 units pass; an
    exception anywhere still leaves the incomplete
    results and the evidence manifest on disk. On success
    the status becomes RECOMPUTED -- COMPLETED is
    recorded only by complete_run, after the report, the
    comparison file and the evidence manifest have all
    been written (F483-4)."""
    if plan is None:
        plan = build_unit_plan()
    os.makedirs(os.path.join(run_dir, "units"),
                exist_ok=True)
    results = {
        "kind": "G03-DIFF GD-2b B-ii limited supplement "
                "results",
        "status": "RUNNING",
        "units": {},
        "note": ("supplement evidence under a separate "
                 "supplement_run_id; the parent run's "
                 "results are neither re-run nor "
                 "modified")}
    bii_run.save_json_atomic(
        os.path.join(run_dir, "results.json"), results)

    def persist():
        bii_run.save_json_atomic(
            os.path.join(run_dir, "results.json"), results)
        _write_evidence_manifest(run_dir, results)

    def fail(status, reason):
        results["status"] = status
        results["failure"] = reason
        persist()
        return results

    analyses = {}
    gated_cases = set()
    stage_t0 = time.monotonic()
    for unit in plan:
        if time.monotonic() - stage_t0 > STAGE_LIMIT_S:
            return fail("FAILED",
                        "the stage limit (%ds) was "
                        "reached before unit %s started"
                        % (STAGE_LIMIT_S, unit["unit_id"]))
        payload_in = dict(unit["args"])
        ent = {"unit": unit, "status": "running"}
        results["units"][unit["unit_id"]] = ent
        persist()
        try:
            payload, watch, child_docs = executor(
                results, unit, payload_in)
        except bii_run.StopUnconfirmed as exc:
            ent["status"] = "stop_unconfirmed"
            ent["watch"] = getattr(exc, "watch", None)
            ent["error"] = str(exc)
            if getattr(exc, "child_docs", None) \
                    is not None:
                _preserve_unit(run_dir, unit, payload_in,
                               exc.child_docs, ent)
            return fail("STOP_UNCONFIRMED", str(exc))
        except (bii_run.UnitFail, bii_run.StageFail) \
                as exc:
            ent["status"] = "failed"
            ent["watch"] = getattr(exc, "watch", None)
            ent["error"] = str(exc)
            if getattr(exc, "child_docs", None) \
                    is not None:
                _preserve_unit(run_dir, unit, payload_in,
                               exc.child_docs, ent)
            return fail("FAILED", str(exc))
        except Exception as exc:  # noqa: BLE001
            ent["status"] = "failed"
            ent["error"] = "%s: %s" % (type(exc).__name__,
                                       exc)
            return fail("FAILED", ent["error"])
        # F483-4: the validation and the evidence
        # preservation are INSIDE the failure capture --
        # an exception in the validation itself is an
        # incomplete run, recorded and persisted, never a
        # results record left at RUNNING. The payload is
        # dropped to a repr in that record: a payload the
        # validation could not process may itself be
        # unserializable, and the failure record must
        # still be writable.
        ent["watch"] = watch
        try:
            problems = _validate_unit_payload(unit, payload)
            ent["validation"] = problems
            if child_docs is not None:
                _preserve_unit(run_dir, unit, payload_in,
                               child_docs, ent)
            else:
                _preserve_unit_payload(run_dir, unit,
                                       payload_in, payload,
                                       watch)
        except Exception as exc:  # noqa: BLE001
            ent["status"] = "invalid"
            ent["validation_error"] = "%s: %s" % (
                type(exc).__name__, exc)
            ent["payload"] = None
            ent["payload_repr"] = repr(payload)[:2000]
            return fail(
                "FAILED",
                "unit %s: the payload validation or the "
                "evidence preservation raised %s: %s; "
                "the run is incomplete and the failure "
                "is recorded (F483-4)"
                % (unit["unit_id"], type(exc).__name__,
                   exc))
        ent["payload"] = payload
        if problems:
            ent["status"] = "invalid"
            persist()
            return fail("FAILED",
                        "unit %s failed validation: %s"
                        % (unit["unit_id"],
                           "; ".join(problems)))
        ent["status"] = "completed"
        persist()
        if on_unit_done is not None:
            on_unit_done(unit, results)
        # the per-case reference gate, as soon as the
        # case's A units are complete (F482-4 / F483-4)
        cid = unit["args"].get("case_id")
        if unit["group"] == "A" and cid \
                and cid not in gated_cases:
            a_done = all(
                results["units"].get(u["unit_id"], {})
                .get("status") == "completed"
                for u in plan
                if u["group"] == "A"
                and u["args"].get("case_id") == cid)
            if a_done:
                ok, info = _case_reference_gate(
                    results["units"], cid, parent, plan)
                if not ok:
                    results.setdefault(
                        "reference_gates", {})[cid] = {
                        "pass": False, "reason": info}
                    return fail("FAILED", info)
                analyses[cid] = info
                results.setdefault(
                    "reference_gates", {})[cid] = {
                    "pass": True,
                    "judgment": info.get("gate_judgment")}
                gated_cases.add(cid)
                persist()
    # recomputation + comparison; an exception here still
    # leaves the incomplete record and the evidence
    # manifest (F482-4)
    try:
        _recompute_and_compare(results, parent, analyses,
                               plan)
    except Exception as exc:  # noqa: BLE001
        results["status"] = "INCOMPLETE"
        results["recomputation_error"] = "%s: %s" % (
            type(exc).__name__, exc)
        persist()
        return results
    results["status"] = "RECOMPUTED"
    persist()
    return results


def complete_run(run_dir, results, man, run_id):
    """The final artifact step (F483-4): the comparison
    file and the report are written FIRST; COMPLETED is
    recorded only after they and the final evidence
    manifest exist. A failure in the artifact generation
    leaves the run INCOMPLETE with the error recorded --
    never COMPLETED. For a run that did not reach the
    recomputation, the artifacts that exist are still
    written, and the status is left as it is."""
    comp = results.get("comparison_with_original")
    try:
        if comp is not None:
            bii_run.save_json_atomic(
                os.path.join(
                    run_dir,
                    "comparison_with_original.json"), comp)
        with open(os.path.join(run_dir, "report.md"),
                  "w", encoding="utf-8") as fh:
            fh.write(render_report(results, man, run_id))
    except Exception as exc:  # noqa: BLE001
        if results.get("status") == "RECOMPUTED":
            results["status"] = "INCOMPLETE"
        results["finalization_error"] = "%s: %s" % (
            type(exc).__name__, exc)
        bii_run.save_json_atomic(
            os.path.join(run_dir, "results.json"), results)
        _write_evidence_manifest(run_dir, results)
        return results
    if results.get("status") == "RECOMPUTED":
        results["status"] = "COMPLETED"
    bii_run.save_json_atomic(
        os.path.join(run_dir, "results.json"), results)
    _write_evidence_manifest(run_dir, results)
    return results


def _recompute_and_compare(results, parent, analyses,
                           plan=None):
    """The section 4.3 recomputation over the preserved
    unit payloads, the E-unit record and its completion
    conditions, and the comparison with the parent run's
    record. Raises on any structural problem; the caller
    records INCOMPLETE. The plan is the finalized
    manifest's unit list when the caller passes one
    (F483-1). After the recomputation, the EXISTING
    mandatory judgements are re-evaluated (F483-4): a
    recomputed formal judgement or reference self-check
    that FAILS is not a mere difference from the parent
    record -- it stops the run here, recorded, and the
    supplement is not completed."""
    if plan is None:
        plan = build_unit_plan()
    units = results["units"]

    def payload_of(uid):
        return units[uid]["payload"]

    cases = {}
    for cid in SM_CASES:
        ref_payloads = {}
        for name, dps_v, tol_v in REF_VARIANTS:
            for kind_ in ("ref3", "refvar"):
                for u in plan:
                    if u["group"] == "A" \
                            and u["args"].get("case_id") \
                            == cid \
                            and u["kind"] == kind_ \
                            and u["args"].get("dps") \
                            == dps_v \
                            and u["args"].get("tol_exp") \
                            == tol_v:
                        ref_payloads[(kind_, name)] = \
                            payload_of(u["unit_id"])
        two = None
        for u in plan:
            if u["group"] == "B" \
                    and u["args"].get("case_id") == cid:
                two = payload_of(u["unit_id"])
        cases[cid] = recompute_sm_case(
            cid, ref_payloads, two,
            parent_case_record(parent, cid),
            analysis=analyses.get(cid))
    a1_l = {}
    two_l = {}
    for u in plan:
        if u["group"] == "C":
            a1_l[(u["args"]["setting"],
                  u["args"]["routes"][0])] = \
                payload_of(u["unit_id"])
        elif u["group"] == "D":
            two_l[u["args"]["setting"]] = \
                payload_of(u["unit_id"])
    cases[L_CASE] = recompute_l_case(
        a1_l, two_l, parent_case_record(parent, L_CASE))
    e_rec = None
    for u in plan:
        if u["group"] == "E":
            e_rec = process_e_unit(payload_of(u["unit_id"]),
                                   parent)
    # the E unit's sample-count agreement and completion
    # status are part of the completion conditions
    # (F482-4)
    if e_rec is None:
        raise SupplementError("the E unit's record is "
                              "missing")
    if not e_rec["sample_count_matches"] \
            or e_rec["status"] != "ok":
        raise SupplementError(
            "the E unit's completion conditions are not "
            "met (sample_count_matches=%s, status=%r); "
            "the supplement is not COMPLETED (F482-4)"
            % (e_rec["sample_count_matches"],
               e_rec["status"]))
    # F483-4: the recomputed existing mandatory
    # judgements. The per-case reference gate already
    # evaluated them when each case's references were
    # assembled; they are re-checked here over the final
    # recomputed records, and a failure is recorded and
    # stops the completion (no new threshold is set --
    # these are the formal run's own mandatory
    # conditions).
    mandatory = {}
    failed_cases = []
    for cid in SM_CASES:
        rec = cases[cid]
        j = rec["judgment_vs_ref3_method1"]
        entry = {
            "judgment_pass": bool(j["pass"]),
            "all_groups_pass": bool(j["all_groups_pass"]),
            "dlambda_pass": bool(j["dlambda_pass"]),
            "reference_checks_pass": bool(
                rec["reference_checks_pass"])}
        mandatory[cid] = entry
        if not (entry["judgment_pass"]
                and entry["reference_checks_pass"]):
            failed_cases.append(cid)
    results["mandatory_recomputation"] = {
        "rule": ("the formal run's existing mandatory "
                 "conditions, recomputed: judge_global "
                 "pass and the reference self-checks, per "
                 "S/M case (F483-4). A numerical "
                 "difference from the parent record "
                 "alone is not a failure."),
        "cases": mandatory,
        "pass": not failed_cases}
    if failed_cases:
        raise SupplementError(
            "the recomputed existing mandatory "
            "judgements FAILED for %s; the supplement "
            "is not COMPLETED (the failure is recorded "
            "in mandatory_recomputation) (F483-4)"
            % ", ".join(failed_cases))
    results["cases"] = cases
    results["linked_control_F480_1"] = e_rec
    results["comparison_with_original"] = \
        build_comparison(cases, parent)


def _preserve_unit(run_dir, unit, payload_in, child_docs,
                   ent):
    """Write the unit's evidence from the child's own
    documents: the complete args actually passed, the
    child's output document verbatim (ok / meta / payload
    / error), the watch record, and a copy of the child's
    log. Nothing is removed; the child's own files remain
    in place as well."""
    unit_dir = os.path.join(run_dir, "units",
                            unit["unit_id"])
    os.makedirs(unit_dir, exist_ok=True)
    bii_run.save_json_atomic(
        os.path.join(unit_dir, "args.json"),
        {"kind": unit["kind"], "payload": payload_in,
         "unit": unit})
    doc = {"ok": child_docs.get("ok"),
           "meta": child_docs.get("meta"),
           "payload": child_docs.get("payload"),
           "error": child_docs.get("error")}
    bii_run.save_json_atomic(
        os.path.join(unit_dir, "output.json"), doc)
    if ent.get("watch") is not None:
        bii_run.save_json_atomic(
            os.path.join(unit_dir, "watch.json"),
            ent["watch"])
    log_src = os.path.join(unit_dir, "child_log.txt")
    if os.path.exists(log_src):
        with open(log_src, "rb") as fh:
            data = fh.read()
        with open(os.path.join(unit_dir, "log.txt"),
                  "wb") as fh:
            fh.write(data)
    ent["evidence_dir"] = "units/" + unit["unit_id"]


def _preserve_unit_payload(run_dir, unit, payload_in,
                           payload, watch):
    """The evidence write for executors that return no
    child documents (the isolated mock): args, payload
    and watch, in the same layout."""
    unit_dir = os.path.join(run_dir, "units",
                            unit["unit_id"])
    os.makedirs(unit_dir, exist_ok=True)
    bii_run.save_json_atomic(
        os.path.join(unit_dir, "args.json"),
        {"kind": unit["kind"], "payload": payload_in,
         "unit": unit})
    bii_run.save_json_atomic(
        os.path.join(unit_dir, "output.json"),
        {"payload": payload})
    if watch is not None:
        bii_run.save_json_atomic(
            os.path.join(unit_dir, "watch.json"), watch)


def _write_evidence_manifest(run_dir, results):
    """The evidence manifest: every file under the run
    directory with its size and SHA-256, EXCLUDING the
    evidence manifest itself (a file cannot carry its own
    hash). Written after every state change, so a failed
    or incomplete run still leaves a complete inventory
    (F482-4)."""
    entries = {}
    for root, _dirs, files in os.walk(run_dir):
        for name in sorted(files):
            path = os.path.join(root, name)
            rel = os.path.relpath(path, run_dir)
            if rel == "evidence_manifest.json":
                continue
            entries[rel] = {
                "size": os.path.getsize(path),
                "sha256": bii_run.sha256_file(path)}
    doc = {"kind": "supplement evidence manifest",
           "run_status": results.get("status"),
           "files": entries,
           "note": ("this manifest lists every evidence "
                    "file except itself; it is rewritten "
                    "after every state change, so failed "
                    "and incomplete runs are inventoried "
                    "as well (F482-4)")}
    bii_run.save_json_atomic(
        os.path.join(run_dir, "evidence_manifest.json"),
        doc)


def _recovery_block(run_dir):
    """The abnormal-termination recovery record (F482-3):
    derived from the supplement's OWN persisted run_state
    and results, stating what was running, its PGID and
    child start time, and how a STOP_UNCONFIRMED block is
    resolved. Returns None when there is nothing to
    recover."""
    state = _load_run_state(run_dir)
    results_path = os.path.join(run_dir, "results.json")
    results = bii_run.load_json(results_path) \
        if os.path.exists(results_path) else None
    if state is None and results is None:
        return None
    block = {"run_dir": run_dir,
             "run_state": state,
             "results_status": (results or {}).get(
                 "status"),
             "completed_units": sorted(
                 uid for uid, ent in (results or {})
                 .get("units", {}).items()
                 if ent.get("status") == "completed"),
             "resolution": (
                 "a unit recorded RUNNING or "
                 "STOP_UNCONFIRMED is checked against "
                 "the live process table through the "
                 "approved _group_live_members using the "
                 "recorded PGID; a STOP_UNCONFIRMED "
                 "block is cleared only after the group "
                 "is confirmed gone (the clear-stop "
                 "command). The parent run's evidence is "
                 "never touched by recovery.")}
    return block


# ----------------------------------------------------------------------
# report
# ----------------------------------------------------------------------

def render_report(results, man, run_id):
    lines = []
    lines.append("# G03-DIFF GD-2b B-ii limited "
                 "supplement -- results")
    lines.append("")
    lines.append("- supplement_run_id: `%s`" % run_id)
    lines.append("- parent_run_id: `%s`"
                 % man["parent_run_id"])
    lines.append("- status: %s" % results.get("status"))
    lines.append("- units: %d planned, %d completed"
                 % (len(man["execution_units"]),
                    sum(1 for e in results.get("units", {})
                        .values()
                        if e.get("status") == "completed")))
    if results.get("failure"):
        lines.append("- failure: %s" % results["failure"])
    lines.append("")
    lines.append("The supplement is a separate evidence "
                 "set acquired under the same conditions; "
                 "its values are new measurements, not "
                 "recovered parent-run values, and the "
                 "parent run's results are neither re-run "
                 "nor modified. BIi-L reference accuracy "
                 "remains NOT_ASSESSABLE.")
    lines.append("")
    lines.append("## Cases")
    lines.append("")
    for cid, rec in results.get("cases", {}).items():
        lines.append("### %s" % cid)
        lines.append("")
        if "judgment_vs_ref3_method1" in rec:
            j = rec["judgment_vs_ref3_method1"]
            # the actual judge_global schema (F483-4):
            # groups / dlambda_max_abs_err_arcsec -- the
            # earlier global_rms_max / dlambda_max_arcsec
            # keys do not exist in the record
            grms = max(j["groups"][name]["max"]
                       for name in GROUPS)
            lines.append("- method (1) judgment: global "
                         "RMS max %.6e, delta-lambda max "
                         "%.6e arcsec"
                         % (grms,
                            j["dlambda_max_abs_err_arcsec"]))
            lines.append("- judgment pass: %s; "
                         "reference checks pass: %s"
                         % (j["pass"],
                            rec["reference_checks_pass"]))
            dl = rec["dlambda_series"]["method1"]
            lines.append("- delta-lambda series "
                         "(method 1): %d samples, max "
                         "%.6e arcsec (per-sample series "
                         "in results.json)"
                         % (len(dl["samples"]),
                            dl["max_abs_err_arcsec"]))
        else:
            lines.append("- self-convergence M1 vs H1: %s"
                         % rec["self_convergence_M1_vs_H1"])
            lines.append("- two-arm setting-change "
                         "spread: %s"
                         % rec["two_arm_setting_change_"
                               "spread"])
            lines.append("- delta-lambda series (own "
                         "values, no reference; the "
                         "reference fields are null): "
                         "methods %s"
                         % ", ".join(sorted(
                             rec["dlambda_series"].keys())))
        lines.append("")
    e = results.get("linked_control_F480_1")
    if e:
        lines.append("## F480-1 linked control "
                     "(B2-1e-09@I-M)")
        lines.append("")
        lines.append("- samples: %d (expected %d), "
                     "status: %s"
                     % (e["samples"],
                        e["expected_samples"], e["status"]))
        lines.append("")
    lines.append("The field-by-field comparison with "
                 "the parent run's record is in "
                 "comparison_with_original.json; "
                 "differences are recorded, not treated "
                 "as failures by themselves.")
    lines.append("")
    return "\n".join(lines)


# ----------------------------------------------------------------------
# cost estimate for the 48 units (EVP-482: from the formal
# run's measured costs; no additional integration)
# ----------------------------------------------------------------------

def _sum_numbers(obj):
    if isinstance(obj, dict):
        return sum(_sum_numbers(v) for v in obj.values())
    if isinstance(obj, (int, float)):
        return float(obj)
    return 0.0


def estimate_costs():
    """The 48-unit cost estimate, derived from the parent
    (formal) run's own recorded measurements -- no
    estimation-only integration is run (EVP-482):

      A (36 reference units): the parent S/M cases'
        references.seconds totals (the same six reference
        integrations per case, same settings);
      B (6 two-arm units): the parent S/M cases'
        two_arm wall_s totals;
      C (3 BIi-L A1 units): the parent BIi-L stage's a1
        unit watch t_confirmed_s totals (the watch time
        includes the 5 s poll quantisation; the case
        records' own wall_s are smaller);
      D (2 BIi-L two-arm units): the parent BIi-L stage's
        two_arm unit watch t_confirmed_s totals;
      E (1 linked-control unit): no I-M measurement
        exists (that absence is F480-1 itself); the
        planning value is 5 s, scaled from the I-S
        linked control's sub-second cost by the period
        ratio (5 periods against 1), stated as a planning
        allowance, not a measurement.

    Feasibility is judged against the unchanged stage
    limit (21,600 s) for the supplement stage as a whole
    and per group."""
    parent = load_parent_results()
    stages = parent["stages"]
    a_total = 0.0
    b_total = 0.0
    for stage_name in ("BIi-S", "BIi-M"):
        for case_rec in stages[stage_name]["cases"].values():
            a_total += _sum_numbers(
                case_rec["references"]["seconds"])
            b_total += float(case_rec["two_arm"]["wall_s"])
    l_units = stages["BIi-L"]["units"]
    c_total = sum(u["t_confirmed_s"]
                  for u in l_units if u["kind"] == "a1")
    d_total = sum(u["t_confirmed_s"]
                  for u in l_units if u["kind"] == "two_arm")
    e_plan = 5.0
    groups = {
        "A_references_36": {
            "estimate_s": a_total,
            "basis": ("the parent run's recorded "
                      "references.seconds for the six "
                      "S/M cases (the identical 36 "
                      "reference integrations)")},
        "B_two_arm_SM_6": {
            "estimate_s": b_total,
            "basis": ("the parent run's recorded "
                      "two_arm wall_s for the six S/M "
                      "cases")},
        "C_bii_l_a1_3": {
            "estimate_s": c_total,
            "basis": ("the parent BIi-L stage's recorded "
                      "a1 unit watch times "
                      "(t_confirmed_s, poll-quantised)")},
        "D_bii_l_two_arm_2": {
            "estimate_s": d_total,
            "basis": ("the parent BIi-L stage's recorded "
                      "two_arm unit watch times "
                      "(t_confirmed_s, poll-quantised)")},
        "E_linked_control_1": {
            "estimate_s": e_plan,
            "basis": ("planning allowance: no I-M "
                      "measurement exists (F480-1); "
                      "scaled from the I-S linked "
                      "control's sub-second cost by the "
                      "5-period ratio")}}
    total = sum(g["estimate_s"] for g in groups.values())
    for g in groups.values():
        g["feasible_within_stage_limit"] = bool(
            g["estimate_s"] <= STAGE_LIMIT_S)
    # F483 cost section: the prestart confirmation
    # records, SEPARATELY from the unit-computation
    # estimate above, an estimate that also includes
    # the monitoring wait and the evidence saving. No
    # additional integration is run for either (the
    # verdict requires no cost-measurement
    # integration).
    #   monitoring wait: the monitor polls every
    #   POLL_INTERVAL_S (5 s); a normally ending unit
    #   is observed at most one interval after its real
    #   end. The C/D groups' estimates already use the
    #   parent watch t_confirmed_s (quantised), so only
    #   the 43 A/B/E units can add up to 5 s each: an
    #   upper bound of 43 * 5 = 215 s. The stop
    #   confirmation window (to the effective deadline)
    #   is an abnormal-stop upper bound and is not part
    #   of the normal estimate.
    #   evidence saving: the evidence manifest is
    #   regenerated on every state change (once per
    #   unit plus the final write, ~49 saves); each
    #   regeneration hashes the run_dir files (bounded
    #   by the preserved payloads and parent-scale
    #   JSON, tens of MB at most) and writes JSON
    #   atomically. A per-save cost of a few seconds
    #   at most bounds the whole run at 60 s; this is
    #   a planning allowance, NOT a measurement.
    n_poll_quantised = sum(
        1 for u in build_unit_plan()
        if u["group"] in ("A", "B", "E"))
    monitoring_wait_upper_bound_s = \
        n_poll_quantised * POLL_INTERVAL_S
    evidence_saving_allowance_s = 60.0
    total_incl = total + monitoring_wait_upper_bound_s \
        + evidence_saving_allowance_s
    return {
        "method": ("proportional reuse of the formal "
                   "run's recorded measurements (parent "
                   "results JSON); no estimation-only "
                   "integration was run"),
        "groups": groups,
        "total_estimate_s": total,
        "total_feasible_within_stage_limit": bool(
            total <= STAGE_LIMIT_S),
        "monitoring_wait_upper_bound_s":
            monitoring_wait_upper_bound_s,
        "monitoring_wait_basis": (
            "%d A/B/E units x %.0f s poll interval; "
            "the C/D estimates already use the "
            "quantised parent watch times "
            "(t_confirmed_s)"
            % (n_poll_quantised, POLL_INTERVAL_S)),
        "evidence_saving_planning_allowance_s":
            evidence_saving_allowance_s,
        "evidence_saving_basis": (
            "planning allowance, NOT a measurement: "
            "the evidence manifest is regenerated on "
            "every state change (~49 saves); each save "
            "hashes the run_dir files (tens of MB at "
            "most) and writes JSON atomically, a few "
            "seconds at most per save"),
        "total_including_monitoring_and_evidence_s":
            total_incl,
        "total_including_monitoring_and_evidence_"
        "feasible_within_stage_limit": bool(
            total_incl <= STAGE_LIMIT_S),
        "stage_limit_s": STAGE_LIMIT_S,
        "note": ("the recomputation and comparison add "
                 "CPU time on top of the unit costs "
                 "(multiprecision algebra over the "
                 "preserved samples, no integration); "
                 "the formal run's total recorded time "
                 "was about 4,111 s for 639 units, so a "
                 "48-unit supplement at roughly 600 s of "
                 "unit cost sits far inside the unchanged "
                 "limits")}


# ----------------------------------------------------------------------
# isolated mock run (no child process, no integration)
# ----------------------------------------------------------------------

def run_mock(out_dir, scenario="clean", man=None,
             run_id=None, plan=None):
    """An isolated end-to-end exercise of the plan, the
    validation, the recomputation, the comparison and the
    evidence layout, with synthetic payloads. Nothing is
    integrated and no child process is started. The run
    goes through complete_run, so the final artifacts
    (comparison file, report, evidence manifest) and the
    COMPLETED recording are exercised exactly as the run
    command exercises them (F483-4)."""
    if man is None:
        man = build_manifest()
    if run_id is None:
        run_id = manifest_run_id(man)
    if plan is None:
        plan = man["execution_units"]
    parent = load_parent_results()
    results = execute_plan(_make_mock_executor(scenario),
                           parent, out_dir, plan=plan)
    results = complete_run(out_dir, results, man, run_id)
    return results


# ----------------------------------------------------------------------
# regression tests (isolated; no integration is executed)
# ----------------------------------------------------------------------

def _t_no_deletion_calls():
    """The operational part of this runner's own source
    (everything before the regression-test section)
    contains no file-deletion call: the supplement never
    deletes evidence. The scan stops at the test section
    because the test code itself must dispose of its
    temporary copies."""
    with open(SELF_PATH, encoding="utf-8") as fh:
        src = fh.read()
    marker = "# regression tests (isolated"
    head = src.split(marker)[0]
    bad = [tok for tok in ("os.remove", "os.unlink",
                           "shutil.rmtree", ".unlink(")
           if tok in head]
    return not bad, "deletion tokens present: %s" % bad


def _t_plan_shape():
    plan = build_unit_plan()
    counts = {}
    for u in plan:
        counts[u["group"]] = counts.get(u["group"], 0) + 1
    ok = len(plan) == 48 and counts == {"A": 36, "B": 6,
                                        "C": 3, "D": 2,
                                        "E": 1}
    return ok, "plan=%d groups=%s" % (len(plan), counts)


def _t_manifest_deterministic():
    a = build_manifest()
    b = build_manifest()
    same = bii_run.canonical_bytes(a) \
        == bii_run.canonical_bytes(b)
    auth = a["authorization"]
    ok = same and auth["status"] == "NOT_AUTHORIZED" \
        and auth["parent_authorization_reused"] is False
    return ok, ("two builds byte-identical: %s; "
                "authorization block: %s"
                % (same, auth["status"]))


def _t_parent_identity():
    problems = check_parent_identity()
    return not problems, "; ".join(problems) or \
        "parent manifest / results / runner hashes match"


def _t_static_clean():
    problems, _facts = verify_static()
    return not problems, "; ".join(problems) or \
        "static verification clean (incl. F482-2)"


def _t_auth_absent_rejected():
    ok, reason = check_supplement_authorization(
        None, "0" * 64,
        auth_path=os.path.join(HERE, "_no_such_auth.json"))
    return (not ok), ("rejected without an authorization "
                      "file: %s" % reason)


def _t_mock_clean(tmp):
    out = os.path.join(tmp, "mock_clean")
    results = run_mock(out)
    ok = results["status"] == "COMPLETED" \
        and len(results["units"]) == 48
    ev = os.path.join(out, "evidence_manifest.json")
    ok = ok and os.path.exists(ev)
    return ok, ("mock run status=%s units=%d "
                "evidence_manifest=%s"
                % (results["status"],
                   len(results.get("units", {})),
                   os.path.exists(ev)))


def _t_mock_bad_sample_count(tmp):
    results = run_mock(os.path.join(tmp, "mock_badn"),
                       scenario="bad_sample_count")
    return results["status"] == "FAILED", \
        "status=%s" % results["status"]


def _t_mock_bad_status(tmp):
    results = run_mock(os.path.join(tmp, "mock_badst"),
                       scenario="bad_status")
    return results["status"] == "FAILED", \
        "status=%s" % results["status"]


def _t_mock_nonfinite(tmp):
    results = run_mock(os.path.join(tmp, "mock_nf"),
                       scenario="nonfinite")
    return results["status"] == "FAILED", \
        "status=%s" % results["status"]


def _t_cost_estimate():
    est = estimate_costs()
    feas = all(v.get("feasible_within_stage_limit")
               for v in est["groups"].values())
    incl = est.get(
        "total_including_monitoring_and_evidence_s")
    ok = (feas and est["total_estimate_s"] > 0
          and incl is not None
          and abs(incl - (est["total_estimate_s"]
                          + est["monitoring_wait_"
                                "upper_bound_s"]
                          + est["evidence_saving_"
                                "planning_allowance_s"]))
              < 1e-9
          and abs(est["monitoring_wait_upper_bound_s"]
                  - 43 * POLL_INTERVAL_S) < 1e-9
          and est["total_including_monitoring_and_"
                  "evidence_feasible_within_stage_limit"]
              is True)
    return ok, (
        "total estimate %.1f s, all groups feasible: "
        "%s; including monitoring wait (+%.0f s) and "
        "evidence saving (+%.0f s allowance): %.1f s"
        % (est["total_estimate_s"], feas,
           est["monitoring_wait_upper_bound_s"],
           est["evidence_saving_planning_allowance_s"],
           incl if incl is not None else -1))


# --- the twelve F482 regression tests -------------------------------

def _t_auth_finalized_accepted(tmp):
    """F482 test 1: a correctly authorized FINALIZED
    manifest is accepted -- the authorized run path exists
    and is exercised (the mock run stands in for the
    integration itself)."""
    man_path = os.path.join(tmp, "finalized.json")
    _path, run_id = finalize_manifest(path=man_path)
    man, loaded_id = load_finalized_manifest(path=man_path)
    verdict_path = os.path.join(
        tmp, "verdict_test.md")
    verdict_id = "EVP/TEST-0001-R"
    with open(verdict_path, "w", encoding="utf-8") as fh:
        fh.write("# test verdict\n\nVerdict: %s\n"
                 "The limited supplement is authorized "
                 "for this test.\n" % verdict_id)
    auth = {"authorized": True, "verdict": verdict_id,
            "scope": SUPPLEMENT_SCOPE,
            "manifest_sha256": run_id,
            "verdict_file": os.path.basename(verdict_path),
            "verdict_file_sha256":
                bii_run.sha256_file(verdict_path)}
    auth_path = os.path.join(tmp, "auth.json")
    bii_run.save_json_atomic(auth_path, auth)
    ok, rec = check_supplement_authorization(
        man, loaded_id, auth_path=auth_path, base_dir=tmp)
    if not ok:
        return False, "authorization rejected: %s" % rec
    results = run_mock(os.path.join(tmp, "mock_auth"))
    return results["status"] == "COMPLETED", (
        "authorized finalized manifest accepted "
        "(run_id %s); mock execution status=%s"
        % (run_id[:12], results["status"]))


def _t_auth_tampered_manifest_rejected(tmp):
    """F482 test 2: after authorization, any change to the
    finalized manifest breaks the hash binding and is
    rejected."""
    man_path = os.path.join(tmp, "finalized2.json")
    _path, run_id = finalize_manifest(path=man_path)
    verdict_path = os.path.join(tmp, "verdict2.md")
    verdict_id = "EVP/TEST-0002-R"
    with open(verdict_path, "w", encoding="utf-8") as fh:
        fh.write("Verdict: %s\n" % verdict_id)
    auth = {"authorized": True, "verdict": verdict_id,
            "scope": SUPPLEMENT_SCOPE,
            "manifest_sha256": run_id,
            "verdict_file": os.path.basename(verdict_path),
            "verdict_file_sha256":
                bii_run.sha256_file(verdict_path)}
    auth_path = os.path.join(tmp, "auth2.json")
    bii_run.save_json_atomic(auth_path, auth)
    man = bii_run.load_json(man_path)
    man["purpose"]["F480-1"] = "tampered after " \
                               "authorization"
    bii_run.save_json_atomic(man_path, man)
    try:
        _man2, run_id2 = load_finalized_manifest(
            path=man_path)
    except SupplementError:
        return True, ("the tampered manifest no longer "
                      "loads as the finalized document")
    ok, reason = check_supplement_authorization(
        _man2, run_id2, auth_path=auth_path, base_dir=tmp)
    return (not ok) and run_id2 != run_id, (
        "tampered manifest rejected: %s" % reason)


def _t_run_id_is_file_hash(tmp):
    """F482 test 3: the supplement_run_id equals the
    SHA-256 of the saved finalized manifest file."""
    man_path = os.path.join(tmp, "finalized3.json")
    _path, run_id = finalize_manifest(path=man_path)
    _man, loaded_id = load_finalized_manifest(
        path=man_path)
    file_hash = bii_run.sha256_file(man_path)
    ok = run_id == loaded_id == file_hash
    return ok, ("run_id == loaded id == file SHA-256: "
                "%s" % ok)


def _t_runner_change_rejected():
    """F482 test 4: a changed approved runner (or RHS) is
    rejected -- exercised on a tampered COPY through the
    same check verify_identity uses."""
    expected = bii_run.sha256_file(bii_run.SELF_PATH)
    ok_now = _file_hash_problem(bii_run.SELF_PATH,
                                expected,
                                "approved runner")
    tmpf = bii_run.SELF_PATH + ".test_copy"
    try:
        with open(bii_run.SELF_PATH, "rb") as fh:
            data = fh.read()
        with open(tmpf, "wb") as fh:
            fh.write(data + b"\n")
        bad = _file_hash_problem(tmpf, expected,
                                 "approved runner (copy)")
    finally:
        if os.path.exists(tmpf):
            os.remove(tmpf)
    return ok_now is None and bad is not None, (
        "untampered file passes; the tampered copy is "
        "rejected: %s" % bad)


def _t_environment_mismatch_rejected():
    """F482 test 5: an environment record that disagrees
    with the current environment is rejected."""
    parent = load_parent_manifest()
    good = _environment_problems(
        parent.get("environment"), _stable_environment())
    fake = dict(_stable_environment())
    fake["python_version"] = "0.0.0-test"
    bad = _environment_problems(parent.get("environment"),
                                fake)
    return not good and bool(bad), (
        "the real records agree; the falsified record is "
        "rejected (%d problems)" % len(bad))


def _t_child_files_preserved(tmp):
    """F482 test 6: the supplement monitoring loop keeps
    the child's complete files on success AND on failure
    (a stand-in child script stands in for the approved
    child entry point, so the monitoring loop itself --
    placement, preservation, return contract -- is what
    is exercised; no integration runs)."""
    child_src = os.path.join(tmp, "standin_child.py")
    with open(child_src, "w", encoding="utf-8") as fh:
        fh.write(STANDIN_CHILD_SOURCE)
    saved = bii_run.SELF_PATH
    run_dir = os.path.join(tmp, "run_child")
    os.makedirs(run_dir, exist_ok=True)
    outcomes = []
    try:
        bii_run.SELF_PATH = child_src
        for mode, want_ok in (("ok", True),
                              ("fail", False)):
            unit_dir = os.path.join(run_dir, "units",
                                    "mock-" + mode)
            os.makedirs(unit_dir, exist_ok=True)
            try:
                payload, watch, docs = _run_unit_supp(
                    {}, "supplement", "a1",
                    {"mode": mode},
                    time.monotonic() + 600.0, run_dir,
                    unit_dir, "mock-" + mode)
                got_ok = True
            except bii_run.UnitFail as exc:
                docs = exc.child_docs
                got_ok = False
            files_ok = all(
                os.path.exists(os.path.join(unit_dir, f))
                for f in ("child_args.json",
                          "child_output.json",
                          "child_log.txt"))
            docs_ok = docs is not None \
                and docs.get("present") \
                and ("payload" in docs
                     and "meta" in docs)
            outcomes.append(got_ok == want_ok
                            and files_ok and docs_ok)
    finally:
        bii_run.SELF_PATH = saved
    return all(outcomes), ("child files preserved and "
                           "the full document set returned "
                           "on success and on failure: %s"
                           % outcomes)


STANDIN_CHILD_SOURCE = '''\
import json
import sys


def main():
    kind, args_path, out_path = sys.argv[2:5]
    with open(args_path, encoding="utf-8") as fh:
        doc = json.load(fh)
    mode = doc.get("mode", "ok")
    print("stand-in child log line (mode=%s)" % mode)
    if mode == "ok":
        out = {"ok": True,
               "meta": {"kind": kind, "standin": True},
               "payload": {"echo": mode}, "error": None}
    else:
        out = {"ok": False,
               "meta": {"kind": kind, "standin": True},
               "payload": None,
               "error": "RuntimeError: stand-in failure"}
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh)


if __name__ == "__main__":
    main()
'''


def _t_stop_unconfirmed_blocks(tmp):
    """F482 test 7: after a STOP_UNCONFIRMED, a later unit
    start is refused until the recorded group is
    confirmed gone; the clear path then works."""
    run_dir = os.path.join(tmp, "run_stop")
    os.makedirs(os.path.join(run_dir, "units"),
                exist_ok=True)
    state = {"state": "STOP_UNCONFIRMED", "unit": "mock",
             "kind": "a1",
             "stop_unconfirmed": {
                 "pgid": 999999999, "rc": None,
                 "stop_reason": "test"}}
    _save_run_state(run_dir, state)
    blocked = False
    try:
        _run_unit_supp({}, "supplement", "a1", {},
                       time.monotonic() + 600.0, run_dir,
                       os.path.join(run_dir, "units",
                                    "mock2"), "mock2")
    except bii_run.StageFail:
        blocked = True
    ok_clear, reason = _clear_stop_unconfirmed(run_dir)
    return blocked and ok_clear, (
        "later start blocked: %s; resolution: %s"
        % (blocked, reason))


def _t_mock_none_sample_count(tmp):
    """F482 test 8a: an UNKNOWN (None) sample count stops
    the run (it is not passed over)."""
    results = run_mock(os.path.join(tmp, "mock_none"),
                       scenario="none_sample_count")
    return results["status"] == "FAILED", \
        "status=%s" % results["status"]


def _t_incomplete_evidence_kept(tmp):
    """F482 test 9: an exception during the recomputation
    still leaves the incomplete results and the evidence
    manifest on disk (the fault is injected by replacing
    the recomputation step for this test only)."""
    out = os.path.join(tmp, "mock_broken_recompute")
    saved = globals()["_recompute_and_compare"]

    def broken(results, parent, analyses, plan=None):
        raise RuntimeError("injected recomputation "
                           "failure (test)")

    globals()["_recompute_and_compare"] = broken
    try:
        results = run_mock(out)
    finally:
        globals()["_recompute_and_compare"] = saved
    ev = os.path.join(out, "evidence_manifest.json")
    ok = results["status"] == "INCOMPLETE" \
        and os.path.exists(ev) \
        and "recomputation_error" in results
    return ok, ("status=%s, evidence manifest present: "
                "%s" % (results["status"],
                        os.path.exists(ev)))


def _t_mp_tiny_difference():
    """F482 test 10: a multiprecision difference of
    1e-30 on the value 1 is NOT classified exact."""
    big = "1." + "0" * 29 + "1"
    out = _cmp_scalar(big, "1")
    mp_part = out.get("multiprecision", {})
    ok = mp_part.get("kind") == "differs"
    return ok, ("1+1e-30 vs 1 in multiprecision: %s "
                "(the float64 part reads %s, which is "
                "exactly why the *_mp fields are compared "
                "in multiprecision)"
                % (mp_part.get("kind"),
                   out["float64"].get("kind")))


def _t_bool_none_vs_false():
    """F482 test 11: None (UNKNOWN) and False are
    distinguished, never conflated."""
    a = _cmp_bool(None, False)
    b = _cmp_bool(False, False)
    c = _cmp_bool(None, None)
    ok = a["kind"] == "not_comparable" \
        and b["kind"] == "exact" \
        and c["kind"] == "both_unknown"
    return ok, ("None vs False: %s; False vs False: %s; "
                "None vs None: %s"
                % (a["kind"], b["kind"], c["kind"]))


# --- the F483 regression tests --------------------------------

def _t_finalized_env_mismatch_rejected(tmp):
    """F483-1: when a finalized manifest is in play, ITS
    environment record is the one verified -- an
    environment that differs only in the finalized
    manifest is rejected."""
    man_path = os.path.join(tmp, "fin_env.json")
    _p, _rid = finalize_manifest(path=man_path)
    man, _id = load_finalized_manifest(path=man_path)
    good = [p for p in verify_identity(finalized=man)
            if "environment" in p]
    bad_man = json.loads(json.dumps(man))
    bad_man["environment"] = dict(bad_man["environment"])
    bad_man["environment"]["python"] = "0.0.0-falsified"
    bad = [p for p in verify_identity(finalized=bad_man)
           if "environment" in p]
    return not good and bool(bad), (
        "the finalized environment record is verified "
        "directly: the genuine record gives %d "
        "environment problems, the falsified one %d"
        % (len(good), len(bad)))


class _FakeClock:
    """A controllable monotonic clock for the watchdog
    tests: sleep() advances the clock."""

    def __init__(self, t0):
        self.now = t0

    def monotonic(self):
        return self.now

    def sleep(self, s):
        self.now += s


class _FakeProc:
    """A mock child process for the watchdog tests:
    poll() reports the exit once the mock clock reaches
    the exit instant (never, when exit_at is None)."""

    def __init__(self, clock, exit_at, rc=0):
        self.pid = 987654321
        self._clock = clock
        self._exit_at = exit_at
        self._rc = rc

    def poll(self):
        if self._exit_at is not None \
                and self._clock.now >= self._exit_at:
            return self._rc
        return None


def _t_watchdog_deadline_judgment(tmp):
    """F483-2: the ported watchdog's deadline judgement
    around the effective deadline, exercised with a mock
    clock, a mock process and a mock group observation
    (no integration, no real process is started):
    an exit before the stop margin completes normally;
    an exit first observed after the stop procedure
    started is a deadline exceedance, never a normal
    completion; a group that never empties after SIGKILL
    ends the watch inside the window as STOP_UNCONFIRMED
    and blocks a later start."""
    saved = (time.monotonic, time.sleep,
             bii_run._group_live_members,
             globals()["_start_child_supp"],
             globals()["DELTA_MARGIN_S"],
             globals()["TERM_GRACE_S"],
             globals()["POLL_INTERVAL_S"])
    outcomes = []
    try:
        globals()["DELTA_MARGIN_S"] = 2.0
        globals()["TERM_GRACE_S"] = 1.0
        globals()["POLL_INTERVAL_S"] = 0.1
        t00 = 100000.0
        for label, exit_after, want in (
                ("exit before the stop margin", 5.0, "ok"),
                ("exit after SIGTERM, before the "
                 "deadline", 9.0, "deadline_exceeded"),
                ("never exits; group never empties",
                 None, "stop_unconfirmed")):
            clock = _FakeClock(t00)
            time.monotonic = clock.monotonic
            time.sleep = clock.sleep
            exit_at = None if exit_after is None \
                else t00 + exit_after
            proc = _FakeProc(clock, exit_at)

            def fake_start(kind, args_path, out_path,
                           log_path, _proc=proc):
                return _proc

            globals()["_start_child_supp"] = fake_start

            def fake_members(pgid, _clock=clock,
                             _exit=exit_at):
                if _exit is not None \
                        and _clock.now >= _exit:
                    return []
                return [int(pgid)]

            bii_run._group_live_members = fake_members
            run_dir = os.path.join(
                tmp, "wd_" + str(len(outcomes)))
            unit_dir = os.path.join(run_dir, "units",
                                    "u1")
            os.makedirs(unit_dir, exist_ok=True)
            with open(os.path.join(unit_dir,
                                   "child_output.json"),
                      "w", encoding="utf-8") as fh:
                json.dump({"ok": True, "meta": {},
                           "payload": {"x": 1},
                           "error": None}, fh)
            deadline = t00 + 10.0
            try:
                _payload, watch, _docs = _run_unit_supp(
                    {}, "supplement", "a1", {}, deadline,
                    run_dir, unit_dir, "u1")
                got = "ok"
                detail = watch.get(
                    "termination_confirmation_state")
            except bii_run.UnitFail as exc:
                got = exc.kind
                detail = (exc.watch or {}).get(
                    "failure_kind")
            except bii_run.StopUnconfirmed as exc:
                got = "stop_unconfirmed"
                detail = "watch ended at +%.2fs of the " \
                    "10s window" % (clock.now - t00)
                try:
                    _run_unit_supp(
                        {}, "supplement", "a1", {},
                        clock.monotonic() + 100.0,
                        run_dir, unit_dir, "u2")
                    got = "stop_unconfirmed_but_restart_" \
                          "allowed"
                except bii_run.StageFail:
                    detail += "; later start refused"
            outcomes.append((label, got == want, got,
                             detail))
    finally:
        time.monotonic = saved[0]
        time.sleep = saved[1]
        bii_run._group_live_members = saved[2]
        globals()["_start_child_supp"] = saved[3]
        globals()["DELTA_MARGIN_S"] = saved[4]
        globals()["TERM_GRACE_S"] = saved[5]
        globals()["POLL_INTERVAL_S"] = saved[6]
    ok = all(o[1] for o in outcomes)
    return ok, "; ".join(
        "%s -> %s (%s)" % (o[0], o[2], o[3])
        for o in outcomes)


def _t_cross_run_gate(tmp):
    """F483-3: the cross-run gate -- a supplement run
    with an unresolved STOP_UNCONFIRMED under a
    DIFFERENT run_id blocks a new start; a RUNNING
    record whose parent is gone is recovered by the
    gate; a corrupt state record blocks; an unresolved
    formal stop record blocks."""
    root = os.path.join(tmp, "gate_root")
    os.makedirs(root)
    clean_formal = os.path.join(tmp, "formal_clean.json")
    bii_run.save_json_atomic(
        clean_formal,
        {"stages": {},
         "prestart_record": {"status": "COMPLETED"}})
    rd1 = os.path.join(root, "run_old")
    os.makedirs(rd1)
    _save_run_state(rd1, {
        "state": "STOP_UNCONFIRMED", "unit": "u",
        "kind": "a1",
        "stop_unconfirmed": {"pgid": 987654320}})
    b1 = _cross_run_blockers(root=root,
                             formal_results_path=clean_formal)
    _save_run_state(rd1, {"state": "STOP_RESOLVED",
                          "unit": "u", "kind": "a1"})
    b2 = _cross_run_blockers(root=root,
                             formal_results_path=clean_formal)
    rd2 = os.path.join(root, "run_stale")
    os.makedirs(rd2)
    _save_run_state(rd2, {
        "state": "RUNNING", "unit": "u", "kind": "a1",
        "pgid": 987654319, "child_start_time": None})
    b3 = _cross_run_blockers(root=root,
                             formal_results_path=clean_formal)
    st2 = _load_run_state(rd2)
    recovered = bool(st2) \
        and st2.get("state") == "RECOVERED"
    rd3 = os.path.join(root, "run_corrupt")
    os.makedirs(rd3)
    with open(os.path.join(rd3, "run_state.json"),
              "w", encoding="utf-8") as fh:
        fh.write("{ not json")
    b4 = _cross_run_blockers(root=root,
                             formal_results_path=clean_formal)
    bad_formal = os.path.join(tmp, "formal_bad.json")
    bii_run.save_json_atomic(
        bad_formal,
        {"stages": {"BIi-S": {
            "status": "STOP_UNCONFIRMED", "units": []}},
         "prestart_record": {"status": "COMPLETED"}})
    b5 = _cross_run_blockers(
        root=os.path.join(tmp, "gate_empty"),
        formal_results_path=bad_formal)
    ok = bool(b1) and not b2 and not b3 and recovered \
        and bool(b4) and bool(b5)
    return ok, (
        "unresolved stop under another run_id blocks: "
        "%s; resolved: %s; stale RUNNING recovered by "
        "the gate: %s (blockers %s); corrupt record "
        "blocks: %s; formal unresolved stop blocks: %s"
        % (bool(b1), not b2, recovered, bool(b3),
           bool(b4), bool(b5)))


def _t_validation_exception_kept(tmp):
    """F483-4: an exception raised by the payload
    validation itself is recorded as an incomplete run
    (the results on disk are FAILED, never left
    RUNNING), and the evidence manifest exists."""
    out = os.path.join(tmp, "mock_valexc")
    saved = globals()["_validate_unit_payload"]

    def raising(unit, payload):
        raise RuntimeError("injected validation "
                           "failure (test)")

    globals()["_validate_unit_payload"] = raising
    try:
        results = run_mock(out)
    finally:
        globals()["_validate_unit_payload"] = saved
    disk = bii_run.load_json(
        os.path.join(out, "results.json"))
    ev = os.path.join(out, "evidence_manifest.json")
    ok = results["status"] == "FAILED" \
        and disk["status"] == "FAILED" \
        and os.path.exists(ev)
    return ok, ("status=%s (on disk %s), evidence "
                "manifest present: %s"
                % (results["status"], disk["status"],
                   os.path.exists(ev)))


def _t_report_real_schema():
    """F483-4: render_report works on the ACTUAL
    judge_global schema -- the parent record's own
    judgment entry -- with no KeyError."""
    parent = load_parent_results()
    prec = parent_case_record(parent, SM_CASES[0])
    results = {
        "status": "COMPLETED", "units": {},
        "cases": {SM_CASES[0]: {
            "judgment_vs_ref3_method1":
                prec["judgment_vs_ref3"],
            "reference_checks_pass":
                prec["reference_checks_pass"],
            "dlambda_series": {"method1": {
                "samples": [0],
                "max_abs_err_arcsec": 0.0}}}},
        "linked_control_F480_1": None}
    man = {"parent_run_id": PARENT_RUN_ID,
           "execution_units": [None] * 48}
    text = render_report(results, man, "0" * 64)
    ok = "global RMS max" in text \
        and "delta-lambda max" in text
    return ok, ("the report renders from the real "
                "judge_global schema (groups / "
                "dlambda_max_abs_err_arcsec)")


def _t_mp_1e_minus_80():
    """F483-5: a multiprecision difference of 1e-80 is
    classified differs at the 200-digit working
    precision (at 50 digits it vanished)."""
    big = "1." + "0" * 79 + "1"
    out = _cmp_scalar(big, "1")
    mp_part = out.get("multiprecision", {})
    ok = mp_part.get("kind") == "differs"
    return ok, ("1+1e-80 vs 1 in multiprecision: %s "
                "(abs_diff_mp %s)"
                % (mp_part.get("kind"),
                   mp_part.get("abs_diff_mp")))


def _t_comparison_coverage(tmp):
    """F483-5: the comparison record contains the S/M
    two-arm improvement ratios and the BIi-L D_21 maxima
    and 201-sample series comparison; the supplement's
    L record carries the unreferenced delta-lambda
    series (reference fields null) and the S/M records
    the A2 delta-lambda series."""
    out = os.path.join(tmp, "mock_coverage")
    results = run_mock(out)
    comp = results["comparison_with_original"]
    sm_ent = comp["cases"][SM_CASES[0]]
    l_ent = comp["cases"][L_CASE]
    l_rec = results["cases"][L_CASE]
    sm_rec = results["cases"][SM_CASES[0]]
    checks = {
        "two-arm improvement ratios compared":
            "error_ratio_vs_method1"
            in sm_ent.get("two_arm", {}),
        "L D_21 compared":
            "D_21" in l_ent.get("D", {}),
        "L D_21 series compared":
            "D_r_series" in l_ent["D"]["D_21"],
        "false absent claim removed":
            not any("maxima only" in s for s in
                    l_ent.get("absent_in_parent", [])),
        "L dlambda series recorded, ref null":
            "method1_M1" in l_rec["dlambda_series"]
            and l_rec["dlambda_series"]["method1_M1"]
            ["samples"][0]["dlambda_ref_arcsec"] is None,
        "A2 dlambda series recorded":
            "a2_route1" in sm_rec["dlambda_series"]
            and "a2_route2" in sm_rec["dlambda_series"]}
    ok = all(checks.values()) \
        and results["status"] == "COMPLETED"
    return ok, "; ".join("%s: %s" % kv
                         for kv in checks.items())


def _t_full_run_path(tmp):
    """F483-1 / F483-4: the full run path -- a finalized
    manifest is authorized, loaded, statically verified,
    gated, executed through the FINALIZED unit list
    (mock executor) and completed through complete_run;
    the final artifacts exist, and COMPLETED is recorded
    only in the final results (after the recomputation
    the status is RECOMPUTED, not COMPLETED)."""
    man_path = os.path.join(tmp, "fin_full.json")
    _p, run_id = finalize_manifest(path=man_path)
    man, loaded_id = load_finalized_manifest(
        path=man_path)
    verdict_path = os.path.join(tmp, "verdict_full.md")
    verdict_id = "EVP/TEST-483-R"
    with open(verdict_path, "w", encoding="utf-8") as fh:
        fh.write("# test verdict\n\nVerdict: %s\n"
                 % verdict_id)
    auth = {"authorized": True, "verdict": verdict_id,
            "scope": SUPPLEMENT_SCOPE,
            "manifest_sha256": run_id,
            "verdict_file": os.path.basename(verdict_path),
            "verdict_file_sha256":
                bii_run.sha256_file(verdict_path)}
    auth_path = os.path.join(tmp, "auth_full.json")
    bii_run.save_json_atomic(auth_path, auth)
    ok_auth, rec = check_supplement_authorization(
        man, loaded_id, auth_path=auth_path, base_dir=tmp)
    if not ok_auth:
        return False, "authorization rejected: %s" % rec
    problems, _f = verify_static(finalized=man)
    if problems:
        return False, "static verification: %s" % problems
    blockers = _cross_run_blockers(
        root=os.path.join(tmp, "gate_empty2"),
        formal_results_path=bii_run.RESULTS_PATH)
    if blockers:
        return False, "cross-run gate: %s" % blockers
    run_dir = os.path.join(tmp, "run_full")
    os.makedirs(run_dir)
    bii_run.save_json_atomic(
        os.path.join(run_dir, "manifest.json"), man)
    bii_run.save_json_atomic(
        os.path.join(run_dir, "authorization.json"), rec)
    parent = load_parent_results()
    results = execute_plan(
        _make_mock_executor("clean"), parent, run_dir,
        plan=man["execution_units"])
    mid_status = results["status"]
    results = complete_run(run_dir, results, man, run_id)
    disk = bii_run.load_json(
        os.path.join(run_dir, "results.json"))
    artifacts = all(
        os.path.exists(os.path.join(run_dir, f))
        for f in ("results.json",
                  "comparison_with_original.json",
                  "report.md", "evidence_manifest.json"))
    ok = mid_status == "RECOMPUTED" \
        and results["status"] == "COMPLETED" \
        and disk["status"] == "COMPLETED" and artifacts
    return ok, ("after the recomputation: %s; final: "
                "%s; all final artifacts present: %s"
                % (mid_status, results["status"],
                   artifacts))



def run_selftests():
    tmp = tempfile.mkdtemp(prefix="bii_supp_test_")
    tests = [
        ("no deletion calls in this runner",
         _t_no_deletion_calls),
        ("unit plan shape (48 = 36+6+3+2+1)",
         _t_plan_shape),
        ("manifest is deterministic; parent "
         "authorization not reused",
         _t_manifest_deterministic),
        ("parent identity (manifest / results / runner)",
         _t_parent_identity),
        ("static verification incl. F482-2 identity",
         _t_static_clean),
        ("run refused without a supplement "
         "authorization", _t_auth_absent_rejected),
        ("isolated mock run completes end to end",
         lambda: _t_mock_clean(tmp)),
        ("mock: wrong sample count stops the run",
         lambda: _t_mock_bad_sample_count(tmp)),
        ("mock: non-ok A1 status stops the run",
         lambda: _t_mock_bad_status(tmp)),
        ("mock: non-finite samples stop the run",
         lambda: _t_mock_nonfinite(tmp)),
        ("cost estimate feasible for all groups",
         _t_cost_estimate),
        ("F482-1: a correctly authorized finalized "
         "manifest is accepted",
         lambda: _t_auth_finalized_accepted(tmp)),
        ("F482-1: a manifest changed after "
         "authorization is rejected",
         lambda: _t_auth_tampered_manifest_rejected(tmp)),
        ("F482-1: supplement_run_id is the finalized "
         "file's SHA-256",
         lambda: _t_run_id_is_file_hash(tmp)),
        ("F482-2: a changed approved-runner file is "
         "rejected", _t_runner_change_rejected),
        ("F482-2: an environment mismatch is rejected",
         _t_environment_mismatch_rejected),
        ("F482-3: child files preserved on success "
         "and on failure",
         lambda: _t_child_files_preserved(tmp)),
        ("F482-3/4: STOP_UNCONFIRMED blocks later "
         "starts until resolved",
         lambda: _t_stop_unconfirmed_blocks(tmp)),
        ("F482-4: an UNKNOWN (None) sample count "
         "stops the run",
         lambda: _t_mock_none_sample_count(tmp)),
        ("F482-4: a recomputation exception still "
         "leaves the incomplete evidence",
         lambda: _t_incomplete_evidence_kept(tmp)),
        ("F482-5: a 1e-30 multiprecision difference "
         "is not exact", _t_mp_tiny_difference),
        ("F482-5: None (UNKNOWN) is not False",
         _t_bool_none_vs_false),
        ("F483-1: the FINALIZED manifest's environment "
         "record is verified directly",
         lambda: _t_finalized_env_mismatch_rejected(tmp)),
        ("F483-2: the ported watchdog's deadline "
         "judgement (mock clock / process / group)",
         lambda: _t_watchdog_deadline_judgment(tmp)),
        ("F483-3: the cross-run gate (other run_id, "
         "stale RUNNING recovery, corrupt record, "
         "formal side)", lambda: _t_cross_run_gate(tmp)),
        ("F483-4: a validation exception leaves a "
         "recorded incomplete run",
         lambda: _t_validation_exception_kept(tmp)),
        ("F483-4: the report renders from the real "
         "judge_global schema", _t_report_real_schema),
        ("F483-5: a 1e-80 multiprecision difference "
         "is differs at 200 digits",
         _t_mp_1e_minus_80),
        ("F483-5: comparison coverage (two-arm "
         "improvement ratios, BIi-L D_21 series, "
         "delta-lambda series)",
         lambda: _t_comparison_coverage(tmp)),
        ("F483-1/4: the full run path (authorize -> "
         "finalized plan -> artifacts -> COMPLETED)",
         lambda: _t_full_run_path(tmp)),
    ]
    out = []
    for name, fn in tests:
        try:
            ok, detail = fn()
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, "%s: %s" % (
                type(exc).__name__, exc)
        out.append({"test": name, "pass": bool(ok),
                    "detail": detail})
    return out


# ----------------------------------------------------------------------
# commands
# ----------------------------------------------------------------------

def cmd_plan():
    man = build_manifest()
    path = DRAFT_MANIFEST_PATH
    with open(path, "wb") as fh:
        fh.write(bii_run.canonical_bytes(man))
    print(json.dumps({
        "draft_manifest": path,
        "draft_manifest_sha256":
            bii_run.sha256_file(path),
        "note": ("draft only: the run_id is fixed by "
                 "the finalize command, which writes "
                 "the finalized manifest file; its "
                 "SHA-256 is the supplement_run_id "
                 "(F482-1)"),
        "units": len(man["execution_units"]),
        "parent_run_id": man["parent_run_id"],
        "authorization": man["authorization"]["status"]},
        indent=1))
    return 0


def cmd_finalize():
    problems, _facts = verify_static()
    if problems:
        print(json.dumps({"finalize": "REFUSED",
                          "problems": problems}, indent=1))
        return 2
    path, run_id = finalize_manifest()
    print(json.dumps({
        "finalized_manifest": path,
        "supplement_run_id": run_id,
        "note": ("the finalized manifest's SHA-256 is "
                 "the supplement_run_id; the run "
                 "command loads this file and never "
                 "rebuilds it (F482-1). The integration "
                 "itself remains NOT_AUTHORIZED until a "
                 "supplement authorization names this "
                 "hash.")}, indent=1))
    return 0


def cmd_verify():
    finalized = None
    if os.path.exists(FINALIZED_MANIFEST_PATH):
        try:
            finalized, _rid = load_finalized_manifest()
        except SupplementError as exc:
            print(json.dumps({"verify": "FAILED",
                              "problems": [str(exc)]},
                             indent=1))
            return 2
    problems, facts = verify_static(finalized=finalized)
    print(json.dumps({"verify": "PASS" if not problems
                      else "FAILED",
                      "problems": problems, "facts": facts},
                     indent=1))
    return 0 if not problems else 2


def cmd_selftest():
    out = run_selftests()
    print(json.dumps(out, indent=1))
    bad = [t for t in out if not t["pass"]]
    print("selftest: %d/%d passed"
          % (len(out) - len(bad), len(out)))
    return 0 if not bad else 2


def cmd_mock(out_dir=None):
    out_dir = out_dir or os.path.join(
        HERE, "_supplement_mock_out")
    results = run_mock(out_dir)
    print(json.dumps({"mock_out": out_dir,
                      "status": results["status"],
                      "units": len(results["units"])},
                     indent=1))
    return 0 if results["status"] == "COMPLETED" else 2


def cmd_run():
    # F482-1: the finalized manifest is LOADED, never
    # rebuilt; the run_id is its file hash.
    try:
        man, run_id = load_finalized_manifest()
    except SupplementError as exc:
        print(str(exc))
        return 2
    ok, auth = check_supplement_authorization(man, run_id)
    if not ok:
        print("REFUSED: %s" % auth)
        return 2
    problems, _facts = verify_static(finalized=man)
    if problems:
        print("REFUSED (static verification): %s"
              % problems)
        return 2
    run_dir = os.path.join(HERE, "supplement", run_id)
    if os.path.exists(run_dir):
        print("REFUSED: the supplement run directory "
              "already exists (%s); a supplement run is "
              "not silently repeated" % run_dir)
        return 2
    # The shared single-instance lock (F482-3): held for
    # the whole run; the approved runner's _acquire_lock
    # raises StageFail when the formal runner (or another
    # supplement run) holds it.
    lock = bii_run._acquire_lock()
    try:
        # F483-3: under the lock, before any child is
        # started, every existing supplement run and the
        # formal run's records are checked for unresolved
        # stops; a RUNNING record whose parent is gone is
        # recovered by the gate itself.
        blockers = _cross_run_blockers()
        if blockers:
            print("REFUSED (cross-run recovery gate): %s"
                  % blockers)
            return 2
        os.makedirs(run_dir)
        bii_run.save_json_atomic(
            os.path.join(run_dir, "manifest.json"), man)
        bii_run.save_json_atomic(
            os.path.join(run_dir, "authorization.json"),
            auth)
        parent = load_parent_results()
        # F483-1: the units executed are the FINALIZED
        # manifest's list, not a regenerated plan
        results = execute_plan(
            _real_executor(run_dir), parent, run_dir,
            plan=man["execution_units"])
        results["supplement_run_id"] = run_id
        results["authorization_verdict"] = auth["verdict"]
        bii_run.save_json_atomic(
            os.path.join(run_dir, "results.json"), results)
        _write_evidence_manifest(run_dir, results)
        # F483-4: COMPLETED is recorded only after the
        # comparison file, the report and the evidence
        # manifest have all been written
        results = complete_run(run_dir, results, man,
                               run_id)
    finally:
        bii_run._release_lock(lock)
    print(json.dumps({"supplement_run_id": run_id,
                      "status": results["status"],
                      "run_dir": run_dir}, indent=1))
    return 0 if results["status"] == "COMPLETED" else 2


def cmd_status():
    root = os.path.join(HERE, "supplement")
    out = {"supplement_root": root, "runs": []}
    if os.path.exists(FINALIZED_MANIFEST_PATH):
        try:
            _man, run_id = load_finalized_manifest()
            out["finalized_manifest"] = {
                "path": FINALIZED_MANIFEST_PATH,
                "supplement_run_id": run_id}
        except SupplementError as exc:
            out["finalized_manifest"] = {"error": str(exc)}
    if os.path.isdir(root):
        for name in sorted(os.listdir(root)):
            run_dir = os.path.join(root, name)
            rp = os.path.join(run_dir, "results.json")
            ent = {"run_id": name,
                   "status": None,
                   "recovery": _recovery_block(run_dir)}
            if os.path.exists(rp):
                ent["status"] = bii_run.load_json(
                    rp).get("status")
            out["runs"].append(ent)
    print(json.dumps(out, indent=1))
    return 0


def cmd_clear_stop(run_id):
    run_dir = os.path.join(HERE, "supplement", run_id)
    # F483-3: the resolution runs under the shared lock,
    # like every start decision, and the resolution
    # record is reflected in the run's evidence manifest
    lock = bii_run._acquire_lock()
    try:
        ok, reason = _clear_stop_unconfirmed(run_dir)
        if ok:
            rp = os.path.join(run_dir, "results.json")
            results = bii_run.load_json(rp) \
                if os.path.exists(rp) else {"status": None}
            _write_evidence_manifest(run_dir, results)
    finally:
        bii_run._release_lock(lock)
    print(json.dumps({"cleared": ok, "detail": reason},
                     indent=1))
    return 0 if ok else 2


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd = argv[1]
    if cmd == "plan":
        return cmd_plan()
    if cmd == "finalize":
        return cmd_finalize()
    if cmd == "verify":
        return cmd_verify()
    if cmd == "selftest":
        return cmd_selftest()
    if cmd == "mock":
        return cmd_mock(argv[2] if len(argv) > 2
                        else None)
    if cmd == "run":
        return cmd_run()
    if cmd == "status":
        return cmd_status()
    if cmd == "clear-stop" and len(argv) > 2:
        return cmd_clear_stop(argv[2])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
