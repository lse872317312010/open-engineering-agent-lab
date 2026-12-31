# Zhao source-indexed observer algebra and encoder epoch

DOI 10.3390/machines14091041, [publisher VOR HTML](https://www.mdpi.com/2075-1702/14/9/1041)
indexed Eq2/3, Eq4–10, §4.1, Table2, §4.2/Table3. CC BY, derived typed
math/source values only. No PDF read in this gate. Prior native
voltage comparator and Fig13/16 display are distinct; not replayed.
The ASMO/PLL baseline follows source Ref.3. Author numerical adaptation
and PLL gains, actual discrete observer update/applied-voltage epoch and
raw encoder/observer data are not available here; never borrow gains or fit.

Source p5, R=.128Ω, L=.153mH, flux .0166Wb, sampling100µs, normalized
detector denominator +.1V. Source encoder common trigger and one-sample
correction; ideal delayed encoder hypothesis only (older by100µs).
Steady 600/1000/1500rpm means 1.8/3.0/4.5 electrical degrees per sample.
Source separate +1000/-650rpm/s speed ramps 600→1500 and 1500→600:
9000 and 13846 complete sample intervals, second duration leaves
15.3846µs partial interval, not a known author endpoint epoch. Exact
linear ramp mean speed on last hold compared to independent integrated
angle and wrapped difference; no asserted source actual speed trajectory.
Fixed delayed-vs-aligned angle offset span0; within ramps span≈2.7°.
A constant angle shift does not change peak-to-peak or alter every RMS
identically if wrapping does not introduce discontinuities. For 1000rpm
Table3 printed RMS A/B/E 3.61/2.14/1.10°, conditional stale RMS bounds
reverse/direct triangle inequalities including ±.005° print rounding;
these are not reported stale source metrics. Ideal nearest mechanical
13-bit quantization gives .2197266 electrical degree LSB; actual encoder
calibration/interpolation unavailable.

Eq10 use ideal signed Eq2 compensated EMF, native Park d with independent
sine formula -omega*psi*sin(theta_hat-theta)/(abs(omega)*psi+.1). Positive
speed true-angle slope negative, antipodal positive. Conditional local
continuous PLL restoring sign with positive PI gains; no dynamic convergence
claim. -600 and zero are hypothetical outside reported source range:
reverse true-angle slope positive, antipodal negative; zero no excitation.
This does not claim the authors used reverse or omitted a sign mode.

Eq7 with frozen norm N>0 and integral I, alpha=σKp, q=σKi I/N,
g=σκ/N, implicit g=(alpha+q)/(1+alpha). Hypothetical stale algebraic
iteration g_new=alpha+q-alpha*g_old for the same frozen N,I, q=.4 and
dimensionless alpha .25/.99/1/1.01/2. Initial g=0, 10 iterations, independent
geometric closed form. α>=1 oscillates or diverges for this stale algebraic
solver; not axis update, actual gain law, discrete observer stability,
or author error. Eq9 frozen small-error sinusoidal observer gain g_v=κ/a:
linear EMF transfer g_v/(R+g_v+jωL); exact positive rotation cancels phase
lag for ideal known ω while attenuation remains. Ratios g_v/R .1/1/10
hypotheses, no a/κ inferred, interior/sinusoidal assumption only. In
g_v→0+ limit lag bound is atan(ωL/R), while amplitude vanishes and phase
of zero is undefined. Independent rotation parity, not actual ASMO state
or PLL trajectory. No native physical closed-loop/hardware acceptance.

CLI emits only canonical numerical JSON stdout to a fresh operator-owned file:
```sh
PYTHONPATH=src:. python -m benchmarks.zhao_observer_epoch > /private/new.json
PYTHONPATH=src:. python -m unittest discover -s tests -p test_zhao_observer_epoch.py -v
```
