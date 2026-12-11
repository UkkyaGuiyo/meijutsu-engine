# G03-DIFF GD-2b B-ii — EVP-440 source-audit revision (R1–R5) results

Date: 2026-12-11. Basis: verdict EVP/1-20261211-440 (source audit,
REVISE; canonical record `notes/elis_verdict_440_source_audit_revise.md`)
and implementation specification v6 (`G03_DIFF_BII_FORMAL_SPEC_v6.md`,
EVP-438 ACCEPT_WITH_CONDITIONS). Scope: the two newly created files
only. No frozen file was modified (all 17 FIXED_HASHES re-verified
after the revision: no problems). No pre-start, no analytic anchor,
no reference integration and no formal time integration was executed;
verification was limited to py_compile, the conversion-only checks
and unit-level checks stated per item below.

## Revised files (measured after revision)

| file | before | after |
|---|---|---|
| `g03diff_gd2b_bii_run.py` | 92,393 B, SHA-256 `645beff153631e2a…` | 106,980 B, SHA-256 `289a35fde3b1f0dfd560879eca1e3f62b520d0860c76522153c1c2fd890bf3fc` |
| `g03diff_gd2b_bii_rhs.py` | 22,906 B, SHA-256 `aaecb4e6eb851d6a…` | 25,925 B, SHA-256 `5be1378466f9dcf2b47b3b25d3e7cf686fc36609b3fb4019cde920781b92d16f` |

## R1 — exact conversion by integer-mantissa decomposition (§1.7)

- `longdouble_to_mpf_exact` (RHS) was rewritten, not patched: the
  float64 hi/lo split is gone. The value is decomposed from the raw
  80-bit extended representation into sign, INTEGER mantissa and
  power-of-two exponent (`_decompose_longdouble`: bytes 0–7 the
  64-bit mantissa, bytes 8–9 sign + 15-bit biased exponent; subnormal
  exponent field 0 handled with effective unbiased exponent −16382),
  and the mpf is constructed from that decomposition via
  `mpmath.libmp.from_man_exp`, under `mp.workprec(200)` — mpf()
  construction itself rounds to the ambient precision, so the
  construction precision is raised explicitly; the stored value is
  then exact at ANY caller precision. A platform guard
  (`_LD_FORMAT_OK`: little-endian, nmant 63, maxexp 16384) makes the
  conversion fail closed on any non-80-bit longdouble format.
- `decimal_to_mpf` now parses under a fixed `mp.workdps(80)`,
  independent of the caller's mp.dps.
- Ordering fixed at every reference entry: the RHS entries
  `integrate_ref3_exact`, `integrate_variational_exact` and
  `local_exact_exact` set `mp.dps = dps` BEFORE converting their
  inputs; the runner's `_unit_ref3` sets `mp.dps = dps` before the
  call (previously after it returned) and `_unit_refvar` now sets it
  before the call as well.
- Verification (fresh processes, ambient mp.dps = 15 — the verdict's
  failure condition): 168 values (the R1 reproducer 1 + 2⁻⁶³,
  1 − 2⁻⁶⁴, zero, negatives, a subnormal-range value, a large
  exponent, random 80-bit patterns, and the real case-table
  r0/u0/a_p/mu of B2-1e-09@I-S) were compared against an independent
  struct + Fraction truth built from the raw bytes: 0 mismatches;
  round-trip through `mpf_to_longdouble_rounded` also exact for all
  168. The production `convtest` unit was run both in-process and
  through the real child-spawn path: `check_conversion_identity`
  passes (all differences exactly 0; the legacy float-path contrast
  difference is 2⁻⁶³ ≠ 0).
- Additional defect found during this verification (recorded
  contemporaneously): `check_conversion_identity` compared the
  recorded difference STRINGS against the literal `"0"`, but
  `_ld_str` renders zero as `0.000000000000000000000e+00` — the check
  would have rejected even an exact conversion. The comparison is
  now numeric (parse to longdouble, compare to 0); the recorded
  items are unchanged.

## R2 — watchdog / process-group management (§5.3)

- PDEATHSIG: `_set_pdeathsig` now sets SIGKILL (was SIGTERM); the
  child meta string records `PR_SET_PDEATHSIG=SIGKILL set`.
- Termination confirmation (G2): `_run_unit` confirms termination
  only when the leader has been reaped AND `_group_live_members`
  (a /proc scan counting non-zombie members of the group; killpg
  probe as fallback) reports the group empty. A leader exit with
  surviving members starts/continues the stop procedure instead of
  confirming.
- `StopUnconfirmed` now carries the watch record (t_request / t_kill
  and the last observed group state); `_u` already persisted
  exception watches, and `cmd_prestart` now catches UnitFail /
  StopUnconfirmed / StageFail around the whole pre-start unit chain
  and records the failure WITH its watch in the pre-start record
  (the manifest is written either way, pass = False).
- Next-start recovery (`recover_parent_lost`) rewritten: stages in
  RUNNING or STOP_UNCONFIRMED state have ALL their recorded PGIDs
  with unconfirmed termination collected; each surviving group goes
  through `_terminate_group` (SIGTERM to the group, 60 s grace,
  SIGKILL, confirmation by group emptiness; t_request / t_kill /
  t_confirmed recorded separately). A STOP_UNCONFIRMED stage whose
  groups are gone gets a resolution record — the stage stays
  INCOMPLETE. If any group cannot be confirmed gone, recovery is
  `blocked`: `cmd_prestart` refuses, `cmd_stage` reloads the
  recovered state, and `require_stage` refuses any stage start.
- STOP_UNCONFIRMED under the same run_id: `require_stage` now
  refuses explicitly — re-execution requires a new pre-start (new
  run_id). PARENT_LOST remains re-runnable only after recovery has
  run and is not blocked, and the stage still has no gate_pass, so
  no later stage can pass it.
- Verification (unit level, /tmp state only): `_terminate_group` on
  a real 3-member process group — confirmed in 1.0 s, group empty;
  recovery on a fabricated results document — live group of a
  RUNNING stage terminated and stage marked PARENT_LOST, dead-PGID
  STOP_UNCONFIRMED stage resolved with the record above, blocked
  False; `require_stage` — STOP_UNCONFIRMED refused (message names
  the new-run_id requirement), FAILED allowed, blocked recovery
  refused.

## R3 — pre-start manifest completeness and re-verification

- FIXED_HASHES now pins 17 inputs (was 13): added the dependency
  code the runner actually imports — `g03diff_gd2b_gate.py`
  (`85dd274b…a699f5`), `g03diff_gd2b_gate2.py` (`a7615fd6…f4131`),
  `g03diff_gd2b_run.py` (`e5767afd…0392`), `g03diff_bii_audit.py`
  (`20195e97…1326`), all measured 2026-12-11.
- `require_stage` additionally re-verifies the runner's and the
  RHS's own current files against the manifest's
  `sources_under_audit` at every stage start (previously only the
  FIXED_HASHES inputs were re-checked). Unit check: a tampered
  recorded source hash is refused with a source re-verification
  failure.
- `capture_environment` now records, per §1.6: SciPy's version,
  module file and the SHA-256 of its three target sources (the
  gate2 precedent set: `integrate/_ivp/common.py`,
  `dop853_coefficients.py`, `rk.py`), and mpmath's identity in the
  structured EVP-422 R5 form (module version, distribution version,
  module file, package-tree SHA-256 by the same `_package_tree_sha256`
  construction as the audit runner). A fresh capture re-verifies
  with no differences; in this environment the mpmath package-tree
  hash reproduces the audit record's value (`46aab2c6…`).
- Creation-record discrepancy: the creation record stated that the
  gate / gate2 / run / bii_audit hashes were pinned in FIXED_HASHES;
  they were not. The CREATION RECORD ITSELF WAS NOT EDITED — it is a
  submitted document whose hash is cited in the verdict's BASIS —
  the code was brought into line with its statement instead, which
  is recorded here.

## R4 — clock unification and per-route execution units

- RHS `integrate_variational_mpvec`: the internal cost cap now uses
  `time.monotonic()` (3 sites: start, cap comparison, elapsed
  return), matching the specification's unified CLOCK_MONOTONIC.
- Taylor engine clock (read-only check of the FROZEN
  `g03diff_gd2b_taylor.py`, not modified): `integrate_arms_mpvec`
  (line 190) measures its internal cost cap with `time.time()`
  (lines 205, 210, 226), and `integrate_variational` (line 284)
  likewise (lines 302, 307, 326). FINDING, recorded as required:
  the frozen Taylor engine's internal caps run on the wall clock,
  contrary to the unified-monotonic rule; the file is frozen, so
  this is left as an observation — the runner-side watchdog's
  reference bound (CLOCK_MONOTONIC) remains the outer stop
  condition for those units (specification §5.3 item 8).
- Per-route units: `_case_sm` now runs A1 RHS-1, A1 RHS-2, A2 RHS-3
  and A2 RHS-4 as four separate execution units (previously one
  child ran both routes under one 3,600 s cap); `_unit_a1` /
  `_unit_a2` accept exactly one route per unit (default [1]) and
  raise on any other count, so the 3,600 s limit applies to
  1 case × 1 method × 1 setting × 1 precision route. The linked
  control already used a single route; BIi-L chaining already used
  single-route span units.

## R5 — gate2 completion check, strict (§1.5)

- `check_gate2_completion` is now fail-closed: the stages mapping
  must be a dict whose key set is EXACTLY {B0, BI_S, BI_M, BI_L};
  every stage record must be a dict; every gate_pass must be
  strictly Boolean true. `_f1_binding_valid` was made type-safe for
  a non-dict stages mapping. The record gains the item
  `gate2_stage_keys_exact`.
- Verification: the real gate2 record passes (ok True); six
  mutations of a copy (stage missing, gate_pass = int 1, stage
  record non-dict, extra stage key, stages non-dict, gate_pass =
  "UNKNOWN") are all rejected (ok False).

## Anomalies during the revision (recorded contemporaneously)

- One hash string in the newly added FIXED_HASHES entries was
  mistyped when split across two string literals (gate2.py: three
  hex digits dropped). `verify_fixed_hashes()` caught it on the
  first check after the edit; the entry was corrected to the
  measured value and the full set of 17 re-verified clean. No other
  file was affected.

## State after this revision

Both files compile (`py_compile` OK). The revision is ready for
re-submission for source re-audit with the new SHA-256 values above.
Pre-start remains NOT executed and NOT authorised by this revision;
the EVP-440 sequence (re-audit → pre-start → pre-start review →
final execution authorisation → BIi-S) is unchanged.
