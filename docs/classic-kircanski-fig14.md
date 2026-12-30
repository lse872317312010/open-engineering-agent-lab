# Kircanski/Goldenberg 1997: original restrained torque frequency response

DOI 10.1177/027836499701600207, IJRR 16(2), 214–239, exact coauthor
journal PDF SHA-256
`8c6b837c727dfae9ad005ba7f00b4d56cf3e84de5b38713d5d15921b99de76c6`.
Authorized local source is required, not redistributed.

```sh
PYTHONPATH=src:. python -m benchmarks.classic_kircanski_fig14 \\
  --source-pdf "$OEAL_KIRCANSKI_PDF" --out kircanski-fig14.json
OEAL_KIRCANSKI_PDF="$OEAL_KIRCANSKI_PDF" PYTHONPATH=src:. python -m unittest discover -s tests -p test_classic_kircanski_fig14.py
```

Classic 7.4 previously checks the reduced port scaling, literal
nonlinear constitutive law, approximate Fig. 11 stiffness and Fig. 12
hysteresis conditional nonlinear native runs. This separate check is
the actual Fig. 14 **stiff contact** motor-current-excited torque FRF;
the text says frequencies beyond 100 Hz could not reliably be
obtained. No output beyond 100 Hz is used.

The source diagram's ordinate specifies **magnitude in dB × 5**
and phase in degrees. Source page 230 is rendered at three pixels/PDF
point. Three visually located solid measured trace anchors are
checked against actual ink, with expanded ±6-to-10-pixel graphical
boxes (not trial or statistical uncertainty). Peak ~21.29–23.66 Hz,
phase −90° crossing ~34.23–39.05 Hz and relative peak gain to the
2.11–2.34 Hz reference ~3.46–4.50 dB. Prose says about 25 Hz; an exact
agreement with its approximate wording is not expected.

Under the restricted ideal **positive-gain, no-zero, no-extra-delay,
second-order** transfer-function hypothesis, the −90° crossing is
the undamped natural frequency and the resonance/frequency ratio
sets damping ζ. Its relative peak gain must lie about 0.38–1.12 dB
under independent display intervals, disjoint from the measured
relative peak box. This does not disprove the authors' approximate
second-order description or their plotted dashed estimate, which
is not fitted here. Normalization to the low-frequency reference
cancels unknown source constant transfer gain. Real fixture
compliance, nonlinear effects, sensor phase and actuation dynamics
remain unknown.

Source identified motor inertia 8e−6 kg m², viscous damping
6.4e−4 Nm s/rad and N=50; previous source audit established the
N² vs printed N damping reflection discrepancy. Fig. 11's graphical
stiffness span (19–36 Nm/degree rounded outward) is converted to
Nm/radian and **conditionally** treated as effective flexspline
stiffness. The native restrained mechanical plant uses ratio N+1,
stiffness multiplied by ((N+1)/N)², and ideal external reaction
holding the load fixed. C-end torque normalization uses N+1;
sensor torque differs by (N+1)/N. Inactive motor electrical
parameters are placeholders; no electrical simulation is claimed.

The coordinate-correct reflected damping predicts 36.02–50.31 Hz
peak across stiffness endpoints; printed-N sensitivity gives
37.13–51.11 Hz. Neither coincides with the 21–24 Hz displayed
measured peak. Twenty-eight frequency-domain checks of the existing
native joint RHS reduced linear operator versus the independent
complex transfer equation pass. Conditional stiffness inferred
using source inertia and phase crossing is approximately
925–1204 Nm/rad; conditional required reflected damping
4.39–5.82 Nm s/rad versus 1.6 under the documented N² scaling.
Neither inferred quantity is a fitted or accepted author
parameter. Retain actual torque-reference normalization, contact
stiffness, excitation level, sensor stiffness, hysteresis and
saturation as open physical gates. No full scientific or hardware
acceptance.
