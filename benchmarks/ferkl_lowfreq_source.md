# Ferkl Table 1--3 and Fig. 6 low-frequency source aperture

[Publisher VOR PDF, version 1797607410](https://mdpi-res.com/d_attachment/machines/machines-14-01511/article_deploy/machines-14-01511.pdf?version=1797607410), DOI 10.3390/machines14121511, CC BY. Verified web PDF text, page 8 displayed graph, not local binary. Data statement says raw logs are not public. New evidence **not a repeat** of the earlier local 5--400 Hz Fig9 high-Q negative witness or finite-window RK4. No new dynamics solver, no fitted parameters. Reuse existing exact-pinned tangent model only at 1/2/5 Hz.

Table1/Eq2 component reduction uses input/output speed ratios 1,35/18,177/37. Ratio squared, not ratio, reflects inertia; component shaft kinetic energies independently sum to the same total. Eq3 and Eq6 preserve total while changing *effective* inertia distribution, not changing actual table mass. Exact total 6.139951565 kg m² and initial table fraction .875294; printed 88%, Table2 and Table3 display rounding agree.

Fig6 p8 nominal frequency axis 1--500 Hz logarithmic, ordinate dB. Visually read **coarse whole-color union**, not per-curve points nor exact bins. Approximate page pixels: x=381,645,909 at 1,10,100 Hz, y=156,525 at -10,-80 dB, on 1191×1684 browser rendering. Broad manual apertures [-60,-44],[-68,-35],[-49,-35] dB at 1,2,5 Hz conservatively cover the visible spread of 0/20/40/60/70% traces; include wide reading ambiguity and do not represent statistical intervals, measured arrays, digitized author data or a PDF-byte-verified source. No source imagery retained or distributed.

Rigid common-mode hypothesis: both 1 Nm motor commands in-phase; speed measured from **Master** motor encoder reflected to table coordinates in rpm; denominator is one 1 Nm motor, not 2 Nm total. Rigid low-frequency magnitude = (60/(2πg))*2/(2πf J_total), f in Hz. The paper says position/speed loops inactive, current and electrical preload loops active during frequency measurement. Their actual applied torque/timebase and estimator, 5 Hz damping-filter state and inclusion of filtered spring vs combined branch torque are unavailable. Do not infer actual active speed-loop dynamics; source records 2048 samples capacity, not clock/dwell. At 1,2 Hz rigid and existing tangent all outside broad source display union; at 5 Hz overlap is nonidentifying. 0% is explicitly outside Fig9 fitted dynamic range, not a new identified operating point. Physical table response remains distinct from reflected Master encoder.

Alternative wrong summed torque, raw/unreflected speed, double reflection, rad/s instead of rpm, and Hz treated as rad/s are retained as bounded comparator conventions; some can overlap by coincidence. Source-defined units disallow choosing alternatives as fitting corrections. Apparent rigid inertia for source aperture is merely algebraic conditional; not physical identification or a claim of source error. Experimental raw-port correspondence and normalization implementation unknown. No independent original data/author hardware or native time replay.

Fresh operator-owned stdout, without overwriting any artifacts:
```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.ferkl_lowfreq_source > /private/fresh.json
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m unittest discover -s tests -p test_ferkl_lowfreq_source.py -v
```
