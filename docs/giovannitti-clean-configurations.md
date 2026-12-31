# Giovannitti clean workbook configurations: no-fit source diagnostic

DOI 10.1007/s10845-022-01934-z; author EUPL-1.2 repository
https://github.com/ElianaGiovannitti/Backlash-estimation
exact commit 7c81edefe3e61479d234d5080d4627dbbf584733, tree
d185272c73251ddc6b944ca0fa37ef9218d3bdb6.
Official recursive Git tree response SHA bef68c41ffa6d4e27cfda4cd038de0b89772a26fba6da024e798665b3cd727a8
reviewed in acquisition, untruncated. All 11 top-level clean workbook
bytes/Git blobs and LICENSE/README pinned individually; source tree
identity is acquisition provenance, not a full Git checkout check.
No notebook or noise archive acquired/replayed. No original workbook
or source code redistribution.

Distinct from original 30 clean optimizer receipt replays and 15
noisy counterparts of Speeddata12. Ten other source workbooks (3–11,
13), sample domains identical, and existing workbook12 as a fixed
anchor only. Read numeric XML cells of each exact workbook, 2401
data rows A2:B2402, no formulas/headers identifying backlash, single
sheet numeric index. Time clock 0–4.8s at2ms, interpreted speed rps
and 100rps commanded baseline from reviewed paper/earlier source,
no independent unit or load labels in these workbooks. Not hardware
records or independent physical configurations. Source paper Dataset
creation describes 100rps/5kg and ten δ conditions .0003–.0021 rad,
Table2 prints ten positive-backlash theoretical A values and separately
reports a noise-only no-backlash evaluation. Eleven clean files versus
ten positive levels alone is not a provenance mismatch. Workbook metadata
indicates a simulation source, not per-file δ labels. No source file-to-δ
correspondence was independently verified.
Do not infer rank mapping, exclude a file to force cardinality or
assume same published setup; no author optimizer or parameter fit.

Evaluate six distinct stored-sample amplitude definitions: positive
and negative peak relative to 100rps, absolute peak, half peak-to-peak,
and median-centered positive and absolute peak. Compare only to
the ten printed Table2 theoretical A values within half last printed
digit (.00005rps); no workbook matches under these definitions (nearest
any absolute difference .0004rps).
Exact stored samples do not establish source amplitude definition,
rounding before exporting, hidden fitting values, or true δ labels.
Observed positive maxima .39 to1.29rps; absolute maxima .399 to1.363.
These monotonic numeric filename trends do NOT certify a backlash
label, unique mapping or calibrated absolute gap. Do not recompute
the prior Eq10 cubic or choose a different fitted receipt.

## Direct clock and shape evidence from eleven clean speed channels

Each lag statistic uses the first 2197 start rows in each record
and fixed lagged samples, common support across four hypotheses.
With sign inversion for the half-repeat, notebook .2s (lag100)
RMS .005455–.029127rps, paper .204s (lag102) .080928–.257703rps;
for same-sign full repeat notebook .4s (lag200) .002195–.027437rps
and paper .408s (lag204) .138768–.437159rps. All 11 favor the
notebook-clock interpretation of the actual archived sampled signal
under this fixed comparison; this does not adjudicate the source
paper's exact test clock or regularity of all trajectories.
Independent scalar sum-of-squares reference max 2.78e-17rps.

Amplitude-only normalization by each file's maximum absolute
deviation and direct same-grid comparison against prior file12
gives correlation −.1250 to .97753 across ten other files.
Different initial phase alone could explain some discrepancy;
there is no estimated lag/time warp. To test a different null,
take fixed first2400 records (12 nominal .4s periods, omit last
boundary sample without asserting it duplicates the first), remove
mean, compute one-sided DFT magnitude with sqrt2 for interior
positive frequency bins, normalize by its own L2 energy. Exact
circular shift and scaling of the same finite window leaves this
unit magnitude invariant (fixed 17-sample positive 2.3× control
distance3.13e-16). Actual ten other source files distance .021047–
.230427 to prior reference12, so exact same sampled finite-window
waveform up to scale and circular shift is not supported. The
data can differ through boundary/phase nonperiodicity, dynamics,
sampling origin, or other unknown configurations; this diagnostic
does not establish changed physical parameters or an identifiable
backlash estimate. No calibrated spectral fit or source label.
Parseval max absolute defect2.28e-13 and independent direct
summation at the two bins12/60 (2.5Hz/12.5Hz) maximum7.61e-13.

No native dynamics, original numerical acceptance, measured hardware,
new noise, source optimizer, raw waveform or reconstructed parameter
publication. Private source inputs and aggregate only. Runner reads
exact original numeric XML, no openpyxl dependency; optional
independent test compares one workbook against prior decoder.

    PYTHONPATH=src:. python -m benchmarks.giovannitti_clean_configurations /absolute/private/source --output /absolute/private/new.json
    # --verify-only compares byte-exact existing result.
