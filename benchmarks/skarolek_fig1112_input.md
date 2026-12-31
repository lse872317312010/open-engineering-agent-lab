# Skarolek 2022: Fig11 versus Fig12 input-current display audit

Existing DOI 10.3390/electronics11091503, exact CC BY publisher PDF, 15 pages,
7,036,479 bytes, SHA-256 `4225e6c0749dc93a62222ec62888761906e0b438d13cbc913db7d48c60eba59b`.
Complementary to `skarolek_gan_pulse.py`: this verifies independent Fig11/12
observations, not the earlier pulse-current differential/thermal/Table2 witness.
The previously observed generic PDF control-glyph rejection is unchanged; this
explicit operator-local figure diagnostic does not admit a cleaned PDF as source.

Source page 10: Fig11 raw mA markers at 1500, 2000 and 2500 rpm, loads 200,
100, 50, 33 and 25 ohms. Fig12 normalized displayed curves use the zero-pulse
omission current for each plotted load and speed. Exact embedded RGB xrefs
333/334 (duplicates not counted); no plot, individual marker record series,
or original measurement reconstruction published. The x axis is 0–20%
integer positions; y axes 0–1200/2000/3000 mA, 0.94–1.10/0.92–1.06/0.86–1.02
p.u. respectively. Axis edges calibrated by image raster positions with
visually verified legends. A median of independently color-qualified pixels
within ±3 x-pixels; color support under two pixels or spread >25 pixels
unresolved (no imputation). Fig11 all315 markers; Fig12 284/300 nonzero x
bins observed. Near-overlap color support may remain ambiguous; uncertainty
bands 4/8 raw pixels and 3/6 normalized pixels are deterministic display
sensitivity bounds (not measurement precision nor statistical confidence).
Minimum candidates include interval ties (and for normalized missing bins,
unresolved possibilities at nonzero threshold). Normalized source zero is
exactly one by definition; its singleton [1,1] participates in minimum and
adjacent slope checks even when its color is hidden. Observed raster counts
remain separate. A positive threshold interval
comparison with the raw own zero baseline overlaps all284 displayed values
under both bounds; a wrong shared per-speed denominator misses224 in both.
This does not prove underlying repeat measurement identity.

Table2 nine printed pairs: 1500 rpm all4 baseline and minimum pairs outside
4px raw guard; at8px the 50Ω baseline and 33Ω baseline/minimum still outside.
All five 2000 rpm pairs overlap at4/8px. A source table/plot display difference,
not evidence of author error. The Table2 source experiment may use other
measurement/rounding conditions. At2500 rpm normalized threshold20
endpoints fall for all five loads (0.9153/0.9478/0.9672/0.9843/0.9893 centers).
No resolved adjacent increase; display uncertainty and near ties preclude
strict monotonicity and a unique minimizing threshold. Fig11 raw center
rises in two 2500-rpm series are within uncertainty. Source DC bus100V constant,
so current ratio is input power ratio, not isolated inverter losses or
power transferred to the motor. No THD claim. PWM100kHz, current/control25kHz
and LUT10Hz distinct. No raw scope data or actual timing states.

Conditional native electrical derivative only at source 2500 rpm with
Table1 R=1.63Ω, Ld=10.3mH, Lq=10.9mH, p=2, max current3.6A (source convention
not inferred; tested dq norm is ≤3.6A). Choose id=0 or −1A and iq=1A solely as
conditional examples. Flux positive-q boundary is derived from the ideal
linear modulation circle Vdc/√3; .95/1.05 times that calculated bound,
full/90% headroom, no measured flux inferred. Rigid prescribed speed, dummy
inertia unused in the electrical derivative, no source closed-loop execution.
Native state_derivative versus separate algebraic dq equilibrium/sign
identity. Ten branches: two admitted with zero current derivative; six
voltage-circle rejections; two wrong EMF sign comparisons with nonzero
q-current derivative. Unknown actual flux, torque, field-weakening currents,
PI, pulse-level applied voltage; neither actual FW trajectory nor a
physical loss optimum is reproduced.

Operator-local exact source and derived JSON only. Trusted nonconcurrent
workspace, canonical paths outside source tree, no overwrite including
symlink, exclusive temporary file complete-write check, fsync and hard-link publication, existing
bounded regular output verify-only compares exact bytes without writing.
Does not claim adversarial directory-rename or power-loss handling.
Requires optional PyMuPDF only for source display extraction; absent decoder
does not produce partial source evidence.

```sh
PYTHONPATH=src:. python -m benchmarks.skarolek_fig1112_input \
  --pdf /absolute/authorized/source.pdf --output /separate/absolute/result.json
# Exact re-check: add --verify-only to same command.
PYTHONPATH=src:.:tests OEAL_SKAROLEK_PDF=/absolute/authorized/source.pdf \
  OEAL_SKAROLEK_RESULT=/separate/absolute/result.json \
  python -m unittest test_skarolek_fig1112_input
```

No new DOI, full paper acceptance or independent hardware verification.
