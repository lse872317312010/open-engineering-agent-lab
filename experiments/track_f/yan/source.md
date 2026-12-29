# Yan et al. | saturation-aware MTPA

Independent derived transcription of [Yan, Wen, Cui and Peng, Electronics
13 (2024) 699](https://www.mdpi.com/2079-9292/13/4/699),
DOI 10.3390/electronics13040699. Read the publisher equations, tables and
figures. This study asks whether the printed fits reproduce the current
and torque curves. It has no access to the authors' instrument logs.

## Identification anchors

* Section 4, Tables 1–2 give three pole pairs on each prototype and rated
  currents of 12 and 4 A. Use these as upper sweep endpoints as corroborated
  by Figs. 10 and 14. The 100 µs sample/PWM period describes their rig.
* Eqs. (4)–(7) require equal-speed records under opposite position offsets,
  then steady zero d current. The offset magnitude and paired raw records
  are missing. Fig. 5b supplies only an approximate mean command voltage.
  In a separate Eq. (7) diagnostic interpret the caption's 600 rpm as
  shaft speed, convert to electrical rad/s using the pole pairs, and take
  the constant 2 A operating point. Figs. 3 and 6 directly annotate
  0.4214 Wb and 0.04715 H for Motor 1. Fit residuals need not vanish.
* Section 4.1, Fig. 9 and Eqs. (2)–(3), (11)–(13) permit a standstill
  arithmetic check. At 0 rad, 0.0022 A d and zero q, the phase signs
  are +/−/−. Dd is three times OEAL's amplitude-invariant dq transform
  of those signs. Use the printed falling slope −2π·100·0.4722 A/s,
  −9.598 V command and 0.454 V distortion estimate. Recompute both with
  the authors' 3.14 and with π. The text's 0.5 A command and caption's
  1 A disagree. Use the measured peak in the worked example. The reported
  26.24 mH and Fig. 13c's 32.9 mH are the primary d inductances.
* Sections 4.1 and 4.3 supply (a,b,c,d,e) in H/A², H/A, H, Wb/A and Wb.
  For Motor 1 these are (−4.621e−5, −8.841e−4, 0.04907, −0.00829, 0.4394).
  For Motor 2 use (−0.0002429, −0.002636, 0.06685, −0.007501, 0.2291).
  The experimental RLS records are unavailable. Use the published fits.

## Static model and independent tests

Write x = id and q = iq in peak amperes. Eqs. (14)–(16) use g = d q + e,
f = a q² + b q + c, and Te = 1.5 p q [g + (Ld − f)x] N·m. No d dependence
of the fits, dynamic saturation or voltage limit is inferred. For fixed Is,
q = √(Is² − x²). Eqs. (18)–(20) imply A x² + B x + C = 0, with
A = Ld − 3 a q² − 2 b q − c, B = 2 d q + e, C = (f − Ld) q².
Since q depends on x, solve on [−Is, 0] via scipy.optimize.brentq and
check the Eq. (21) branch as −2C/(B + √(B² − 4AC)). Setting q = Is first
gives a negative discriminant at Motor 1's 12 A. Include this negative control.

Sections 4.2 and 4.4 specify three schemes. Compare (1) constant c,e,
(2) varying f with fixed e and (3) both fits. Taking the zero-q intercepts
as fixed values is a reconstruction choice. The paper specifies only zero
d current, which leaves the q operating point ambiguous. Evaluate every
command on the same fully varying magnetic map. In trace.csv, torque_nm
is this common-map comparison. The scheme_torque_nm and grid_max_nm columns
use each scheme's own objective function. Use nominal Table 1 Ld only in
a separately labelled sensitivity calculation.

OEAL 2afcdca77f75e93babd9d613a26ef5111f49a2e3 (LicenseRef-MITNC-1.1)
provides PMSMState and electromagnetic_torque with a structural four-field
adapter. No inertia is published, so no mechanical state integration is
attempted. NumPy 2.3.5 and SciPy 1.17.0 (BSD-3-Clause) provide arrays and
the scalar root routine. The sweep is a set of independent operating points.

Before implementation, fix numerical tolerances of 1e−10 A for the radius
and Eq. (21), 1e−10 Wb·A for Eq. (20) and 1e−10 N·m against expanded
Eq. (17). Independently maximize Eq. (17) over 32769 uniformly spaced
angles with q ≥ 0 and either d sign. Require the continuous candidate to
be within [−1e−10, 5e−7] N·m of the sampled maximum, and check the fixed
case against its closed form. Check Eq. (13) to the printed 0.01 mH
rounding using 3.14. Reject out-of-range current, invalid fits and
non-real branches. These checks address algebra and numerical consistency.

## Figure evidence

The input stores approximate marker centers in pixels from the publisher
article images, origin at top left. A frame is [left, right, bottom, top]
in pixels, with axis limits in increasing physical units. Compare Figs.
4, 7 and 12 with the fits and flag extrapolation relative to the approximate
outer marker currents. Inspect the 4 A trajectory ends in Fig. 14 and the
red rightmost values in Figs. 10c, 15b (locked rotor) and 16c (rotating).
Allow five pixels for graphical reads. This describes raster resolution.
Experimental measurement uncertainty is unknown. Record differences even
when the numerical checks pass. Figure URLs follow
https://mdpi-res.com/electronics/electronics-13-00699/article_deploy/html/images/electronics-13-00699-g014-550.jpg
with the three-digit figure number substituted. The rendered sizes (width
by height, pixels) for Figs. 4, 5, 7, 10, 12, 14, 15 and 16 were 550×263,
550×291, 550×264, 550×294, 550×799, 550×452, 550×920 and 476×1000.

Motor 2's rated commands extend above the final flux marker in Fig. 12a.
An additional diagnostic therefore reads all three Fig. 14 curves at row
165 (q ≈ 3 A, within both fitted data ranges). With q supplied by the
graphic, evaluate Eq. (21) directly to compare d currents inside the range.

Section 6 reports maximum torque gains of 2.1% and 3.2%. Model comparisons
at the rated endpoints cannot establish those experimental claims. The
Data Availability Statement directs requests to the authors. Resolving
discrepancies requires the actual current setpoints, baseline constants,
voltage scaling and paired voltage, current, speed and torque records.

## Post-hoc continuous maximum check

The angular grid cannot exclude an unsampled peak. A separate exact-arithmetic
check uses the decimal coefficients as printed, for each positive current and
each scheme's own objective. For q ≥ 0 the fitted Lq exceeds Ld on the interval,
so reflecting x > 0 into −x cannot lower torque. On x ≤ 0 set
t = −x/(Is+q), x = −2 Is t/(1+t²), q = Is(1−t²)/(1+t²). In the open interval
0 < t < 1 we have dx/dt < 0 and q > 0. Eq. (20)'s residual is −q times
the derivative with respect to x of Te/(1.5p). Its sign therefore matches
that of dTe/dt.

Write z = t/(1−t), D = (1+z)²+z², X = −2 Is z(1+z), Y = Is(1+2z).
Then x = X/D and q = Y/D. Multiply the residual by D⁴(1+z)⁴ to obtain
a polynomial of degree at most 12. The extra positive factor was chosen
after some degree-eight polynomials had multiple sign changes. Clearing
rational denominators and a positive common factor gives the ascending
coefficients z0...z12 in angular_bounds.csv. For every positive sampled
radius the coefficient signs start positive and end negative with exactly
one change. Thus the polynomial has exactly one positive root by Descartes'
rule of signs. Equivalently, divide by z to the power of the first negative
coefficient. The positive terms then strictly decrease and the negative
terms are nonincreasing, so the sum crosses zero at most once. Endpoint
signs ensure a crossing. This stationary point uniquely maximizes torque
on the motoring semicircle. The six zero-current rows are trivial singletons.

The t_lower, t_upper, max_nm_lower and max_nm_upper columns of angular_bounds.csv
are integer multiples of 10⁻¹² in 1 and N·m respectively. The polynomial is
evaluated with integers at both ends of a bracket around each computed t.
As t increases through the bracket, q decreases, −x increases, and the
positive flux and saliency do not decrease. Bound their product term by term
and round outwards. This tests the continuous *scheme* objective, not torque
on the common map for a different scheme. Lean checks the rational circle
and denominator identities. Python checks the finite signs and intervals.
The derivative and uniqueness argument is mathematical reasoning, outside
the Lean claims. None of these statements validate the fits or the rig.

## Additional Fig. 14 diagnostic after the initial mismatch

For scheme 3 on Motor 2 take all visible red rows in the overlapping fitted
q range 1 to 3.5 A, pixel rows 129 through 312 inclusive. Define red by
R − max(G,B) > 60 on 8-bit RGB. Take the median x of each nonempty row.
The 162 coordinates, image dimensions and hashes of the local renderings are
recorded in input.json. The hashes identify the rendered bytes used here,
which may differ from a later download or a differently scaled publisher file.
The underlying plot is a curve, so adjacent samples are highly correlated.
The aperture of five horizontal pixels (about 0.0415 A) is only a reading aid.

At each of these q values evaluate Eq. (21) separately for identified
Ld = 32.9 mH and nominal Ld = 38.1 mH. The nominal choice is closer on
all 162 visible rows. Its mean absolute d-axis difference is about 0.0071 A,
versus 0.1387 A for the identified choice. As an additional diagnostic,
Eq. (20) has coefficient x² − q² on Ld. Solve for Ld on each plotted row
by subtracting the residual divided by this coefficient from the original
Ld. The median is about 38.37 mH. No model parameter is replaced by this
estimate. The graphic cannot establish the actual controller calibration.
