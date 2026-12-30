# Choi source display and table arithmetic (fixed24 Group D)

DOI [10.1038/s41598-024-77701-2](https://doi.org/10.1038/s41598-024-77701-2),
Scientific Reports 14, 28985 (2024), [PMC published article
text](https://pmc.ncbi.nlm.nih.gov/articles/PMC11584787/). The raw publisher
PDF remains unavailable in this environment. The exact original **publisher
figure assets** 3–7 were obtained from the public Springer Nature full
static media URLs in `source_url()` and SHA-pinned in
`benchmarks/choi_source_display.py` (actual PNGs, not browser screenshots).
This is original-figure evidence, not exact-PDF admission.
The source article is CC BY-NC-ND 4.0. No raw figure, modified source figure,
raster data or author waveform is redistributed; only bounded engineering
metrics are emitted. Source data acquisition remains open; the author data
availability statement requires a reasonable request, and none was sent.

Run offline with authorized local assets `fig3.png` through `fig7.png`
(self SHA checked), optional Pillow/SciPy and NumPy:

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.choi_source_display \
  --source-root /authorized/choi-figures --out /local/fresh-result.json
OEAL_CHOI_FIGURES=/authorized/choi-figures PYTHONPATH=src:. \
  OPENBLAS_NUM_THREADS=1 python -m unittest discover -s tests -p test_choi_source_display.py
```

## Source identity and arithmetic
- The text, Fig. 3 blue legend, Fig. 4 caption, and Fig. 7 pulse columns
  support a third speed label of 2000 rpm, while Fig. 3 caption reads 1500.
  The discrepancy remains; actual motor speed cannot be independently established.
- Fig. 7's displayed means 303, 501, 640 reproduce rounded arithmetic of the
  seven respective controller scores. The proposed-vs-FL comparison from
  displayed averages is 39.52% lower (39.36–39.68% under ±0.5 integer rounding);
  the source's approximate 39% agrees at this precision. PI prose describes
  a 500-rpm additional comparison, but Fig. 7 contains seven PI entries;
  detailed conditions for those entries are not available.
- The source calls its metric f_RMS but prints square root of integrated
  squared two-axis error, without duration normalization. If time is seconds,
  its units are A√s, not RMS A. The plotted table does not supply units,
  aperture, scaling or sample treatment. Do not equate the printed integer
  scores to the native finite RMS, root-energy, or unweighted sample L2
  metrics. No inferred sample count or conversion is accepted.

## Visible sinusoidal display (Fig. 5)
The exact color pixels are selected using three thresholds. Restrict to
panel interior, exclude source legends and time-axis labels. Per selected
column, median ordinate and full selected color span with an additional
2 px allowance are used. Sparse dashed reference columns are not imputed.
The manually read 0.20/0.22 s and 0/25 A axis tick coordinates are perturbed
by ±1 px. Fit DC + sine + cosine at the labelled 20, 40, 60 Hz frequency.
The fit uses a pseudoinverse and an independently solved normal equation.
Per-column ordinate radius propagates via the absolute linear map to a
conservative sine/cosine coefficient box; amplitude and phase ratio bounds
are combined across thresholds and all 81 anchor alternatives.

Reference phase derives from the actual visible dashed reference ink, not a
presumed time-zero phase. The displayed sine starts near a falling crossing;
thus its time origin is not assumed equal to the synthetic run. These are
finite visible-rendering contrasts, not LTI Bode response, measured sample
statistics or measurement confidence intervals. No raster fit points are
serialized.

Existing `cd_choi.simulate` is rerun, with unchanged source transcription,
true/nominal PMSM parameters, 100 us clock, 15 V bus and sinusoidal speed.
Generated-model requests/state match the existing native calculation
(absolute mixed numeric discrepancy < 1e-7); existing independent held
plant endpoint error < 1e-7 A. This is a synthetic, bounded positive-sign
candidate versus FL comparator; it is **not** a new solver. The literal
negative-sign branch stops at 11–13 ticks in all four cases. The native
score window is 0.1–0.2 s, while visible source plot starts at 0.2 s.
The proposed candidate's magnitude and phase are inside all six
conservative displayed intervals, while FL phase is outside all three
and its 20 Hz magnitude is outside. These are explicitly limited
display compatibility checks, not author reproduction, significance, or
selection of a claimed firmware branch. Proposed center gain at 20/40/60 Hz
is approximately 1.017/1.033/1.047 and relative lag .182/.248/.296 rad;
FL centers .503/.415/.347 and .586/.754/.866 rad. Wider source ink and
alignment uncertainty at 60 Hz are retained.

## Regulation visible peak-to-peak (Fig. 6)
The largest 8-connected color component on each panel is selected to avoid
annotation characters; coverage >95% required. Three thresholds and ±1 px
calibration, ±2 px trace boundaries produce visible peak-to-peak envelopes.
Proposed: .771–.827 A; FL: 2.490–2.571 A; FL/proposed ratio 3.012–3.334.
This corroborates the qualitative source display comparison (not physical
measured worst-case peak). Native corresponding finite-window q spans
.1377/1.9969 A, outside both source visible intervals. No inferred
author PWM implementation or noise level. The sign ambiguity, source
raw clock/hardware, original complete paper and scientific acceptance
all remain open.

## Reviewed catalog routing and existing aggregate verification

The legacy V1 executable manifest is at its hard 128-row limit. Choi
remains canonically indexed as fixed24 Group D (historical row SHA256
820949f15fbe294fecab50d636e6cedf2f68f7b0e75d50fad998097c71d1aeca)
and already has its historical private evidence panel. Its absence from
the V1 command catalog is not exclusion from the full paper inventory.
Do not delete another entry or raise/bypass the cap merely to add this row.

The reviewed existing aggregate (13,276 bytes) has SHA256
5968ce9e2ca3043059bc555c2d5d325e8002ac46e18a740fc8d02e1919a8dc56.
To inspect it without repeating the native experiment use the existing
`load_choi_source_display_projection(result_path,result_sha,source_root,
historical_row)`, followed by `render_local_choi_source_display`. This
pins the source identities, canonical row, result bytes and numerical
limits; does not re-integrate prior trajectories. The existing workbench
`--include-historical --local-choi-display JSON SHA256 SOURCE_ROOT`
uses this projector. No separate verify-only flag is implemented in
the source-display executable. Source assets and derived numerical
evidence stay private; original CC BY-NC-ND 4.0 figures are not redistributed.
The CLI exclusive output checks missing source, existing output and
linked output parent, but is not a transactional hostile-host attestation.

At an independently reviewed, authorized catalog expansion, the minimal
record can point to the already existing executable without modifying it:
`source_status=publisher_text_and_data_required`, `input_policy=operator_local`,
`intake_cohort=fixed24`, DOI unchanged, documentation this file.
Entrypoint module `benchmarks.choi_source_display`, path
`benchmarks/choi_source_display.py`, reviewed SHA256
5fb5237f1ccdf2c859dc4c7b7dd61af2bd5be747499be7fe4244c4951a8af4ee.
Use argument vector
`["python","-m","benchmarks.choi_source_display","--source-root","{source_figures}","--out","{output_json}"]`,
with `verify_argv=null`, one fresh source-display aggregate JSON artifact
and stages source-pinned-diagnostic/native-model. Canonical fixed24 cohort
reference uses the existing DOI inventory lookup; no new paper or scientific
acceptance identity. Exact raw PDF, author data/clock/firmware and hardware
remain unresolved.
