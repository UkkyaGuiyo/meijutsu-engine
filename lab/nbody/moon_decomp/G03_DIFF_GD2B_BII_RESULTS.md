# G03-DIFF GD-2b B-ii formal time integration — results

run_id: `7b073c7a9bbdeadd36f9d132ea0e6721005c63c0b3829028aace07eb3e52b80b`

## BIi-S

status: COMPLETED
gate_pass: True

### B2-1e-06@I-S
mandatory pass: True
- global_error_and_dlambda_pass: True
- local_no_e_control_mismatch: True
- method1_A1_integration_ok: True
- method2_A1_integration_ok: True
- reference_preconditions_pass: True
- response_scale_consistent: True
- response_scale_ratios: {'delta_r': 0.5263331508514015, 'delta_u': 2.5372783606385423}

### B2-1e-09@I-S
mandatory pass: True
- global_error_and_dlambda_pass: True
- local_no_e_control_mismatch: True
- method1_A1_integration_ok: True
- method2_A1_integration_ok: True
- reference_preconditions_pass: True
- response_scale_consistent: True
- response_scale_ratios: {'delta_r': 0.5263317462669264, 'delta_u': 2.537290579509206}
- restoration_pass: True

### B2-1e-12@I-S
mandatory pass: True
- global_error_and_dlambda_pass: True
- local_no_e_control_mismatch: True
- method1_A1_integration_ok: True
- method2_A1_integration_ok: True
- reference_preconditions_pass: True
- response_scale_consistent: True
- response_scale_ratios: {'delta_r': 0.52633174486232, 'delta_u': 2.53729059172765}

## BIi-M

status: COMPLETED
gate_pass: True

### B2-1e-06@I-M
mandatory pass: True
- global_error_and_dlambda_pass: True
- local_no_e_control_mismatch: True
- method1_A1_integration_ok: True
- method2_A1_integration_ok: True
- reference_preconditions_pass: True
- response_scale_consistent: True
- response_scale_ratios: {'delta_r': 2.9459689383181678, 'delta_u': 12.686437460795755}

### B2-1e-09@I-M
mandatory pass: True
- global_error_and_dlambda_pass: True
- local_no_e_control_mismatch: True
- method1_A1_integration_ok: True
- method2_A1_integration_ok: True
- reference_preconditions_pass: True
- response_scale_consistent: True
- response_scale_ratios: {'delta_r': 2.945970335650811, 'delta_u': 12.686452943271025}
- restoration_pass: True

### B2-1e-12@I-M
mandatory pass: True
- global_error_and_dlambda_pass: True
- local_no_e_control_mismatch: True
- method1_A1_integration_ok: True
- method2_A1_integration_ok: True
- reference_preconditions_pass: True
- response_scale_consistent: True
- response_scale_ratios: {'delta_r': 2.9459703370440087, 'delta_u': 12.686452958683713}

## BIi-L

status: COMPLETED
gate_pass: True

### B2-1e-09@I-L
- m1_completed_without_stop: True
- h1_completed_without_stop: True
- self_convergence_recorded: True
- two_arm_spread_recorded: True
- d21_recorded: True
- local_no_e_control_mismatch: True
- a2_control: NOT_RUN_BY_DESIGN (omitted by design for BIi-L under the limited addendum EVP-477; not a completion condition and not a precision PASS)
- d_nonlinear: NOT_ASSESSABLE (no reference (3) for BIi-L; never presented as a verified value, and D_21 is not its substitute)
- conclusion: COMPLETED with NOT_ASSESSABLE as to reference accuracy (section 4.2); this is not a reference-accuracy PASS

