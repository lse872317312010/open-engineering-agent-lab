# Yu et al. switching ESO / CCS-MPCC (source-bounded)

Wenfei Yu, Dejie Bo, Yanbin Han, Jia Han, Yufa Duan, Xin Wang and Ping Lin,
"An Improved Continuous Control Set Model Predictive Current Control
Algorithm for Permanent Magnet Synchronous Motor", Sensors 26(14), 4593,
published 20 July 2026, DOI 10.3390/s26144593.
Publisher https://www.mdpi.com/1424-8220/26/14/4593.
Exact VOR PDF retrieved from
https://mdpi-res.com/d_attachment/sensors/sensors-26-04593/article_deploy/sensors-26-04593.pdf,
30 pages, 29,005,427 bytes, SHA-256
95a67d83b1fcfaaa3c78930e49a04bba5caec0ef6968b5ad47bd7056f84d76e7,
CC BY 4.0. Do not distribute source PDF or figures through this benchmark.
The generic OEAL source ingestion limit is retained: this exact PDF is
oversized (20 MiB limit), explicitly tested to fail general ingestion.
A dedicated exact-length/hash bounded reader and Poppler text verification
bind local numerical facts, then a short independent functional transcription
is fed to the existing compiler. This is not generic source-ingestion
acceptance or automatic full-paper conversion.

## Source numerical and equation evidence

Table 1: R .31 ohm, L 1.73 mH, PM flux .05 Wb, 1 pole pair,
164.33 kg mm² inertia (= .00016433 kg m²); 5.5 kW, 380 V rated
voltage (not DC bus), 10.5 A rated current (peak/RMS not inferred).
Paper p13–14: current loop 6 kHz (166.67 microseconds), speed loop
1 kHz; 3000 rpm, load 0.5 Nm for four seconds after steady speed.
Paper p14 lists two LESO, five NESO, seven LNS1 and ten LNS2
gain/shape values, all applied literally in the conditional benchmark.
Inductance model-to-actual ratios 1/.5/.3. Source THD Table 2 is
experimental, not this native simulation. Table 3 reports absolute
percentage-point reductions, not relative percentages. All displayed
differences agree except LNS1 at .3 (13.27−12.24=1.03 pp displayed,
reported 1.02 pp); rounded values permit overlap, so this is not a
demonstrated error. Retain both and compute relative percentages separately.
The source states high-frequency ripple is not fully quantified and
closed-loop convergence under mismatch and noise remains unresolved.

Equation 11−8 must use the same k current in the slope difference.
Equation 12 refers instead to Eq13's k+1 current. Eighteen independent
voltage-delta witnesses preserve current-epoch differences (nonzero
change, zero and signed speed, signed delta L); same-epoch identity
max error 1.84e−15 V, literal k+1 branch max 1.01824 V.
Equation 15 lacks explicit direct flux mismatch term; isolated flux
difference .005 Wb with equal predicted currents yields 1.570796 V
at 3000 rpm. These are conditional algebraic observations, not an
inference about author code or full Eq15 error-sign convention.

Equations 19/21 explicitly allow discontinuity. LNS1 second injection
at +4 A threshold left=360, outer side=80, jump −280; +9 A jump
+240. LNS2 first/second correction at +4 A jump −548.72/−180,
at +9 A +104.78/+90 respectively; negative sign is odd.
Numeric values are in the stated SI interpretation, not inferred
normalizations. For Appendix sufficient BIBO hypotheses, alpha2 = 1/2
(n=1,m=2), 2m beta22 vs (m+n) beta23 gives LNS1 160 vs540 and
LNS2 360 vs540; 9^(−.5)=1/3 vs40/180=2/9. The Appendix illustrates
a speed-loop proof; this is a conditional literal substitution, not
proof of instability, not a necessary-condition argument and not
verification of the author's normalization or discrete controller.

## Conditional native replay

OEAL compiler generates the inverse Euler dq equations, Eq12 branch,
Eq17 controller and Eq18/20 observer update. The piecewise switching
injections are evaluated outside the arithmetic-only compiler with
explicit sign, exponent, threshold and boundary guards. Inputs are
numeric SI scalars with unit-"1" compiler contract, not a separately
validated dimensional model. Compare every voltage command and
observer Euler update with independent direct formulas; RK4 OEAL
native PMSM dq dynamics at fixed speed against independent exact
complex dq hold, 8 substeps per period. Motor speed held exactly at
the source 3000 rpm, no source outer speed PI or mechanical transient.
Use a conditional 0→6.6667 A q target corresponding to 0.5 Nm ideal
electromagnetic torque, step at 20 ms in a 100 ms test (not the original
four-second mechanical load trial). Assumed DC voltage command circle
200 V and current abort 30 A guard, not author hardware limits.
Observer zero initial estimates, same reported numeric gains interpreted
in continuous derivative equations and discretized by forward Euler;
no invented retuning or gain-normalization values. No PWM ripple
or FFT/THD generated. Compare two causal choices: same-period issued
voltage or one held period (prediction uses last applied held input,
measured current or nominal ESO disturbance, command uses current z2).
The exact source observer discretization, initialization, gain scale,
current-command measurement/filter epoch, inverter modulation limits and
speed-loop gains are unbound. Results cannot establish source performance.

30 independent cases (five methods × three ratios × two timing choices),
18,000 native holds / 144,000 substeps, all complete, no voltage saturation
or current abort. Exact independent dq hold max error 1.744e−10 A.
Only 2/30 satisfy the explicitly hypothetical .1 A tail-RMS threshold
(nominal DPCC both epochs). At nominal ratio, LNS2 same/held tail errors
1.6344/3.1698 A vs DPCC near zero. At ratio .3, LNS2 tail errors
5.0628/9.0696 A vs DPCC .80848/1.49925 A. Preserve those adverse cases:
this particular zero-initialized literal-gain short-horizon implementation
does not reproduce the paper's reported performance ordering in terms of
current error. The source's measured THD improvement is a different
metric; no comparison or attribution of author instability is claimed.
Original full-loop, source hardware and scientific acceptance remain false.

## Reproduce

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_yu_lns_dpcc \
  --pdf /authorized/article.pdf --output /local/fresh-result.json
OEAL_YU_LNS_PDF=/authorized/article.pdf PYTHONPATH=src:. \
  python -m unittest tests.test_frontier_yu_lns_dpcc
```

The exact PDF and compiler/source/native code are pinned. Output requires
fresh filename, real unlinked parent; same-directory exclusive staging,
file sync and atomic no-replace link with parent identity guard. Ordinary
write and competitor failure cannot overwrite a prior destination.
No adversarial-host or power-loss attestation. NumPy required for native
tests; exact-source check explicitly skipped without local PDF.
