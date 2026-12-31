# Armstrong classic 6.3: conditional delay/force resolution and single-sample confounding

DOI 10.1016/0005-1098(94)90209-7. The historical roster identifies an exact
institutional PDF SHA b132990f09161b9caa83f6066db9834ff670de3232b7027c015d6f5c12b86105
and historical scoped-evidence fingerprint
6a4ccb29ab7043b79415be739d9c8597a2dbf0ee15f60998a5981ee231f581df,
reporting 43,200 native steps and 17,920 generated algebraic samples. Neither
historical PDF nor receipt bytes were available for this session; the old
claim remains historical, not independently reverified or rerun.

This new diagnostic reuses the hash-pinned existing Eq5/Eq7 positive-sliding
projection and source transcription (printed pp1094,1096). No new model,
source acquisition or native dynamic integration. Five assumed affine
velocity histories have the same current .05m/s and slopes 0,+.5,-.5,+2,-2
m/s². Complete contiguous 1ms historical snapshots select 0 comparator or
3–9ms candidate lag; 5ms is a declared conditional reference, not identified
from measured data. Coefficients Fc3N, Fs8N, vs.06m/s and fv2Ns/m are synthetic.
The existing compiler uses unit-one numeric scales, host verifies SI values.
Friction force is a positive resisting magnitude; zero/negative motion,
wrong clock, missing/future epoch, fractional delay or invalid coefficient
ordering are rejected. No continuous intersample history or DDE solver.

64 admitted compiler projections, independent rational expression agrees
within 1.78e-15. Two illustrative pairwise ±.01/±.05N force intervals test
which exact synthetic candidate intervals overlap the reference interval.
These are not measured instrument tolerances, statistical confidence or
estimated physical delay. Constant velocity overlaps all delays. At ±.01N
the reference 5ms alone overlaps on nonzero ramps. At ±.05N, ±.5 m/s²
ramps overlap 3–9ms, +2 ramp still isolates5ms, −2 overlaps4/5/6ms.

Allowing a common Fc/Fs offset on the +.5 ramp at one sampled point makes
all eight delay candidates match exactly; offsets range −.096824 to +.117820N.
Do not fit again at the separate held −.5/+2 slopes: for example zero-delay
training-fit offset +.117820N gives residual +.231781/−.372899N on those held
conditions. Only the constructed 5ms reference matches both; this does not
prove actual parameter identifiability with unfamiliar coefficients or noise.
No original raw synchronized force/speed, reversal/presliding, physical contact
calibration, true delay, author reproduction or hardware certification.

```sh
PYTHONPATH=src:. python -m benchmarks.armstrong_delay_identifiability --output /private/armstrong.json
PYTHONPATH=src:. python -m benchmarks.armstrong_delay_identifiability --output /private/armstrong.json --verify-only
PYTHONPATH=src:. python -m unittest discover -s tests -p test_armstrong_delay_identifiability.py
```

Atomic fresh output and exact bounded regular-file replay; no raw samples.
Trusted pinned checkout, no concurrent modification.
