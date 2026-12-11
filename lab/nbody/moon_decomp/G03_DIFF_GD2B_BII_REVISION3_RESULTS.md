# G03-DIFF GD-2b B-ii — EVP-470 source re-audit (2nd) revision results

Date: 2026-12-11. Basis: verdict EVP/1-20261211-470 (source
re-audit, 2nd round, REVISE; 6 items closed, 7 left open:
R2-A, R2-B, R2-C, R3-B, R4-B, R7-B, R7-C) and implementation
specification v6 (`G03_DIFF_BII_FORMAL_SPEC_v6.md`, EVP-438
ACCEPT_WITH_CONDITIONS; the specification itself is NOT
modified). Scope: the runner `g03diff_gd2b_bii_run.py`. The
dedicated RHS file required NO change in this round: every
open item lives in the runner (process management, lock,
provenance assembly, deadline judgement, record processing,
completion conditions); the RHS's monotonic-clock reference
entries were closed as R4-A in EVP-470 and are untouched.
The physical model, the formal pass/fail criteria, the case
table and the main method A1 are unchanged. The closed items
(R1-A, R3-A, R4-A, R4-C, R6, R7-A) were not modified.

No pre-start, no reference integration and no formal time
integration was executed (not authorised). Verification was
limited to py_compile, the fixed-hash re-verification, and
the abnormal-input regression suite described below (38
checks, all passing), which exercises the revised code paths
with fabricated documents, real process groups and stubbed
integration-bearing units — the EVP-444 revision precedent.
One stubbed `cmd_prestart` call in the suite wrote the
runner's results report (`G03_DIFF_GD2B_BII_RESULTS.md`,
a "not started" stub) via the production report path; the
file was removed immediately after the suite ran, and the
directory holds no results / manifest / lock / unit
artefacts from this round.

Environment of the verification (measured): Python 3.12.3,
NumPy 1.26.4, mpmath 1.2.1.

## Revised files (measured after revision)

| file | before | after |
|---|---|---|
| `g03diff_gd2b_bii_run.py` | 132,972 B, SHA-256 `7ef8a040ef5c74cb6a3ccf6d10b212ab41b940d0a11e5a9b0b2f77de1f1c2fdd` | 161,994 B, SHA-256 `f9da2ab88d57318a63504ab1ac5f93a9a4c44bb9c257b442965af10d9c33fc30` |
| `g03diff_gd2b_bii_rhs.py` | 28,403 B, SHA-256 `48db180129df9d04df558d5d96c5d7c44e7667b99b86dc740a443d5850771e1a` | unchanged (28,403 B, SHA-256 `48db180129df9d04df558d5d96c5d7c44e7667b99b86dc740a443d5850771e1a`) |

All 17 FIXED_HASHES re-verified after the revision: no
problems (the frozen files, the case table and specification
v6 are unchanged).

## R2-A (F470-1) — UNKNOWN must block in the aggregate judgement

- `_terminate_group` now records `alive_at_check` as a
  TRI-STATE: True (live members observed), False (the group
  was observed empty, or its PGID verifiably recycled), or
  None (the group state could not be observed — UNKNOWN),
  with a matching `group_state` string. The previous
  `bool(members)` coercion turned None into False.
- `recover_parent_lost` now computes `blocked` by the single
  rule her verdict prescribes: recovery is blocked when ANY
  checked group's `confirmed` is not True. The previous
  conjunction (`alive_at_check` AND NOT confirmed) is gone,
  so an UNKNOWN group falls on the blocked side by
  construction, not by a flag a receiver can drop.
- Regression: with the group observation forced to failure
  (members None, identity readable), the group record shows
  `alive_at_check` None / `group_state` "unknown" /
  `confirmed` not True, `recovery.blocked` is True, the
  blocked state is persisted to the results document, and
  `require_stage` refuses the stage start from that state.
  Positive control (group observed gone): confirmed True,
  blocked False.

## R2-B (F470-2) — pre-start keeps STOP_UNCONFIRMED

- `cmd_prestart` catches `StopUnconfirmed` in its own
  branch, before the ordinary-failure branch. The pre-start
  record's status is then set to STOP_UNCONFIRMED, and
  `current_unit_pgid` / `current_unit_start_time` are NOT
  cleared: the unconfirmed group stays under management and
  the record stays in the next-start recovery scan set
  (RUNNING / STOP_UNCONFIRMED / PARENT_LOST). The failure is
  recorded with `failure_kind: "stop_unconfirmed"`. An
  ordinary unit failure still ends FAILED with the PGID
  cleared (its termination was confirmed inside `_run_unit`).
- Regression: `cmd_prestart` exercised with all
  integration-bearing units stubbed — a stub unit that
  registers a PGID and raises StopUnconfirmed leaves the
  persisted pre-start record STOP_UNCONFIRMED with the PGID
  intact; a subsequent `recover_parent_lost` re-scans that
  record and resolves it once the group is gone (blocked
  False). Contrast run (stub raises UnitFail): FAILED, PGID
  cleared.

## R2-C — flock exclusion and PGID identity

- The single-instance lock is now `fcntl.flock()`
  (LOCK_EX | LOCK_NB) on the lock file, held on the open fd
  for the parent process's whole lifetime (the existing
  main() structure). The create-then-write race window of
  the O_EXCL form is closed; the kernel releases a dead
  holder's lock, so no stale-takeover decision exists. The
  holder PID is still written into the file (after the lock
  is held) for diagnosis. On release the lock FILE is not
  deleted (deleting it would let a later opener lock a fresh
  inode while an earlier holder still holds the unlinked
  one).
- PGID identity in `_terminate_group` is restructured
  members-first: a group observed empty needs no signal and
  no identity (extinction is directly observed; a recycled
  holder is recorded when visible). Before ANY signal to a
  group with live members, the leader's recorded start time
  must be positively re-obtained and equal: if it cannot be
  obtained, or a different process occupies the PGID, the
  group is NOT signalled and the stop stays unconfirmed.
  The identity is re-verified again immediately before
  SIGKILL: a changed start time during the grace period
  aborts the kill (the record stays unconfirmed).
- Regression (real process groups): (a) start time forced
  unobtainable with members alive → unconfirmed, process
  NOT signalled and still alive; (b) start time forced
  different (recycled) with members alive → unconfirmed,
  `pgid_reused` recorded, process still alive; (c) identity
  confirmed → the group is terminated and confirmed;
  (d) a SIGTERM-ignoring group whose leader start time
  changes during the (shortened) grace period → SIGKILL is
  not sent (`t_kill` absent), stop unconfirmed, process
  alive. Lock: a holder process in a separate interpreter
  holds the flock; a concurrent acquire in the test process
  is refused (StageFail); after the holder dies, reacquire
  succeeds with no takeover; the lock file still exists
  after release.

## R3-B (F470-3) — provenance no longer fails on B0

- The manifest provenance's initial state and mu are now
  taken by `_provenance_initial_state` directly from the
  case table's `initial_state` and `constants` records —
  the quantities common to every case — WITHOUT building
  any case's forcing. The previous form called
  `canonical_inputs_ld` on the table's first case
  (B0@I-S, beta null) and failed deterministically in
  `decimal_to_mpf(None)`.
- Regression: the old path is confirmed to raise ValueError
  on B0@I-S; the new helper returns (r0, u0, mu) with mu
  equal to the case table's constants value, no exception.

## R3-B (F470-4) — real source files; the Kepler anchor

- Provenance sources corrected to the REAL files the fixed
  case table's constants name, resolved from the constants
  strings (first token = path, relative to the repository
  root): the initial state from
  `lab/nbody/moon_decomp/stage5_B_yearly.npz`
  (364,458 B, SHA-256
  `823ffd1280020e7baa7e37683dec78e3b226e0687f65c3587000acb916f7f581`),
  GM from `lab/nbody/final/asteroid_ic_j2000.npz`
  (4,176 B, SHA-256
  `66ae50a6981addd16d287c841bb65ae3c6799f103eed94f132e2e6d178320fbf`).
  Both hashes are computed and fixed into the manifest at
  pre-start; a missing source file is a pre-start failure.
  The duplicate recording of the case table for both
  sources is gone (the case table is still recorded, as
  itself, for identification).
- The μ = 0 record is renamed to what it is:
  `base_arm_mu0_closed_form` — the §1.3 confirmation item 1
  closed form (uniform rectilinear motion r0 + u0·t at
  μ = 0), with an explicit note that it is NOT the §2
  base-arm Kepler anchor.
- Reuse investigation (recorded honestly): gate2's passed
  Kepler records — `kepler_vs_ref3_base` and the gate
  stages' base-arm judgements — cover the Taylor
  reference's base arm and the gate line's float64 core,
  with the same (r0, u0, μ). Neither exercises this
  runner's dedicated RHS base arms (`_accel_ld` via RHS-1 /
  RHS-2 in longdouble), so the reuse conditions for the §2
  anchor are NOT met and no existing record is substituted.
- The prescribed independent check is therefore
  IMPLEMENTED: a new pre-start unit `kepler_anchor` and
  `run_kepler_anchor` integrate RHS-1 / RHS-2 for
  B2-1e-09@I-S at the case's ACTUAL μ (δ(0) = 0, one
  period, 9 samples, M1) and compare the base arms against
  the analytic Kepler solution
  (`g03diff_gd2b_ref.kepler_reference`, dps 80, the
  gate-line construction), normalised by (a, S_u), both
  routes' maxima required ≤ 3e-10 (the §1.3 threshold
  applied to the base groups; §2 fixes no separate numeric
  criterion). It is wired into `cmd_prestart` after the
  §1.3 anchor and into the manifest provenance as
  `kepler_anchor`.
- NOT EXECUTED: this check runs as part of pre-start,
  whose execution is not authorised; it has therefore not
  been run, and no anchor measurement is claimed for it.
  Its judging logic is covered only to the extent of
  py_compile and the unit's registration in the child-unit
  table. This part of R3-B is implemented-but-unexecuted
  and is recorded as such, not as a passed check.

## R4-B — deadline checked at confirmation; INCOMPLETE

- `_run_unit` now checks the effective deadline AT
  termination confirmation as well: a unit whose exit is
  first observed after the effective deadline (the poll
  loop can break out on the leader's exit before the stop
  trigger is evaluated) raises `UnitFail` with
  kind / watch `failure_kind` = "deadline_exceeded" — never
  a normal completion. Deadline exceedance and ordinary
  computation failure are identified distinctly
  (`deadline_exceeded` vs `unit_failure`, on both the
  exception and the watch), and the watch records
  `deadline_source` ("stage" when the stage deadline is the
  binding bound, else "unit").
- `cmd_stage`: a failure caused by reaching the STAGE cap
  (a `stage_deadline` budget exhaustion, or a
  `deadline_exceeded` whose source is the stage) leaves the
  stage INCOMPLETE — per specification §6 — instead of
  FAILED; `require_stage` refuses re-execution of an
  INCOMPLETE stage under the same run_id with an explicit
  message (a new pre-start / new run_id is required). An
  ordinary failure or a unit-cap exceedance remains FAILED.
- Measured costs: every duration this runner measures
  itself is now on CLOCK_MONOTONIC (`time.monotonic`) —
  the canonical stepper record, the restoration unit and
  the two-arm unit (the reference entries were unified in
  EVP-444 R4-A) — and the stepper record names its clock
  (`wall_clock`). The cost estimate's basis records that
  the gate2 / audit precedent walls were recorded by those
  frozen runners on their own clocks and enter only as
  proportional precedents.
- Regression (stub child processes through the real
  `_run_unit`): (a) a child whose exit is first observed
  after the effective deadline, stop never triggered →
  `deadline_exceeded`, stop_triggered False, termination
  confirmed; (b) the same with the stage deadline binding →
  `deadline_source` "stage" (the INCOMPLETE predicate
  input); (c) an immediately failing child →
  `unit_failure`, `deadline_exceeded` False; (d) a child
  still running at the deadline → stop procedure executed,
  `deadline_exceeded`, termination confirmed;
  (e) `require_stage` refuses a fabricated INCOMPLETE stage
  under the same run_id, naming the new-run_id requirement.

## R7-B — multiprecision self-differences and D_nonlinear

- `_refs_for_case` now keeps the reference units' mpf
  sample strings and builds mpf matrices (`_mp_matrix`,
  parsed at 200 digits). The setting self-differences
  (reference (3) and variational, digits and
  integration-setting directions), the identification
  floor, and D_nonlinear are computed IN MULTIPRECISION:
  `_mp_delta_self` (the reference_selfcheck group-RMS form,
  scales from the Decimal case table), `_mp_dmax` (the D
  normalisation (a, S_u), position / velocity separated),
  and `_mp_d_nonlinear` (finite response minus variational
  response). Subtraction, dimensionless normalisation and
  aggregation all happen in mpf under workdps 200;
  conversion to float happens only after aggregation, for
  the report records (the mpf maxima are also kept as
  strings). Thresholds and identification conditions are
  unchanged (criterion 0.01 × the judgment bound; floor
  identifiability at 10×).
- The float64 arrays are retained as the separate
  comparison path: `judge_global`, D_var and the
  d_quantities form are computed as before, and the
  float64 D_nonlinear is kept in the case record as
  `D_nonlinear_f64_comparison` next to the multiprecision
  `D_nonlinear` that the ladder judgement consumes.
- Regression (pure multiprecision arithmetic): with
  a = 1 + 2^-100 and b = 1, the mpf difference is exactly
  2^-100 while the float64 difference is exactly 0.0;
  `_mp_delta_self` on such rows returns
  sqrt((2^-100)^2 / 3) ≈ 4.5545e-31 > 0; `_mp_d_nonlinear`
  returns D_r_max = 2^-100 ≈ 7.88860905221e-31 > 0 (the
  value her verdict's mock arithmetic identified);
  `_mp_dmax` returns the floor component 2^-100, not zero
  — the identification floor cannot collapse through
  float64 rounding.

## R7-C — BIi-L completion conditions and the conclusion

- The H1 completion condition now requires H1's normal
  completion: `h1_completed_without_stop` (H1 route 1 unit
  status "ok"), alongside the existing finiteness of the
  self-convergence record.
- The D_21 condition requires more than non-None:
  `d21_recorded` holds only when D_21's maxima and series
  are all finite AND its identification state is on record.
  The stage record now carries `D_21_identification`:
  NOT_ASSESSABLE against a reference floor (BIi-L takes no
  reference (3); D_21 is recorded as a measured difference,
  not a reference-verified value), with its finiteness
  flag. Reference accuracy remains NOT_ASSESSABLE, as
  before.
- The conclusion sentence is LINKED to the evaluated
  conditions: when every condition holds it reads
  "COMPLETED with NOT_ASSESSABLE as to reference accuracy
  (section 4.2)…"; otherwise it reads "INCOMPLETE: the
  section 4.2 completion conditions are not all met
  (failed: …)…" and names the failed conditions. The
  machine state and the human-facing conclusion can no
  longer diverge.
- Regression (`_stage_l_body` with units stubbed to
  fabricated records): all conditions met → gate_pass True,
  conclusion COMPLETED, D_21 identification recorded; with
  H1's unit status set to non-ok → gate_pass False,
  `h1_completed_without_stop` False, conclusion INCOMPLETE
  naming the failure, NOT_ASSESSABLE retained.

## Regression suite

`/tmp/bii_rev3_tests.py` (25,396 B, SHA-256
`34757a8ebe13165a46cd38d3ec5108c4b84b7a7320612729689dd6c7a09643ea`):
38 checks, 38 passed, 0 failed. Coverage, per her
instruction, is the abnormal inputs — unobservable state,
missing records, lock contention, deadline exceedance,
precision loss, the beta-null case — followed through to
the final judgements they govern (recovery blocked,
stage-start refusal, pre-start recovery membership,
INCOMPLETE and same-run_id refusal, gate_pass and the
conclusion sentence), not a repetition of the normal path.
Normal-path behaviour is otherwise unchanged except where
an item above says so; the frozen files and specification
v6 are byte-identical to before (all 17 FIXED_HASHES
re-verified).

## Not executed / not implemented (honest record)

- Pre-start, the analytic anchors (§1.3 and the new §2
  Kepler anchor unit), every reference integration and the
  formal time integration: NOT EXECUTED (not authorised).
  The Kepler anchor check of R3-B is implemented in code
  and wired into pre-start, but unexecuted; no measurement
  is claimed for it.
- Nothing else in the seven items is left unimplemented.
