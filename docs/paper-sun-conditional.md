# Sun 2025: conditional observer-state handoff benchmark

The original source-blocked historical fixture (`benchmarks.cd_sun`) is unchanged.
The owner has since supplied the matching article, DOI 10.1109/TIE.2025.3552258,
whose private bytes are validated immediately before this benchmark. No PDF,
publisher figure or author waveform is copied to the repository. The new
benchmark uses the existing native dq plant, inverter port, independent matrix
reference, and content-addressed paper evidence. It does not register a new
solver, replace the source-bound historical record, or admit the full paper.

Problem: determine whether initial ESO state mismatch explains conditional
current excursions in a moving, loaded, fixed-speed PMSM. Reuse the existing
OEAL current fixture and published ESO/prediction structure, isolate unconfirmed
startup and voltage-port semantics. All prior samples are causal; hardware
guard and original author startup are not established.

```sh
PYTHONPATH=src:. python -m benchmarks.cd_sun_conditional outputs/sun-handoff \
  --source /local/private/exact-paper.pdf
PYTHONPATH=src:. python -m unittest discover -s tests -p test_cd_sun_conditional.py -v
```

The complete research run needs SciPy from existing research requirements. Basic
negative tests require only base dependencies. The input must match the reviewed
source SHA-256 exactly; it may not be placed in the output directory.

The 90 frozen conditions use three speeds (400, 800, 1000 rpm), three observation
voltage ports, two four-sample prehistories and five initializations. 18 of 18
cases each complete for steady assumption and both causal estimators; 18 of 18
zero and 18 of 18 measurement-only initializations cross a conditional 40 A
sample-endpoint guard. Max complete current 6.160654 A; actual-voltage
tail RMS max 0.862076 A, issued-voltage 0.448177 A. No apparent advantage of
derivative initializations in this noise-free fixture. Both full numerical
replays agree within 1.626 microampere across 17,352 ticks each. 360 streams
include the separately replayed prior histories. Not author original curves,
not active nonlinear compensation, not hardware. No formal paper acceptance.

Source and independent reference gates are distinct. Remaining: author
filter/guard, applied voltage and startup semantics, noise sensitivity and
original experiment settings. Retain all negative cases and their stopped
traces.
