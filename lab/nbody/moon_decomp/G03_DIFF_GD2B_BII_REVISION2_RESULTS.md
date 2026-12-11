# G03-DIFF GD-2b B-ii — EVP-444 source re-audit revision (R1-A–R7-C) results

Date: 2026-12-11. Basis: verdict EVP/1-20261211-444 (source
re-audit of the EVP-440 revision, REVISE) and implementation
specification v6 (`G03_DIFF_BII_FORMAL_SPEC_v6.md`, EVP-438
ACCEPT_WITH_CONDITIONS; the specification itself is NOT
modified and no v7 was created). Scope: the two files under
audit only. The physical model, the formal pass/fail criteria,
the case table and the main method A1 are unchanged; every
change below makes the implementation execute the approved
specification correctly. No frozen file was modified (all 17
FIXED_HASHES re-verified after the revision: no problems). No
pre-start, no reference integration and no formal time
integration was executed; verification was limited to
py_compile, the conversion-only checks and the unit-level
checks stated per item below.

Environment of the verification (measured): Python 3.12.3,
NumPy 1.26.4, mpmath 1.2.1.

## Revised files (measured after revision)

| file | before | after |
|---|---|---|
| `g03diff_gd2b_bii_run.py` | 106,980 B, SHA-256 `289a35fde3b1f0dfd560879eca1e3f62b520d0860c76522153c1c2fd890bf3fc` | 132,972 B, SHA-256 `7ef8a040ef5c74cb6a3ccf6d10b212ab41b940d0a11e5a9b0b2f77de1f1c2fdd` |
| `g03diff_gd2b_bii_rhs.py` | 25,925 B, SHA-256 `5be1378466f9dcf2b47b3b25d3e7cf686fc36609b3fb4019cde920781b92d16f` | 28,403 B, SHA-256 `48db180129df9d04df558d5d96c5d7c44e7667b99b86dc740a443d5850771e1a` |

## R1-A — formal conversion identity test (§1.7)

- `_unit_convtest` was rewritten from the round-trip form to
  the formal test of specification §1.7. For every component
  it converts the longdouble value with the production exact
  conversion (`longdouble_to_mpf_exact`, itself unchanged)
  and checks that the difference against an INDEPENDENT truth
  is exactly zero, evaluated two ways: (a) multiprecision
  subtraction at 200 digits against the truth rebuilt as an
  mpf from a struct-based decomposition of the raw bytes
  (`_struct_decompose`, a code path independent of the RHS
  module's numpy-bytes decomposition), and (b) exact
  `Fraction` arithmetic on the converted value's own
  (sign, mantissa, exponent) decomposition versus the
  struct + Fraction truth — the independent struct + Fraction
  confirmation method recorded in the EVP-440 revision
  results, now built into the production convtest.
- Coverage: the canonical initial state (r0, u0) and mu, and
  the a_p of EVERY B-ii case in the case table — all distinct
  forcing values actually handed to A1 (7 cases × 3
  components), not only the β = 1e-9 representative. Probes
  with information in the last mantissa bits: 1 + 2^-63,
  1 − 2^-64, 1 + 2^-64, −(1 + 2^-63). The legacy
  `mpf(float(x))` contrast on 1 + 2^-63 is recorded and must
  be nonzero.
- `check_conversion_identity` now judges the per-component
  records; the per-component results (label, value, mpf
  difference, Fraction difference, zero flag) are part of
  the record fixed into the pre-start manifest.
- Verification (in-process, conversion only): 28 components
  + 4 probes, all differences exactly 0 by both methods;
  legacy contrast nonzero; checker `ok` True. The same unit
  was also run through the real child-spawn path (see R2-B)
  with the same result.

## R2-A — PARENT_LOST recovery re-scan

- `recover_parent_lost` now treats stages in PARENT_LOST
  state as recovery targets for as long as any of their
  recorded groups is unconfirmed. Previously the stage was
  rewritten RUNNING → PARENT_LOST first, so on the NEXT
  start it fell outside the scan; a stop confirmation that
  failed at the first recovery could never be resolved and
  every later start was refused forever. PARENT_LOST (and
  STOP_UNCONFIRMED) records now gain `recovery_resolutions`
  entries on every scan, and `blocked` is recomputed from
  the groups actually checked.
- Verification (fabricated results documents in /tmp, real
  process groups): a PARENT_LOST stage with a dead PGID is
  re-scanned, resolved, `blocked` False; a RUNNING stage with
  a dead parent becomes PARENT_LOST; a PARENT_LOST stage
  whose recorded group is a live `sleep` process group has
  that group terminated and confirmed gone on the re-scan.

## R2-B — pre-start process management

- Pre-start units now run under a persisted pre-start record
  (`results["prestart_record"]`: status, parent PID, current
  unit PGID + leader start time, unit watches), created and
  saved BEFORE the first pre-start unit runs. `_up` is the
  pre-start counterpart of `_u` (watch appended and persisted
  also on failure, before the exception propagates);
  `cmd_prestart` and `run_anchor` route their units through
  it. Next-start recovery scans the pre-start record exactly
  like a stage record (RUNNING / STOP_UNCONFIRMED /
  PARENT_LOST), so a parent lost during pre-start leaves the
  same recoverable evidence and blocks later starts the same
  way.
- Verification: the convtest unit run through the real
  child-spawn path via `_up` — the watch (PGID, leader start
  time, termination_confirmed True) is present in the
  persisted pre-start record.

## R2-C — exclusion, live/dead parent distinction, stop evidence, PGID reuse

- Single-instance lock: the parent commands take an
  exclusive lock file (`g03diff_gd2b_bii_runner.lock`,
  holder PID recorded). A lock held by a live runner process
  refuses the new invocation; a lock left by a dead holder is
  stale, reported, and taken over.
- Live vs dead parent: stage records (and the pre-start
  record) now store `parent_pid`. During recovery, a RUNNING
  record whose parent is a live runner process is NOT marked
  PARENT_LOST; it is reported as `active_stages` and
  `require_stage` / `cmd_prestart` refuse to start until it
  resolves.
- Stop evidence: on an unconfirmed stop the watch now
  preserves `last_observed_group_state` (members + observation
  time); `_terminate_group` likewise records the last
  observed state at failure.
- Observation failure ≠ extinction: `_group_live_members`
  returns None ("unknown") when a /proc observation is
  incomplete (a read failure other than a process vanishing
  mid-scan); every caller treats None as NOT gone.
- PGID reuse: unit watches record the leader's /proc start
  time at spawn. Before recovery sends any termination
  request to a recorded group, `_terminate_group` compares
  the current leader's start time with the recorded one; a
  mismatch means the recorded group is gone and its PGID was
  recycled — the unrelated process is NOT signalled, and the
  record states this (`pgid_reused`).
- Verification: lock refusal against a live holder process
  (command line identifying it as this runner) and stale
  takeover after the holder's death; reuse guard — a live
  `sleep` group addressed with a wrong expected start time
  was left running and recorded `pgid_reused`.

## R3-A — environment re-verification target

- `require_stage` re-verifies `manifest["environment"]` (the
  record `capture_environment` fixed into the manifest at
  pre-start). The previous form read
  `prestart.get("environment", {})` — a key that does not
  exist — so the comparison ran against an empty dict and
  could never report a difference. A missing or empty
  manifest environment record is now refused at stage start,
  and `environment_matches` independently fails closed: the
  comparison is made against the REQUIRED field set, a
  missing required field is a difference, and an empty or
  non-dict saved record is a failure, never "no differences".
- Verification through the real `require_stage` path with
  fabricated manifests: empty environment → refused; missing
  environment → refused; a real captured environment passes
  the environment step (the run then refuses only at the
  absent authorisation, as designed). Unit level:
  `environment_matches({})` and `(None)` report the
  missing/empty failure; a fresh capture matches with no
  differences; a capture with one field deleted reports
  `missing environment field: numpy`.

## R3-B — manifest provenance and authorisation-file fixing

- The pre-start manifest gains a `provenance` section: the
  SHA-256 of the initial state's source file, the SHA-256 of
  GM's source file (both are the fixed case table, named
  explicitly per item), the extracted initial state at full
  precision (r0, u0, mu as lossless longdouble strings), and
  the base arm's Kepler anchor record — `run_anchor` now
  emits `kepler_base_arm` (the mu = 0 closed form and the
  RHS-1 / RHS-2 base-group maxima against it), which is
  fixed both inside the anchor record and in the manifest
  provenance.
- §8 step (4) completed: the authorisation JSON must name
  the final-authorisation verdict file (`verdict_file`,
  relative to this directory) and its SHA-256
  (`verdict_file_sha256`); `check_authorization` verifies
  the verdict file's identity itself, and pins the
  authorisation file's own SHA-256 into the results document
  at the first stage start that verifies it — a later change
  to either file under the same run_id fails closed.
- Verification with fabricated files through the real
  `require_stage` / `check_authorization` paths: full pass
  with the authorisation pinned; tampering with the verdict
  file → hash-mismatch refusal; changing the authorisation
  file after pinning → refusal.

## R4-A — Taylor reference clock unification

- New RHS entry `integrate_arms_mpvec_monotonic`: the frozen
  Taylor engine's `integrate_arms_mpvec` stepping loop
  reproduced exactly (same series machinery —
  `tay._step_arms` / `_arm_coeffs` / `_tail3` / `_eval3`,
  same step-size update rule, same initial step) with the
  time management alone unified to `time.monotonic()`
  (CLOCK_MONOTONIC), the construction the variational entry
  already uses. The frozen engine file is NOT modified.
  `integrate_ref3_exact`, `integrate_ref3_mpvec` and
  `local_exact_exact` now route through it, so every
  reference-(3) cost cap on the runner's paths runs on the
  monotonic clock, with the parent watchdog as the outer
  stop.
- Verification: py_compile; the entry binds against the
  frozen machinery (empty sample list returns without
  stepping — no reference integration was executed).

## R4-B — effective deadline as an absolute monotonic instant

- `_run_unit` holds the effective deadline as an absolute
  instant on the monotonic clock:
  D_effective = min(D_unit, D_reference, D_stage) — the unit
  cap and, for reference units, the reference cap are both
  carried by the caller's cap, and the stage deadline
  arrives as an absolute monotonic instant; no remainder is
  carried over between units. The stop-confirmation window
  now runs until the effective deadline itself (§5.3 item 4:
  SIGTERM by deadline − 120 s, SIGKILL by deadline − 60 s,
  confirmation window until the deadline), replacing the
  previous "SIGKILL + 60 s" window.
- Verification: the real child-spawn run of the convtest
  unit under the new watchdog completes with
  termination_confirmed True and the recorded deadline equal
  to the applicable cap.

## R4-C — BIi-L continuous integration

- `_stage_l_body` no longer chains 25 per-period span units
  with integrator restarts. Each (setting, route) run — M1
  route 1, M1 route 2, H1 route 1 — is ONE `a1` execution
  unit: one continuous `CanonicalStepper.integrate` call
  over the case's whole sample grid (1 case × 1 method ×
  1 setting × 1 precision route, §5.3 item 1). The
  `a1_span` child unit was removed, and the records now
  describe the execution form as continuous.

## R6 — lossless high-precision string storage

- `_ld_str`: `format(x, '.21e')` → `np.format_float_scientific
  (x, unique=True, trim='k')`. Measured on this environment's
  NumPy 1.26.4: the old rendering fails to round-trip 994 of
  996 random finite longdouble bit patterns (1 + 2^-63 renders
  as `1.000000000000000000000e+00` and parses back to exactly
  1.0 — the tail information is lost, as the verdict observed
  on NumPy 2.3.5); the unique=True rendering round-trips ALL
  of them. Re-verified after the change on the runner's own
  functions: 1,470 finite values (random bit patterns plus
  1 + 2^-63, 1 − 2^-64, ±0, negatives), 0 failures through
  `_ld_str` → `_ld_of`.
- `_mp_str`: `format(v, '.<digits>e')` → `mp.nstr(v,
  digits + 10, strip_zeros=False)`. The old form raises
  TypeError on this environment's mpmath 1.2.1 (measured:
  `format(mpf, '.40e')` → "unsupported format string passed
  to mpf.__format__"). Re-verified: 200 random mpf values at
  dps 120 round-trip with 0 failures through `_mp_str` →
  `_mp_of` at the production digit counts. The same broken
  `format(mpf, ...)` pattern in `_ap_expectation_independent`
  (the runner-side method-A expectation) was unified to
  `mp.nstr` as well. The full path — input, computation,
  storage, restoration, judgement — was re-checked with
  these renderings (the convtest of R1-A exercises the
  storage/restoration of every dynamical input at full
  precision).

## R7-A — per-case stop judgement (BIi-S / BIi-M)

- `_stage_sm_body` judges each case's mandatory conditions
  as soon as the case ends, PERSISTS the case record into
  the results document, and only then decides the next
  case's start: a failing case stops the stage at that point
  (`stopped_after_case`), later cases are not started, and
  `gate_pass` requires every case of the stage to have run
  and passed. (The previous form ran all cases first and
  judged afterwards.)
- Verification (simulated `_case_sm`, middle case failing):
  exactly the first two cases were started, the third was
  not; the persisted results document contains the two
  completed case records at the stop point; `gate_pass`
  False.

## R7-B — variational reference, third setting

- `_refs_for_case` runs the variational reference at the
  same three settings as reference (3): main (dps 80 /
  1e-40), digits check (dps 120 / 1e-40) and
  integration-setting check (dps 120 / 1e-50). The
  `varmp_self_integ` self-difference check was added (it is
  picked up by `gate.reference_checks_pass`, which iterates
  all checks), and the identification floor now includes the
  variational digits-vs-setting pair. The cost estimate
  reflects the third setting: the probe A' precedent sum is
  dps80_tol40 + dps120_tol40 + dps120_tol50.
- Verification: `estimate_costs` on the real gate2 / audit
  records yields the variational precedent
  31.84272861480713 s, exactly the sum of the three A'
  settings.

## R7-C — BIi-L stage completion judgement

- `_stage_l_body` evaluates every §4.2 completion condition
  from the actual records — M1 completed without stop
  (both routes' unit status ok), self-convergence recorded
  (finite M1-vs-H1 group maxima), two-arm spread recorded
  (both settings successful, finite spread), D_21 recorded,
  and the local verification's E_control mismatch count
  equal to zero (previously recorded but unused) — and
  returns `gate_pass` as their conjunction (previously
  None). `cmd_stage` now marks a stage COMPLETED only when
  `gate_pass` is strictly true; otherwise the stage is
  INCOMPLETE (this applies to BIi-S / BIi-M as well, per
  R7-A). The BIi-L conclusion form is unchanged (COMPLETED
  with NOT_ASSESSABLE as to reference accuracy; never a
  reference-accuracy PASS).

## State after this revision

Both files compile (`py_compile` OK). All 17 FIXED_HASHES
re-verify clean, so no frozen input — including the frozen
Taylor engine and specification v6 — was touched. No
results / manifest / lock / unit files were left in the
directory by the verification (all fabricated state lived in
/tmp; the one real child-spawn check removed its unit files
on success, as designed). The revision is ready for
re-submission for source re-audit (EVP-444 sequence) with the
new SHA-256 values above. Pre-start remains NOT executed and
NOT authorised by this revision.
