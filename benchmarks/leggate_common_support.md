# Leggate: common full-carrier support and signed spectral projections

DOI 10.1109/41.564157; exact 1997 journal indexed text, not original PDF
bytes. Existing reviewed transcription and the distinct author draft CR
branch remain pinned. Reuses `benchmarks/leggate_pbdtc.py` without edits.
This extends the previous own-admitted-pulse-mask fundamental diagnostic;
it does not acquire another source, simulate a physical inverter/drive or
reproduce Fig. 10. No publisher PDF, original measurement or raw waveform.

Native OEAL average SVPWM and source-bound compare compiler/ideal gate events
run the existing 4000/10000 Hz, 2 µs, 10 Hz fundamental, normalized bus,
voltage amplitudes .2/.57 and synthetic current phases .17/1.2 rad. Each
of eight settings uses all six branches (uncompensated, published TCR,
draft CR × ideal edge sign or reload sign). Start/mid carrier sample epochs
and rejection reasons are inherited unchanged. All 100,800 attempted phase
pulses have unique identities, no omitted ledger rows. For each branch,
require all three legs admitted within a carrier; then intersect across
all six branches. Verify ideal edge times equal over all branches. This
provides complete common carrier windows, not imputed missing windows.

Within this support, compute normalized complex alpha-beta coefficients
(2/3 times three weighted leg pulse integrals, divided by full 0.1 s period).
For signed orders +1, -1, -5, +5, +7, -7, independent endpoint complex
exponentials check midpoint/sinc integration. Fourier magnitude of actual,
ideal and residual are retained, not THD or the measured spectrum. Partial
masks introduce their own spectral windowing; never interpret them as whole
waveforms. The ideal voltage pulse coefficient on the SAME support defines
fundamental amplitude ratio/phase. On missing carriers only assume pole
output in [0,1]: error coefficient magnitude of unobserved support is at
most 2 × missing fraction by triangle inequality, so any hypothetical
full-period error magnitude lies between max(0, observed magnitude minus
bound) and observed magnitude plus bound. These are weak conditional bounds,
not an estimated waveform. Empty support returns null, never a zero result.
The older per-pulse-mask ratio and each variant's own complete-carrier mask
are separate; neither is substituted for common support.

Exact run: two full-support settings (4 kHz/.2 amplitude), five partial,
one empty. Common full-carrier counts (out of total) in source grid order:
400/400, 400/400, 152/400, 176/400; 999/1000, 998/1000, 0/1000,
68/1000. At 10 kHz/.57/.17, the TCR edge oracle and reload each admit
1,282 individual phase pulses, but no complete three-phase carrier. At
4 kHz/.57, partial TCR reload projections can be exactly equal to the
ideal within remaining support; these exclude the rejected carrier cases
and do not establish full-period compensation. TCR edge oracle is exact
on each nonempty common support; reload sign at 4 kHz/.2/.17 introduces
fundamental residual 5.3333e-5 normalized despite its nearly unity amplitude
ratio. Independent integral max difference 1.593e-17 s. Maximum own vs
common full-carrier fundamental ratio change 0.00338651. Missing-support
bounds remain in every projection. No measured low-frequency harmonic
reduction, source current detector, actual bridge, motor dynamics, closed
loop, full scientific or independent hardware acceptance.

Run in a pinned no-concurrent-mutation trusted workspace:

```sh
PYTHONPATH=src:. python -m benchmarks.leggate_common_support --output /private/fresh.json
PYTHONPATH=src:. python -m benchmarks.leggate_common_support --output /private/fresh.json --verify-only
PYTHONPATH=src:. python -m unittest discover -s tests -p test_leggate_common_support.py
```

Canonical existing parent, fresh output, bounded regular-file replay,
exclusive staged file, checked full write/fsync and hard-link publication.
No raw pulses are returned by this aggregate-only runner.
