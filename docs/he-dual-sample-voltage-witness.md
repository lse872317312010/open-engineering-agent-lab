# He dual-sample identification: switched voltage evidence

Frozen protocol for a small, simulation-only mechanism study, not the paper's
controller or full experiment. Sources: He et al. (2026),
[DOI 10.3390/s26031072](https://doi.org/10.3390/s26031072), §2.2, §4 and
Tables 1–3. See also the [Jia et al. abstract](https://doi.org/10.1109/TPEL.2026.3737586)
for the distinct concept of eCAP-assisted voltage reconstruction.
No board, firmware or production model changes. MATLAB/Simulink is not
available on this runner; the research contract is a known-input, linear
SPMSM with event integration, executed in Python/SciPy and motulator. This is
not an equivalent substitute for an original Simulink or hardware result.

- Paper-parameter analogs: 4 pole pairs, 4 kHz PWM, 0.64 ohm, 5.50 mH,
  0.142 Wb, 500/2000 r/min, q reference from 4 Nm. The 400 V DC bus and
  ideal observations are substitutes; the 380 V rated motor is not evidence
  of the paper's DC-link value. No paper numeric accuracy is a target.
- Independent transfer: 48 V / 100 kHz center-aligned carrier, one held voltage
  command per carrier, two ADC apertures at carrier boundary and midpoint,
  fixed speed +7000/-7000 r/min, 10 pole pairs, 0.30 ohm, 0.80 mH,
  3 mWb, 1 A q reference. The endpoint is the next boundary observation.
- Each combination runs with and without 0.5 A peak, 10 Hz d-axis feedforward
  excitation; start with 20 ms warmup and score the next 100 ms. Currents are
  simulated, not prescribed measurements. No clock/ADC noise and no truth
  injected into the fit other than expressly labeled oracle inputs.
- Each of these cases uses a clean, an imposed three-leg pulse shift of
  [+150, -150, +75] ns (pulse widths unchanged), and the shift plus an imposed
  balanced series 50 milliohm ahead of the motor terminals. These are synthetic
  controls, not a GaN/IGBT model. Reuse motulator carrier and OEAL transforms.
- Compare A (whole-carrier command), B (actual simulated edge/state dwell
  times and synchronized DC bus), and C (motor-terminal voltage integral,
  simulation oracle) on the same samples, estimator and current quadrature.
  Split into two half-period rows or merge into one full-period row; never
  take a point voltage as the mean of an interval. Hold the input in alpha-beta.
- Baseline regression in stationary coordinates is
  mean(v) = R*mean(i) + L*delta(i)/dt + psi*delta(exp(j*theta))/dt.
  Fit physical parameters using fixed column scales (1 ohm, 1 mH, 10 mWb),
  independent dense-current quadrature and separate endpoint trapezoids. This
  is deliberately not the paper's Eq. (6)/(7) recurrences, device compensation,
  gate Eq. (13), or FFRLS. The d-axis excitation and in-period data are the
  re-tested mechanisms. Record conditioning; rank alone is not a pass.
- Gates fixed before running: selected event current and integral agree with
  independent DOP853 to 1e-9 A and 1e-12 A*s; same pulse widths leave the
  full-carrier integral unchanged (mean-voltage difference <=1e-8 V);
  shift causes a nonzero (>0.05 V RMS) half-carrier error in at least one
  injected case per platform. In the injected full-rank cases B (no extra R)
  and C (all arms) recover oracle parameters within 0.05% using dense current.
  With extra R, B must recover true winding R plus 50 milliohm under the same
  gate, rather than true winding R; B and C other parameters must still pass.
  Endpoint/trapezoid results are scored against 3% kept separately, not used
  to accept the experiment or widen the primary tolerance. No inference that
  an actual terminal capture has oracle accuracy. All failures stay in output.

## Run and inspect

From a Python 3.12 checkout of this branch:

```bash
python -m pip install -e . numpy==2.3.5 scipy==1.17.0 matplotlib==3.10.8 tqdm==4.67.1 \
  'motulator @ git+https://github.com/Aalto-Electric-Drives/motulator.git@2ffbf1ae52d5fadcdffd85d10c80dd15fd2e39fa'
OPENBLAS_NUM_THREADS=1 python benchmarks/validate_he_dual_sample_voltage.py \
  --output outputs/he-dual-voltage
OPENBLAS_NUM_THREADS=1 python benchmarks/audit_he_dual_sample_voltage.py \
  outputs/he-dual-voltage
```

The 24 NPZ files contain complex αβ aperture rows and pulse state/duration
ledgers for 249,600 half-intervals. All powers and times use SI units; the first
record begins at 20 ms, and the window ordering is carrier then half. A gate
record is duration in seconds, followed by three binary upper-switch states;
zero-duration padding is a storage detail. The summary includes parameter fits,
signed errors, scope, and rejection results. The separate auditor independently
reconstructs switched voltages, checks angular epochs and current continuity,
recomputes rank-3 fits by QR, and rejects four mutated aperture fields. Full
trace files are hashed in the audit result.

## Interpretation of the fixed comparison

- For the 48 V cases with injection, the shifted pulses preserved the mean
  voltage over a complete carrier, while each half differed from the unshifted
  switching waveform by 1.731 V RMS in the complex space vector norm.
  With no added series drop, the same command used with half-window rows
  underestimated L by 7.16% in both directions. The full-window command fit
  had less than 0.002% L error in those two cases. Replaying the edge voltage
  recovered L in these noise-free fixtures.
- With 50 mΩ placed upstream of the winding terminals, the edge-derived input
  estimated 0.350 Ω (16.67% above winding R); the ideal terminal witness
  estimated 0.300 Ω. As both drops multiply the same current, more data or
  more frequent sampling alone cannot distinguish them in this formulation.
- In clean 48 V forward data, scaled condition improved from about 66,773 to
  5,861 with dual rows without injection, then to about 207 with 0.5 A d-axis
  excitation. The full-window fit with injection also had condition about 207.
  This compares these trajectories only; it is not proof of robustness to
  quantization/noise, full observability of an IPMSM or a general rank result.
- The paper-parameter 4 kHz cases are separate simulations, with an assumed
  DC bus, fixed speed, open-loop references, and no hardware/IGBT behavior.
  None of the 24 cases reproduces the paper's complete estimator or measured
  accuracy. In particular, capturing digital gate commands is not automatically
  observing the actual switch states or the voltage at the motor terminals.
