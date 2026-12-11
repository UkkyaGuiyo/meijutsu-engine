# G03-DIFF GD-2b B-ii — EVP-472 source re-audit (3rd) revision results

Date: 2026-12-11. Basis: verdict EVP/1-20261211-472 (source
re-audit, 3rd round, REVISE; 3 items closed — R2-A, R2-B,
R7-C, with the flock lock, F470-3 and the mu = 0 anchor
naming also closed — and 7 findings left open in 4 items:
F472-1 and F472-2 (R2-C), F472-3 and F472-4 (R3-B), F472-5
(R4-B), F472-6 and F472-7 (R7-B)) and implementation
specification v6 (`G03_DIFF_BII_FORMAL_SPEC_v6.md`, EVP-438
ACCEPT_WITH_CONDITIONS; the specification itself is NOT
modified). Scope: the runner `g03diff_gd2b_bii_run.py`. The
dedicated RHS required NO change in this round either, and
`g03diff_gd2b_ref.py` is byte-identical to before (it is
only ADDED to the runner's fixed-hash set, F472-3). The
physical model, the case table, the main method A1, the
formal pass/fail criteria and the identification condition
(D > 10F) are unchanged. The closed items (R1-A, R2-A, R2-B,
R3-A, R4-A, R4-C, R6, R7-A, R7-C, F470-3, the exclusive
lock, the anchor naming) were not redesigned.

Her summary for this round: do not touch the integrator;
concentrate on "never treating what cannot be confirmed as
a success" and "carrying the computed evidence correctly to
the final judgement". Every fix below is on one of those two
lines.

No pre-start, no reference integration and no formal time
integration was executed (not authorised). Verification was
limited to py_compile, the fixed-hash re-verification, and
the abnormal-input regression suite described below (58
checks, all passing), which exercises the revised code paths
with fabricated documents, real process groups and stubbed
integration-bearing units. One stubbed `cmd_prestart` call
in the suite wrote the runner's results report
(`G03_DIFF_GD2B_BII_RESULTS.md`, a "not started" stub) via
the production report path; the file was removed immediately
after the suite ran, and the directory holds no results /
manifest / lock / unit artefacts from this round.

Environment of the verification (measured): Python 3.12.3,
NumPy 1.26.4, mpmath 1.2.1.

## Revised files (measured after revision)

| file | before | after |
|---|---|---|
| `g03diff_gd2b_bii_run.py` | 161,994 B, SHA-256 `f9da2ab88d57318a63504ab1ac5f93a9a4c44bb9c257b442965af10d9c33fc30` | 175,723 B, SHA-256 `fb1c7db7c73e0b8ddd3377c189a1a6a9882eedf5354f77cc1efb5b56259cf32d` |
| `g03diff_gd2b_bii_rhs.py` | 28,403 B, SHA-256 `48db180129df9d04df558d5d96c5d7c44e7667b99b86dc740a443d5850771e1a` | unchanged (28,403 B, SHA-256 `48db180129df9d04df558d5d96c5d7c44e7667b99b86dc740a443d5850771e1a`) |
| `bii_rev3_regression_tests.py` | 25,396 B, SHA-256 `34757a8ebe13165a46cd38d3ec5108c4b84b7a7320612729689dd6c7a09643ea` | 37,805 B, SHA-256 `da541678abf21abedb2b3789067254e9c3abd7040f91fbd192180abc9fc9c046` |

All 18 FIXED_HASHES re-verified after the revision: no
problems (the frozen files, the case table and
specification v6 are unchanged; the set grew from 17 to 18
by the F472-3 addition below).

## Attachment required at the next submission

`g03diff_gd2b_ref.py` — 18,496 B, SHA-256
`b268fa1bf323c6d61af0461570200d7508e95a765ebadc1c4f28de5880d4204a`
(unchanged in this round; her verdict asks for it to be
attached at the next submission so the Kepler anchor's call
target, its identity and its leaf property can be checked).

## F472-1 / F472-2 (R2-C) — identity confirmation in positive form

- `_terminate_group` now computes the identity confirmation
  in POSITIVE form at BOTH signal gates:
  `identity_confirmed` is True only when the recorded leader
  start time is not None AND the re-obtained start time is
  not None AND the two are equal. While the group has live
  members, any other outcome sends NO signal and leaves the
  stop unconfirmed.
- F472-1: the SIGTERM gate no longer sits inside
  `expected_start_time is not None`. A missing recorded
  start time (None) is now a failure of the check, not a
  reason to skip it; the record names the reason (no
  recorded start time / re-read unobtainable / PGID recycled
  — the recycled case still sets `pgid_reused`).
- F472-2: the pre-SIGKILL re-verification uses the same
  positive form. An unobtainable re-read (None) no longer
  passes through to SIGKILL; SIGKILL is withheld and the
  stop stays unconfirmed.
- A group already observed empty still needs no signal and
  no identity (extinction directly observed); that path is
  unchanged.
- Regression (real process groups): (a) no recorded start
  time with members alive → unconfirmed, `identity_confirmed`
  False, no `t_request`, process alive and unsignalled;
  (b) a SIGTERM-ignoring group whose re-read before SIGKILL
  returns None → SIGTERM sent (`t_request` present), SIGKILL
  withheld (no `t_kill`), unconfirmed, process alive. Her two
  independent-inspection FAIL conditions are both in the
  suite. The four EVP-470 identity checks (unobtainable /
  recycled / confirmed / changed-during-grace) still pass
  unchanged.

## F472-3 (R3-B) — g03diff_gd2b_ref.py pinned

- `g03diff_gd2b_ref.py` (the Kepler anchor unit's import;
  `kepler_reference` produces the section 2 anchor's
  expectation) is added to FIXED_HASHES with its measured
  SHA-256 (above), so it is re-verified at every pre-start
  and stage start like the other dependencies
  (specification section 1.6). The file itself is not
  modified; no existing frozen file is modified.
- Regression: the entry is present, equals the file's
  actual SHA-256, and `verify_fixed_hashes()` returns no
  problems over all 18 entries.

## F472-4 (R3-B) — provenance sources re-verified at stage start

- New `_verify_provenance_sources(man)`, called from
  `require_stage` with the other re-verifications: the two
  provenance source files fixed into the pre-start manifest
  — the initial state's source
  (`lab/nbody/moon_decomp/stage5_B_yearly.npz`, 364,458 B)
  and the GM source (`lab/nbody/final/asteroid_ic_j2000.npz`,
  4,176 B) — are re-hashed at stage start and compared with
  the manifest provenance records (`initial_state_source` /
  `gm_source`). A missing provenance record, a missing
  file, or a hash mismatch raises StageFail and refuses the
  stage start: a source changed or lost after pre-start no
  longer flows silently into a stage.
- Regression (fabricated manifest / authorisation, the real
  provenance records): valid provenance admits the stage
  start (positive control); a tampered GM-source hash is
  refused naming the provenance failure; a provenance file
  path that does not exist is refused likewise. The two
  pre-existing fabricated manifests in the suite gained the
  real provenance record, so the EVP-470 refusal checks
  (blocked recovery, INCOMPLETE re-execution) still decide
  on their own grounds.

## F472-5 (R4-B) — the three states of stop confirmation

- `_run_unit` now distinguishes the three states on the
  watch record, with the within-window outcome in its own
  fields (`termination_confirmed_within_window`,
  `termination_confirmation_state`) and the actual
  confirmation time (`t_confirmed_s`) always preserved:
  1. extinction confirmed INSIDE the window →
     `confirmed_within_window`; the ordinary paths are
     unchanged (a normal completion, or the EVP-470 R4-B
     deadline_exceeded UnitFail when the stop procedure
     ran).
  2. extinction confirmed only AFTER the window closed,
     with the stop procedure running → the unit raises
     StopUnconfirmed with `termination_confirmed` True,
     `termination_confirmed_within_window` False and state
     `stop_unconfirmed_resolved`: the group is confirmed
     gone (so recovery is not blocked by it), but the unit
     remains incomplete, the stage is STOP_UNCONFIRMED, and
     re-execution requires a new run_id — the unit no
     longer escapes the STOP_UNCONFIRMED rule as a plain
     FAILED UnitFail. Previously the poll loop's
     leader-exit break ran before the window-expiry check,
     so a group whose extinction was first observed after
     the deadline was recorded as a normal
     `termination_confirmed: True` unit failure.
  3. still unconfirmed at the window's close →
     `stop_unconfirmed` (unchanged outcome; the state
     fields are now recorded explicitly), later units not
     started.
- The next-start recovery resolution record carries the
  same distinction (`termination_confirmation_state`:
  `stop_unconfirmed_resolved` when the groups are confirmed
  gone only at recovery, `stop_unconfirmed` while they are
  not), while the record remains INCOMPLETE and the
  new-run_id requirement is maintained, as before.
- A leader exit first observed after the deadline WITHOUT
  any stop procedure remains the EVP-470 R4-B
  deadline-exceeded-at-confirmation case (that part was
  PASS in her verdict); its watch now records
  `confirmed_after_window` honestly in the state field.
- Regression (stub child processes through the real
  `_run_unit`): a SIGTERM-ignoring child is SIGKILLed and
  the confirming poll lands after the effective deadline
  (measured `t_confirmed_s` ≈ 3.55 s against a 2.0 s
  deadline) → StopUnconfirmed (not UnitFail),
  `stop_unconfirmed_resolved`, within-window False,
  confirmation time preserved; the within-window contrast
  (stop completes inside the window) → deadline_exceeded
  UnitFail with `confirmed_within_window` recorded. The
  four EVP-470 R4-B checks still pass unchanged.

## F472-6 (R7-B) — _mp_delta_self validates its inputs

- Before any comparison, `_mp_delta_self` now checks: both
  series non-empty; equal sample counts; every row exactly
  6 components; every component finite (NaN and ±inf
  rejected); both scales finite and strictly positive. Any
  violation raises ValueError naming the self-difference
  NOT_ASSESSABLE — it stops the judgement path
  (`_refs_for_case` propagates it and the stage fails with
  the record) instead of returning a fabricated zero. The
  previous form returned 0.0 for an empty series, dropped
  NaN components through False comparisons, and truncated
  the longer series through zip().
- Regression: empty series, a NaN component, an infinite
  component, a length mismatch, a 5-component row, and a
  zero / negative scale each raise ValueError; the EVP-470
  positive control (1 + 2^-100 vs 1 keeps 2^-100) still
  passes unchanged.

## F472-7 (R7-B) — the final identification judgement in multiprecision

- New `_identification_mp(d_str, floor_str)`: one ladder
  identification judgement, D > 10 * F, evaluated on the
  mpf values kept on record (`D_r_max_mp` / `D_u_max_mp`
  against the floor's `r_mp` / `u_mp`), parsed and compared
  under workdps 200. The identification condition itself is
  unchanged (section 3.1); only the precision of the final
  judgement changes. A missing mpf value returns None and
  the case is recorded not identifiable — an absent value
  is never promoted to a judgement.
- The beta ladder in `_stage_sm_body` now consumes this
  helper for `identifiable_r` / `identifiable_u` and
  records the basis (`identification_basis`,
  `identification_mp`). The float64 D values remain only
  where they belong: the report record and the exponent
  fit (a report quantity), fed — as before — by the cases
  the multiprecision judgement identified.
- Regression (her boundary arithmetic): with F = 1 and
  D = 10 + 2^-100, `_identification_mp` returns True while
  the same judgement in float64 is False (control, in the
  suite); D = 10 exactly returns False (strict >); a
  missing value returns None.

## Regression suite

`bii_rev3_regression_tests.py` (37,805 B, SHA-256
`da541678abf21abedb2b3789067254e9c3abd7040f91fbd192180abc9fc9c046`):
58 checks, 58 passed, 0 failed — the 38 EVP-470 checks
unchanged in substance (two fabricated manifests gained the
real provenance record F472-4 now requires) plus 20 new
checks for the abnormal conditions of this round: the two
identity-deficiency conditions of F472-1 / F472-2, the
fixed-hash and stage-start provenance checks of F472-3 /
F472-4 (including the positive control), the after-window
confirmation of F472-5 (with its within-window contrast),
the six invalid-input classes of F472-6, and the boundary
values of F472-7 (with the float64 control). Coverage, per
her instruction, follows the abnormal inputs through to the
final judgements they govern — signal withheld, stage start
refused, STOP_UNCONFIRMED instead of FAILED, the judgement
path stopped as NOT_ASSESSABLE, and the identification
verdict itself — not a repetition of the normal path.
Normal-path behaviour is otherwise unchanged except where
an item above says so; the frozen files and specification
v6 are byte-identical to before (all 18 FIXED_HASHES
re-verified).

## Not executed / not implemented (honest record)

- Pre-start, the analytic anchors (§1.3 and the §2 Kepler
  anchor unit), every reference integration and the formal
  time integration: NOT EXECUTED (not authorised).
- Nothing else in the seven findings is left unimplemented.
