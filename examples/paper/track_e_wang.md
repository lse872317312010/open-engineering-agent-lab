# Wang, Fang & Xu (2025) · Dual-encoder vibration signal

[Applied Sciences 15, 5476](https://www.mdpi.com/2076-3417/15/10/5476),
[DOI 10.3390/app15105476](https://doi.org/10.3390/app15105476), CC BY 4.0.
Derived transcription checked against the [publisher's updated PDF, 14 May
2025](https://mdpi-res.com/d_attachment/applsci/applsci-15-05476/article_deploy/applsci-15-05476-v2.pdf?version=1747217162).

## Executed binding

For mechanical motor and output angles in the same positive sense, Eq. 1
and Table 1 (p. 13) give N = 81. With synchronized unwrapped readings,
Eq. 14 (p. 7) gives e = θ₀ − Nθᵣ. Apply the same map to speed and acceleration
(Eqs. 15–17). Units are rad, rad/s and rad/s². Section 3.1.1 (pp. 7–8)
samples the angles every 1 ms. Figure 5 uses 648000/π arcsec per radian.

Use OEAL's nine-state `run_joint` with `studies.MOTOR`, `studies.DEFAULT`
and `JointParameters(ratio=81)` for streams `native_control` and `encoder`.
For a second fixture, `phase_control` and `phase_encoder`, use Table 1's
phase values as Rs = 0.25 Ω and Ld = Lq = 4.9 mH. This mapping into Eq. 22
is conditional on the phase and dq conventions. OEAL's current PI derives
its gains from these parameters at the same nominal bandwidth. The 13.6
Vrms/krpm back EMF entry does not identify the voltage convention, pole
pairs or flux separately. The remaining motor, control, load, compliance,
losses and thermal parameters in both runs are synthetic. Start at rest,
25 °C and zero external load. The +5 A q reference begins at 5 ms with a
one-control-tick delay. Retain 0–30 ms inclusive at 50 µs control spacing
(5 µs RK4), then take every 20th sample. At each selected state, evaluate
native `electromagnetic_torque` and `joint_rhs` for simultaneous accelerations.
Equal fixture d/q inductances remove the reluctance term in Eq. 23.
The primary residual uses no numerical differentiation, wrapping or quantization.
Table 1 lists 20-bit resolution and §3.2.2 mentions 40 µs transmission
delay. The channel-specific resolution, alignment and preprocessing remain unresolved.

A separate angle-only sensitivity rounds both unwrapped angles to the nearest
20-bit code per revolution with common zero, ties to even. Apply Eq. 14 to these
two readings. If one code is h = 2π/2²⁰ radians, the worst-case error bound
is (1 + N) h/2, or 50.6744 arcsec. At 1500 rpm with ideal rigid motion and
1 ms sampling, the two code phases repeat after 405 ticks. Independent exact
rational rounding gives residuals from −40 through +40 codes (±49.4385 arcsec)
even with no vibration. The full sequence is stored in `checks.resolution.counts`.
Fig. 14's 50 mm/s test reports ±25 and ±9 arcsec. That trajectory, operating
point and signal chain are unknown. These bounds cannot attribute either
reported amplitude to quantization.

An independent rigid-motion check at the Table 1 motor rating of 1500 rpm
gives zero residual for a common delay. A 40 µs lag on the output alone
gives +1296 arcsec, or −1296 arcsec on the motor alone. These are
conditional constant offsets, separate from vibration amplitudes and
from the native fixture.

Check the angle independently as N times the sum of native elastic strain
and the sinusoidal transmission error. Reversing N or delaying only the
output by one encoder sample must produce discrepancies. Cross-check
both derivatives by five-point centered differences of the 50 µs stream
at all interior encoder samples except the 5 ms step. Numerical budgets
are 1e−12 rad and N·m for identities, 1e−6 rad/s and 0.1 rad/s² for that
stencil. These checks concern the adapter on the frozen fixture.

## Conditional equations and limits

Equation 19 (p. 8) partitions kαe and α(më + cė). A displacement convention
y = αe in metres makes both terms forces in N. Equation 27 (p. 10) adds
f to an angular acceleration. A physical conversion is missing. Keep
these interfaces separate. Given acceleration-domain f and fₙ externally,
the printed continuous-time equations can be evaluated pointwise.
The observer states carry rad, rad/s and rad/s², with β gains in s⁻¹, s⁻²,
s⁻³. The speed-error integral carries rad. The PI gains use s⁻¹ and s⁻²,
respectively, and b₀ maps N·m to rad/s².

* Eq. 28 uses innovation z₁ − θ₀, rates (z₂, z₃ + fₙ + b₀T*, 0)
  minus β times that innovation. Figure 6 (p. 11) shows the reversed
  innovation and routes f into the observer in place of fₙ.
* Eqs. 32–35 (p. 11) give b₀T* = PI(ω* − z₂) − a* + fₙ + f.
  At a zero PI contribution and exact estimates (including z₃ = fₙ),
  Eq. 28 minus Eq. 27 gives speed-derivative mismatch fₙ − f. The plant
  acceleration minus a* is 2(fₙ + f − a*). Unit input directions expose
  these signs independently of the unknown gains.

With hypothetical conversion g from N to rad/s², let km = g m α and
kc = g c α. Write a for the motor acceleration, ar for the output
acceleration and v for the speed residual. Eqs. 14–17 and 26 then imply
(1 − km) a = kc v + fₙ + b₀T* − 81 km ar. Substitution of Eq. 35 gives
(1 − 2km) a = 2(kc v + fₙ − 81 km ar) + PI − a*. The implicit coefficient
can vanish. These identities do not identify g, provide the missing
parameters or prescribe a delay to break the loop.

The article does not give the required observer, feedback and vibration
parameters, tracking differentiator realization or raw encoder histories
(data by request). Direct subtraction of the two columns of Table 2 (50 mm/s,
p. 16) gives decreases of 0.368 mm, 4.88 mm/s and 140 mm/s² after converting
acceleration to the abstract's units. The abstract (p. 1) reports 0.533 mm,
10.12 mm/s and 0.49 mm/s². Table 3 (p. 19) lists 300 and 400 mm/s under
one 300 mm/s caption. Reproducing the authors' ADRC, their six-axis robot
or their performance comparisons requires more evidence.
