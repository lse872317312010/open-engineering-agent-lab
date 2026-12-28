# hu_dual: engineer transcription, not original paper

Source: Hu et al., DOI 10.1109/TTE.2025.3619989 (Eq. 5–7, 11, 16, as cited by OEAL docs/reproduce-hu-fscd.md); repository benchmarks/reproduce_hu_fscd.py at ad349ed97dbed0ace7a325e5a1e199d1baa8a814, paper_parts, paper_normalizer and simulate. This is an independently authored transcription of the repository recurrence, not independently extracted from the paper.

Real dq expansion of the fixed-coefficient complex recurrence; coefficients are frozen from the nominal case. Memory V/s, command volts. This does not reconstruct the guest, assign voltage application time, run the plant, or infer saturation recovery.

error_d = reference_d - measured_d [A]
error_q = reference_q - measured_q [A]
new_d = memory_d + gain * (error_d - (ng_d * previous_d - ng_q * previous_q)) [V/s]
new_q = memory_q + gain * (error_q - (ng_d * previous_q + ng_q * previous_d)) [V/s]
u1_d = eq_d + a_d * new_d - a_q * new_q + b_d * memory_d - b_q * memory_q [V]
u1_q = eq_q + a_d * new_q + a_q * new_d + b_d * memory_q + b_q * memory_d [V]
u2_d = eq_d + c_d * new_d - c_q * new_q + d_d * memory_d - d_q * memory_q [V]
u2_q = eq_q + c_d * new_q + c_q * new_d + d_d * memory_q + d_q * memory_d [V]
