# Alzayed et al. (2026): dynamic direct-voltage IPMSM MTPA

DOI 10.3390/designs10040068, Designs 10(4), 68, CC BY 4.0.
Exact publisher PDF19 pages, 3,839,701 bytes SHA
b6f872d929b5f36c59d951cee2d5255f1d003cdf1717a7f67cabccb027f173fd.
https://www.mdpi.com/2411-9660/10/4/68.
Operator supplies exact authorized local PDF and two reviewed renderings;
no source PDF or original figure/data redistribution.

```sh
pdftoppm -f 11 -l 12 -r 180 -png /local/source.pdf /local/page
python -m benchmarks.alzayed_direct_voltage /local/source.pdf /local/page-11.png \
  /local/page-12.png /local/result.json
```

Page11 SHA1d94449cec50a6afda313f143ab97fdcd8c329c98c69e8aff1014aa78d5d1e2a;
page12 SHAcdc80b51b5e72d038d9e31f4d1cd6fd7aa424f91de9b73d00dd2b8813e380692.
Standard raw extraction Poppler25.03.0 55,379B
SHA673ce1d9d870c345953cff6130144c6a2e56a91767c0bcba0517f5ee9d1e68f0,
12 controls pages4/7/13; strict intake rejects, offsets retained, separate
typed reviewed Eq5/8 source only, no silent sanitization.

Source p5 Eq4a literal negative q-voltage term disagrees with
independent inverse of Eq1; at1800rpm, no-load voltage(0,61.073V),
literal −51.245A d current vs independent0. Source Eq5 printed
coefficient w²LdLq−R fails dimension compiler; candidate R²
passes. Using source grid 2001 magnitudes ×51 angles but explicitly
conditional amplitude base 350/√3V (source does not give per-unit
base), literal inverse torque max difference70.484Nm, literal expanded
Eq5 .48155Nm, candidate expanded vs independently computed torque
2.84e-14Nm. Source Eq7 substituted q differs from Eq4b; at conditional
rated MTPA point actually iq25.584A, literal mechanical/electrical omega
readings give torque −.246/1.421Nm vs target19.8Nm. Keep both
source interpretations: no author confirmation or source-error claim.

Source Fig5/6 bounded visible measurement display: original phase-A
current red in middle of steady loaded segment, avoiding inset,
conservative ±3pixel peak bound13.239A; Fig6 blue RMS median8.276A,
conservative derived phase peak12.841A. With Table1 amplitude-invariant
dq parameters, theoretical MTPA peak needed for 19.8Nm is29.968A,
RMS21.19A. Conditional MTPA torque upper bounds from displayed currents
7.089Nm /6.845Nm respectively. Fig5 amplitude visible median162.874V
and angle70.065°; source voltage/current scaling, instrument convention,
parameter identities and physical waveform unknown. These are finite
display/canonical-model consistency gates, not proof of author actual
hardware error. Fig6 displayed startup/loading/unloading/stop peak
reduction64.50/32.93/10.32/96.61%, all author text64/34/11/96 within
conservative independent three-pixel guard. No source current trace
reconstruction or exact sampling/settling claim. Table2 reciprocal
IAE normalization127.77% rounds128%; ordinary reduction21.735%,
not 128% reduction. Keep source distinction.

Native conditional electrical witness source Table1 3pole pairs,
R=.2ohm, Ld4.2mH Lq8.3mH, flux=.108Wb, 350V, 20kHz sample/4kHz
switching. Speed fixed at original1800/500/10rpm and independent
negative −500rpm; current initialized at theoretical MTPA torque
condition plus explicit2A d perturbation. Source Eq9–13 one-step
electrical recurrence using previous actual voltage and measured current;
Eq10 uses previous q as printed. Eq8 backward voltage algebra compiler
checked. Two branches: applied each 50us sample or five-sample held
stationary voltage, source precise PWM/load timing not given. Printed
atan and quadrant-correct atan2 kept separately. Source Table1 PI
gains are published but mechanical inertia, voltage angle PI state,
iterative details and exact physical application are not; no invented
speed loop or actual load step. Initial torque label is a conditioning
point, not a fixed-speed torque feedback target.

Actual16 cases, 23,062 native held integration intervals, 11 numerical
completions and five current>100A guard exits. Independent augmented
exact matrix exponential checked identical applied voltage,
current max3.53e-8A, Eq8 compiler1.14e-13V. Some conditional completions
do not preserve initial torque even if close to MTPA locus; not a full
closed-loop pass. At10rpm, sample-wise corrected angle ends9.73Nm,
five-sample hold gives −.024Nm and399 clamps; reversed atan case guard
exits. Preserve failures without claiming author system failure. No
source full-paper, actor/Simulink or independent hardware acceptance.
