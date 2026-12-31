# Jiang AB7 historical source-conditioned numerical records

DOI 10.3390/machines13110995, fixed24. This is an archive-only numerical
audit, not a new model or replay. Original operator-private
OEAL-AB7-4189811.zip is 6,182,947 bytes, SHA256
2663d50a29b5e8c598e0fbc3f109a9dbe0ac5e1a2ad1f2934a299b1c42b58458.
Existing source inventory and exact Jiang ledger, including every CSV
hash, are checked before aggregate extraction. No archive member code is
executed or extracted. The former AB7 verifier would rerun both models;
this audit intentionally does not. Use a canonical unlinked absolute path:

```sh
python -m benchmarks.jiang_ab7_archived_scope /private/AB7.zip /private/new.json
```

All 54,070 saved rows in 14 Jiang traces have consecutive sample/hold
epochs; two retain current-monitor stopping prefixes and no full-window
metrics. Recompute Eq13 signed previous synchronized prediction minus
current sample mean and both vector forecast/tracking RMS over the
one-second scored window after 20 ms warmup, together with the
stored split and previous held voltage. Last issued clipped command in
the 1000 Hz standard case was never loaded; preserve that distinction.
The independent endpoint error and original linear spectral radii are
recorded old values, not a fresh integration or stability proof.

The archived Fig11(b) source reading audit, not a new PDF reading,
provides displayed q **reference** values 12.014140, 12.517986 and
13.309353 A at 10, 2 and 1 kHz, respectively; original run used
12, 12.5, 13.3 A. The ±0.5 A original sensitivity band is a conditional
reference hypothesis, not measured q-current confidence interval or
acceptance criterion. The paper's Fig12 lower label CR7.4 differs
from the surrounding 10/2 kHz prose. Actual source ADC/PWM/voltage,
current rating convention and synchronized measurements remain absent.
The frozen runs assume 370 rpm, 22 pole pairs, 400 V ideal bus,
fixed speed, no outer loop, and a conditional 17 A endpoint monitor.
Neither source error nor 17 A physical overcurrent can be established.

At 2 kHz the archived forecast RMS is 3.799905/1.011823/1.046765/
0.143703 A for standard/literal/corrected-R/rotated-flux, respectively.
At 10 kHz the literal branch is worse than standard, 0.196616 vs
0.126007 A. At 1 kHz the literal mean q=9.693794 A despite its conditional
13.3 A reference. The 2 kHz standard case at 12.84 A reference completes;
12.85 A stops after 8 endpoints. Modelled current/monitor differences are
not source numerical acceptance. The archived analytic sensitivity
bounds are preserved as historical data, not independently re-derived.
No raw archive, source plot or trace is redistributed. No original
publication, hardware, or full-paper reproduction gate is changed.
