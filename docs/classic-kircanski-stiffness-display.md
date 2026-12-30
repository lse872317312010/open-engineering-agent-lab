# Kircanski classic 7.4 Fig.11 stiffness / Fig.12 hysteresis comparison

Source: 10.1177/027836499701600207, exact authorized PDF
SHA256 8c6b837c727dfae9ad005ba7f00b4d56cf3e84de5b38713d5d15921b99de76c6.
The existing FRF, free-current and literal-law gates remain separate.

Run with local Python NumPy/SciPy/Pillow and Poppler (source not distributed):
```sh
PYTHONPATH=src:. python -m benchmarks.classic_kircanski_stiffness_display --pdf /authorized/kircanski.pdf --output /local/result.json
OEAL_KIRCANSKI_PDF=/authorized/kircanski.pdf PYTHONPATH=src:. python -m unittest discover -s tests -p test_classic_kircanski_stiffness_display.py
```

Eight manual measured-cross anchors (not the dotted fit) on the original Fig.11
are affine-axis calibrated from 120 dpi. First mark touches the vertical axis;
its nominal torque is set to zero. Remaining mark coordinate tolerances are
+/-0.08 Nm and +/-0.35 Nm/degree; not sensor uncertainty. Fig.12 six distinct
off-grid columns use manually bracketed stroke windows, black ink support in
3/5 pixels and exclusion of broad horizontal grid ink; the resulting extrema
include padding of 4 pixels. These are visible envelope samples, not
reconstructed raw records or branch/time identities.

The source defines stiffness using the small sinusoidal torque/angular
amplitude ratio around bias. A conditional tangent reinterpretation integrates
the reciprocal positive piecewise-linear measured stiffness against torque
to infer elastic deflection; reflect oddly to negative torque and evaluate
rotor angle/50, zero nominal anchor, +/-0.4 Nm directional trial. No fitted
Fig.12 parameters, no claim this measured finite-amplitude ratio is a true
local derivative. Gear and sensor serial compliance, true excitation
amplitude, branch synchronization and friction state unknown. Horizontal and
vertical source marking tolerance is propagated conditionally through the
monotone interpolated Fig.11 family: extremal earliest/latest interior knots,
uniform upper/lower ordinate tolerance, first angle anchor fixed at zero;
held rotor abscissa padded by 4 pixels. The interval concerns this declared
family only, not arbitrary interpolation/physical models.

Independent reciprocal quadrature checks the analytic piecewise integral
and inverse; 12 existing OEAL compiled Eq.13 literal torque evaluations
are compared with independent algebra using source stated SI parameter
values. The literal result is a negative tangent in this range and misses
all six Fig.12 visible boxes. Conditional tangent reinterpretation with
source directional friction: 0/6 both candidates inside, 3/6 center envelopes
overlap, 4/6 after graphical uncertainty propagation; two highest-angle
columns remain disjoint. This is a static compiled model/source display
diagnostic, not a dynamic hardware reconstruction, not full scientific
acceptance or proof of author error. In particular, a missing sensor stiffness
could affect interpretation; the printed stiffness is a joint measurement,
not necessarily flexspline-only.
