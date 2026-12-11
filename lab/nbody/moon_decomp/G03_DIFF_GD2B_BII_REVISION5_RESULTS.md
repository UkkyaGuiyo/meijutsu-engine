# G03-DIFF GD-2b B-ii — EVP-473 source re-audit (4th) revision results

Date: 2026-12-11. Basis: verdict EVP/1-20261211-473 (source
re-audit, 4th round, REVISE; of the 7 EVP-472 findings, 5
closed, and 2 left open as partial PASS: F472-5 and F472-6)
and implementation specification v6
(`G03_DIFF_BII_FORMAL_SPEC_v6.md`, EVP-438
ACCEPT_WITH_CONDITIONS; the specification itself is NOT
modified). Scope, as directed by the verdict: the revision
is limited to those 2 items, and to the runner
`g03diff_gd2b_bii_run.py` only. The dedicated RHS, the
integrator, the computation precision, the physical model,
the case table and the closed items were not touched. The
identification condition itself (D > 10F) is unchanged.

No pre-start, no reference integration and no formal time
integration was executed (not authorised). Verification was
limited to py_compile, the fixed-hash re-verification, and
the abnormal-input regression suite described below (68
checks, all passing), which exercises the revised code
paths with fabricated documents, a scripted mock clock,
real process groups and stubbed integration-bearing units.
One stubbed `cmd_prestart` call in the suite wrote the
runner's results report (`G03_DIFF_GD2B_BII_RESULTS.md`, a
"not started" stub) via the production report path; as in
the previous round, the file was removed immediately after
the suite ran, and the directory holds no results /
manifest / lock / unit artefacts from this round.

Environment of the verification (measured): Python 3.12.3,
NumPy 1.26.4, mpmath 1.2.1.

## Revised files (measured after revision)

| file | before | after |
|---|---|---|
| `g03diff_gd2b_bii_run.py` | 175,723 B, SHA-256 `fb1c7db7c73e0b8ddd3377c189a1a6a9882eedf5354f77cc1efb5b56259cf32d` | 183,500 B, SHA-256 `896dc7ba4cc18c703a188f1991a8a079b782128dbf603c83c2806f01c2ee18fa` |
| `g03diff_gd2b_bii_rhs.py` | 28,403 B, SHA-256 `48db180129df9d04df558d5d96c5d7c44e7667b99b86dc740a443d5850771e1a` | unchanged (28,403 B, SHA-256 `48db180129df9d04df558d5d96c5d7c44e7667b99b86dc740a443d5850771e1a`) |
| `bii_rev3_regression_tests.py` | 37,805 B, SHA-256 `da541678abf21abedb2b3789067254e9c3abd7040f91fbd192180abc9fc9c046` | 47,195 B, SHA-256 `e1f75c560e7461ee3a8f53cb10e322741a3cfa72787ab9b18520b3f6ea8d7d01` |

All 18 FIXED_HASHES re-verified after the revision: no
problems (the frozen files, the case table and
specification v6 are unchanged).

## F472-5 — the stop-confirmation instant is acquired once

The three states of stop confirmation (EVP-472 R4-B) were
accepted; what remained was a double (in fact triple)
acquisition of the confirmation instant in `_run_unit`:
the in-loop deadline judgement used one `time.monotonic()`
call, the STOP_UNCONFIRMED branch recorded a second, and
the post-loop record acquired a third. Her mock-clock
reproduction: the stop procedure triggered
(stop_triggered true), the recorded confirmation outside
the window (termination_confirmed_within_window False,
state confirmed_after_window) — yet the unit took the
ordinary UnitFail path instead of the STOP_UNCONFIRMED
resolution.

Fix (local, as directed; no redesign of deadline
management): the confirmation instant is acquired exactly
once, at the extinction observation in the poll loop, into
`t_confirmed`, and that same value now serves (a) the
in-loop deadline judgement (`t_confirmed > eff_deadline`),
(b) the `t_confirmed_s` recorded by the STOP_UNCONFIRMED
branch, and (c) the post-loop record
(`t_confirmed_s`, `termination_confirmed_within_window`,
the confirmation-state string, and the EVP-470 R4-B
deadline-exceeded judgement). A boundary crossing during
the acquisition can therefore no longer split the
judgement from the record: if the single acquired value is
past the deadline and the stop procedure was triggered,
the unit is STOP_UNCONFIRMED (resolved); if it is inside
the window, the record says so, with the same value. A
guarded fallback (`t_confirmed is None`) remains for a
hypothetical future loop exit that does not pass the
extinction branch; it is unreachable in the current loop
structure and is never a second acquisition on the
extinction path.

## F472-6 — expected sample count: bulk validation at the _refs_for_case boundary

The EVP-472 per-function validations (empty series, NaN /
infinite components, component-count and length mismatch,
non-positive scales, in `_mp_delta_self`) were accepted;
what was missing was the check against the EXPECTED sample
count. Two series short by the same samples passed every
pairwise self-difference, and `_mp_d_nonlinear`'s zip()
silently dropped the surplus samples of a longer series
(her extraction: BIi-S with both references at 8 points,
and finite response 9 / variational 8, both passed the
self-checks and produced an 8-point D_nonlinear).

Fix (her recommended form — one bulk check at the input
boundary of `_refs_for_case`, not more checks copied into
each arithmetic function): a new `_validate_ref_inputs()`
runs after the six units return and before any conversion,
comparison or judgement in `_refs_for_case`:

* the expected count N is taken from the fixed case
  table's sample times for the case (specification v6
  section 2: BIi-S 9, BIi-M 41, BIi-L 201 — the runner
  derives it as `len(_sample_times(case_f))`, so the check
  follows the frozen table, not a hard-coded constant);
* all six execution results (reference (3) and the
  variational reference, three settings each) must carry
  exactly N samples;
* every sample's base arm and response must have exactly
  6 components, each a finite number;
* the scales the self-differences and the D quantities
  divide by (S_delta_r, S_delta_u, a, S_u) must be finite
  and positive.

Any violation raises ValueError: the reference set is
NOT_ASSESSABLE, is recorded as the stage failure by the
stage command, and is not passed to any comparison or
judgement. With both main series validated to exactly N
samples, the `_mp_d_nonlinear` zip() inputs are
length-matched by construction, which closes the zip()
hazard at this boundary; `_mp_d_nonlinear` itself is
unchanged. The float64 conversions (`_mp_arr`) now happen
after the validation, so no downstream form of an invalid
set exists at all. The EVP-472 R7-B per-function
validations remain in place as the second line.

Identification input validation (same item): only a
finite, non-negative D and a finite, non-negative floor F
now reach the identification judgement in
`_identification_mp()`. Unparseable, non-finite or
negative values return None (no judgement — the caller
records the case as not identifiable), where the previous
form returned True for an infinite D (which exceeds any
floor) and for a negative floor (which makes 10 * F
negative, so every D passes). The identification condition
itself (D > 10 * F, evaluated in mpf) is unchanged.

## Regression suite

`bii_rev3_regression_tests.py` (47,195 B, SHA-256 above):
68 checks, 68 passed, 0 failed — the 58 existing checks
all still pass, plus 10 new checks for this round:

* F472-5, scripted mock clock (the module's `time` bound
  to a scripted clock, a stub child whose exit is observed
  at the second poll, the group stubbed extinct): the
  acquisition sequence straddles the deadline boundary.
  (a) The single acquisition lands inside the window
  (1.9 <= deadline 2.0) while the next acquisition would
  have crossed it (2.1): the record carries
  t_confirmed_s = 1.9 exactly, within_window True, state
  confirmed_within_window — judgement and record agree.
  (b) The single acquisition lands after the window
  (2.05 > 2.0): StopUnconfirmed is raised (never the
  ordinary UnitFail), with t_confirmed_s = 2.05 exactly,
  state stop_unconfirmed_resolved.
* F472-6, `_u` stubbed with fabricated reference outputs:
  both references at 8 of 9 samples -> NOT_ASSESSABLE;
  finite response 9 / variational 8 -> NOT_ASSESSABLE;
  a non-finite component -> NOT_ASSESSABLE; normal 9-point
  (BIi-S) and 41-point (BIi-M) series -> the comparisons
  proceed (all self-checks pass, D_nonlinear formed).
* F472-6 identification inputs: non-finite D or floor
  (inf / nan) -> None; negative D or floor -> None;
  finite non-negative inputs are still judged (control:
  11 over 1 True, 5 over 1 False, 0 over 0 False).

## Not executed / not implemented (honest record)

* No pre-start, no reference integration, no formal time
  integration was executed (not authorised).
* `_mp_d_nonlinear`, the dedicated RHS, the integrator,
  the precision settings, the physical model, the case
  table, specification v6 and all 18 FIXED_HASHES files
  are unchanged; the identification condition is
  unchanged.
* The runner remains unaudited for this revision: the
  next step is E.L.I.S.'s source re-audit of the revised
  runner, then the pre-start result review, then the
  separate final authorisation (specification section 8).
