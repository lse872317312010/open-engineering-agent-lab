# Liu et al. angle-domain iterative learning (2026)

DOI 10.3390/app16083920, Appl. Sci. 16(8)3920, CC BY exact publisher PDF
23 pages, 4,197,402 bytes, SHA256
a8d4050eae16f149bc2adb0433d50dd1d429371a29a1786d89c0b310312dad18.
Strict source ingest rejects embedded control glyphs, preserving raw extraction
SHA and 24 page/offset/codepoint locations; typed Eq19 separately anchors the
conditional A-output/rad/s-error recurrence. Dimensionless gain does not type
check; no silent equation repair.

Operator-local source pages must be exact PPM renders at 140dpi (pdftoppm -f 17
-l 19 -r 140 source.pdf raw), hashes are pinned in the entry, no raw redistribution.

    PYTHONPATH=src:. python -m benchmarks.liu_angle_learning --pdf /local/source.pdf --pages /local/ --output /local/new.json

Actual source Figs12/13/15/16 FFTs label amplitude A while captions say speed;
Fig14/17 harmonic base 6.667/3.333 Hz for 100/50 rpm, p=4, establishes electrical
orders not mechanical (same labels imply 4x mechanical harmonic index).
No assumed conversion from A to speed. Compare Table4/5 displayed values with
baseline-connected red/blue bar interiors, ±3 vertical px guard. 11/12
table values overlap, 50 rpm second harmonic after ILC: Table5 3.39, Fig17 bar
3.8769 [3.7662,3.9877], Fig16b electrical peak 3.8627 [3.6052,4.1202]. A
6-pixel wider FFT guard could overlap Table5, so precision/source condition
remains unresolved; no author error determination. The source current THD
6.151→6.656% is an increase, not speed-ripple or current-THD simultaneous
improvement. Source Table4/5 six attenuation ratios retained.

Source Eq11 s=e_dot+c1 e+c2 |e|^lambda has literal negative-error derivative
with sign(e), missing in Eq12; at large negative e, the manifold flow points
away from zero (opposite sign equilibrium −1788.854 with Table2 gains 20,1,1.4).
Near zero |e|^1.4/e tends to zero, so linear term dominates, rather than
finite-time convergence from that manifold alone. This is a literal equation
interpretation and not an accusation. Eq21 dnp is acceleration, while Eq23
current feedforward 2/(3 p psi)*dnp requires torque; J and sign convention
cannot be silently repaired. Eq19 learns speed error with Q=.8; Eq26 proof
uses sliding surface with no forgetting, not the same literal recurrence.

Conditional native numerical gate: source motor 48 V, R=.06 ohm,
L=.19 mH, flux=.0133 Wb, J=4.03e-5 kg m^2, 4 pole pairs, Ts=100 us.
Table2 alternative PI controller Kp5 Ki13, current PI .716/.037, interpreted
in continuous SI gains with Euler discrete update. Source actual gains' units,
speed clock, damping B, current limits, NTSMC/ESO and angular table aperture/
interpolation are not known; engineering assumptions: B=0, all loops at100us,
circular voltage limit48/sqrt(3), torque-derived current bound using 1.91 Nm,
true speed/angle feedforward, dq hold, no delay, no saturation. This is small-
signal conditional PI comparator, not author NTSMC-ILC. Independent exact
ZOH matrix series about no-load equilibrium vs native nonlinear RK4
two subdivisions per hold, both electrical and mechanical indexing 1,2,6
at 50 and100 rpm. Per-case native sinusoid .001 A around analytical periodic
state, one harmonic period, not fitted source data. 37,500 native intervals,
12 cases, max speed deviation <7e-14 rad/s, independent local map max diff
6.4e-8, conditional radius .9999952; no full closed-loop admission.

Learning homogeneous per-iteration factor Q(1-P L) vs Q-P L from alternate
filter placement; 96 factors and independent repeated complex recurrence,
conditional response P (rad/s per A). Gain 8 A/(rad/s) and acceleration/rad/s
interpretations contract, A/rpm and Nm/(rad/s) diverge in this comparator.
Not actual source learning-table algorithm or gain selection; source Eq19
angle coordinate not proven to imply an electrical-sized table. No source
load transient or hardware validation inferred. Exact entry/result receipt;
no raw source or measured waveform redistribution.

Publication: both final paths are checked before source reads or simulation.
Same-parent staged files are flushed before no-overwrite hard-link publication,
receipt last as completion marker. On ordinary collision/failure only our
staged links are removed, existing files preserved. No concurrent adversarial
directory or crash-atomic two-file transaction claim. Use distinct nonexistent
result and receipt names and an existing unlinked output directory.
