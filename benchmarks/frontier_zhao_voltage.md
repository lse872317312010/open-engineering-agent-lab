# Zhao observer-side voltage compensation scoped replay

Official full text: [Zhao et al., Machines 14(9) 1041](https://doi.org/10.3390/machines14091041).
Source Eq. 20 two-point predictor, dual saturation, Eq. 23 cubic transition,
Eq. 32 same-state voltage-port contrast, Eq. 33 residual bound, Eq. 26-30 slow
local residual. PDF binary and original experiment data unavailable.
Derived equation transcription and synthetic fixtures only; no original
publisher text or waveform redistribution.

From a trusted exact reviewed checkout and private fresh output parent:

```sh
cache=$(mktemp -d)
PYTHONDONTWRITEBYTECODE=1 PYTHONPYCACHEPREFIX="$cache" PYTHONPATH=src:. \
OPENBLAS_NUM_THREADS=1 python -m benchmarks.frontier_zhao_voltage --out /private/new
PYTHONDONTWRITEBYTECODE=1 PYTHONPYCACHEPREFIX="$cache" PYTHONPATH=src:. \
OPENBLAS_NUM_THREADS=1 python -m benchmarks.frontier_zhao_voltage --out /private/new --verify-only
rm -r "$cache"
```

Outputs: result.json, trace.csv (discontinuous ideal sign stress),
smooth_trace.csv (separate constant d/q smooth terminal-hold fixture),
slow_trace.csv (local correlator), receipt.json. Exact runtime native source
pins checked; atomic same-parent publication; verify-only rerenders and checks
exact artifact inventory and bytes. Python assertions must be enabled.
Within same numerical environment only; not hostile host attestation.

Fast diagnostic uses the native PMSM, current PI, decoupling, average SVPWM,
Clarke/Park and existing held-voltage RK4 path. Source motor constants:
p=5, R=.128 ohm, L=.153mH, psi=.0166Wb, bus 24V, sample 100us.
Synthetic reference polarity steps, exact rotor angle, ideal sampled
discontinuous VSI disturbance with 0.6V amplitude per phase, half-period
held voltage. Observation uses actual actuation index, current now/prior
and known future PWM reference; this is offline conditional diagnostic,
not a causal deployable controller. Source threshold .2A, predictor
delta limit 1A, absolute 8A, fixed comparison ratios .5/1/1.5 (ratio zero
is a false-epoch negative control). Observer reconstruction is subtractive
and never fed into the PI/current commands. Retain all 36 worse RMS stress
cases and all 18 improved smooth cases; independent exact stationary voltage
ZOH and same-state native differential confirm arithmetic/ports, not actual
observer efficacy. The scalar cubic interior is separately compiler-checked
after host clipping, not the whole algorithm admitted.

Slow branch is a separate ideal sinusoidal iq=4A and local oracle ed
experiment. 100Hz source point sampling can alias sixth electrical
harmonic at 600,1000,1500rpm and particular initial phases; gate holds.
Non-author block-average comparator restores excitation, not a validated
paper modification. Stale-angle illustrative branch; no actual PLL.
Memory-aware 2x2 linear recurrence analysis preserves nonmonotone
error despite scalar approximation, with deadband/projection disabled.

No actual switching, ASMO/PLL dynamics, original ADC/PWM timings or
author waveforms, new physical experiment, full scientific or hardware
acceptance. Optional full unit test enabled explicitly with OEAL_ZHAO_FULL_REPLAY=1.
