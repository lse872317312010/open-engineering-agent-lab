# Han classic 2.4 full nonlinear ADRC private aggregate

Standalone read-only APIs:
`load_han_full_adrc_projection(result_path,result_sha,pdf_path,catalog_row)`
and `render_local_han_full_adrc(projection)` in
`tools.workbench.paper_han_full_adrc_evidence`.
Use normalized absolute operator-local paths. Trusted aggregate
SHA-256 `0a24d56228a40e3f98c41cd96f85d095062deecedcc84ef577085c4e8e1c03f6`;
exact original PDF SHA-256
`998033a7bb6c45cc25f52f9181d655ad678179b810473bfd318934c42c282e51`.
Canonical catalog row must use lowercase DOI
`10.1109/tie.2008.2011621`, classic36 / group classic / 2.4,
operator_local, module `benchmarks.classic_han_full_adrc`,
path `benchmarks/classic_han_full_adrc.py`, exact reviewed code
SHA-256 `98fb8fb7afbfab2c371a68d87e07e7331bc4d75f2c2af9226d4e0a65b84d7764`.
Different result bytes or caller-resealed hashes, wrong source, symlinked
inputs, wrong code/cohort reject. Root owns canonical catalog and
shared renderer changes; prior TD/linear ESO evidence stays distinct.

The panel shows all 16 actual case aggregates, 65,206 controller ticks
and 65,222 native RK4 integration segments; source Eq.11 literal
d=h*r² and dimensional candidate d=h²*r, Eq.26 listed/predict timing
hypotheses, b0 within ±50%, raw reference and TD tracking RMS, terminal
RMS, effective disturbance RMS and clipping. The ±2 actuator assumption
is separate from original source; actual-input feedback completes
with poor tracking, raw/clipped-input mismatch terminates at the declared
numerical scope guard. The interrupted branch has null terminal RMS.
Independent same-input position and velocity errors and local numerical
agreement are shown separately from the retained independently evolved
closed-loop mismatch for listed b0=.5. This is not an author correction,
complete original experiment or hardware acceptance. No source bytes,
figure, local path, invented waveform or model execution in the panel.

Actual test (no solver needed):
```sh
PYTHONPATH=src:. OEAL_HAN_FULL_EVIDENCE_RESULT=/path/to/result.json \
  OEAL_HAN_PDF=/path/to/paper.pdf python -m unittest discover -s tests \
  -p test_paper_han_full_adrc_evidence.py -v
```
See `docs/classic-han-full-adrc.md` for separate native reproduction.
