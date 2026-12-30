# Wohlleben unseen Stair1 signal-family transfer

Existing DOI [10.1002/pamm.202400027](https://doi.org/10.1002/pamm.202400027), exact VOR
and source data [DaRUS 4152 V1](https://doi.org/10.18419/DARUS-4152), CC BY 4.0 dataset.
The original model and evidence in `frontier_wohlleben_fourbar.py` remain unchanged.
This supplemental gate strictly holds out the entire Stair1 family, which the
article uses as its Fig.3 physical-model illustration rather than its Section 4
training/test split. The prior benchmark tested repeat02 but base calibration
had already used both signal families. Here the six unseen Stair1 measured
trajectories (empty/honey, three repetitions each) and one input schedule
are pinned by official metadata file ID, length, MD5 and independent SHA256.
The prior report, source PDF, data metadata, benchmark code and original training
files are independently verified before reading the new measurement files.

The base coefficients are refit using precisely the old empty
Stair0/Sine0 repetitions00/01 and verified against the previous exact receipt.
The two continuous/discrete residual coefficient sets per input port are
refit separately on only the original honey Stair0 or Sine0 repetitions00/01.
Coefficients are frozen read-only and content-addressed before loading Stair1.
No new-outcome tuning or branch selection. Retain all signed present-current,
goal-current, raw unsigned-current branches. The empty condition is base only;
honey condition includes base and all four residual alternatives. Replay the
same 0.1 s bins and reset initial state only at non-overlapping 1/10/100-step
windows, current exogenously interpolated from recorded measurements. Preserve
the previous 10 rad/s failure guard; report accepted and excluded windows,
RMSE only for accepted windows, no pooling of failed cases as zero. Native
OEAL compiler probes check acceleration against previous independent algebra.

This is conditional prediction with measured initial conditions and future
recorded current, not a causal controller, not a new physical experiment,
not independent hardware or the authors' Neweul-M2/GPR model. Actual source
Fig.3 model curves, precise masses/inertias/damping, optimal preprocessing and
author GPR are not recovered. No raw data, source figures, or full acceptance
are exported.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.wohlleben_stair_family /local/source /local/prior.json --out /local/new.json
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.wohlleben_stair_family /local/source /local/prior.json --out /local/new.json --verify-only
OEAL_WOHLLEBEN_ROOT=/local/source OEAL_WOHLLEBEN_PRIOR=/local/prior.json PYTHONPATH=src:. python -m unittest discover -s tests -p test_wohlleben_stair_family.py
```

Use the same numerical platform for exact byte replay. Cross-platform tests
validate numerical tolerances and structural invariants rather than requiring
BLAS-generated coefficients to be bit-identical.

## Reviewed source result

92,994 measured rows (15,499 per file); zero unsigned present-current wraps
in this distinct test family. Maximum goal/schedule disagreement outside
transition neighborhoods 0.010001 mA. All 162 comparisons, 36,990 windows
accepted; no 10 rad/s guard crossings. 7,428 native acceleration probes agreed
within 7.22e-16 rad/s².

For honey 10 s windows, per-repeat angle RMSE is 10.018–10.163 rad for signed
base, 0.990–1.183 rad for signed Stair0-trained continuous residual, and
0.594–0.837 rad for signed Stair0-trained discrete residual.
The raw-trained model, despite no wraps in Stair1, inherits the earlier
unsigned encoding sensitivity: raw Sine0-trained continuous residual
6.266–7.109 rad versus raw base 1.569–2.542 rad. Raw branches are deliberately
retained, not selected as valid physical ports; these are model/encoding
comparisons, not a causal attribution to every earlier training sample.
No uncertainty bounds or proof of performance on other excitation families.

Reviewed aggregate SHA256:
`308bb4089711a9b394880e4e6bf4e99e25de9245969b26d1f1c271e561a0cff8`.
