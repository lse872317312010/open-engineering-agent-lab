# Ichikawa classic 3.3 IPM Fig8/9 effective parameter source gate

Exact authorized [institutional journal copy](https://nagoya.repo.nii.ac.jp/record/7900/files/doki.pdf),
DOI 10.1109/TIE.2006.870875, IEEE TIE 53(2) 363–372.
10-page PDF 274133 bytes SHA256 3663a8ca10c4205bcb190a5ce27801d8eaab63f96e0fc63b595a482e44ebd998.
Source-only license not assumed for redistribution; no raw source PDF,
image or line trace exported. Printed 369/370, Figures8/9 are original
IPMSM no-load/rated load (1.8 Nm), reference500rpm. Source Table II:
2 pole pairs, 130V DC link, 5A rated (RMS/peak convention not explicit),
200µs sampling. Source method uses voltage references transformed into
estimated rotating frame, not independent terminal voltage records.
Specific back-EMF constant convention not reconstructed.

Separate earlier SPM Fig6/7/10 and IPM Fig11 LPF clock/amplitude checks.
Use existing source aperture helper without modifying it, exact 3px/PDF point
grayscale p7/p8, narrow visually isolated Ld/Lq/R plateaus with axis calibrations.
Threshold100 and minimum column support80%, primary ±2 and wider ±4 pixel
independent trace/axis guard; graphical uncertainty not statistical CI.
Display medians no-load R=.26408Ω, Ld6.33803mH, Lq18.38028mH; rated R1.08042Ω,
Ld5.66434mH, Lq14.37063mH. Wider R difference +.44787..1.21641Ω and Lq
−7.79991..−.22013mH nonoverlap; Ld intervals overlap. Consistent with
source approximate .3→1.1Ω,18→14mH narrative, but identified model values
may differ from actual motor. Author explicitly notes this limitation.

Existing generated Euler Eq24/25 invariant converter with two displayed
parameter centers under four coherent matrix rotations, recovery error
<7.8e−15. This arithmetic uses known constructed model matrices, not
recovery of original source data. The new constructive identifiability
negative: take the rated Ld/Lq as conditional map and compare effective
R1.08042Ω with physical R.26408Ω plus an unobserved current-proportional
voltage loss of ΔR=.816335Ω continuously at the actual plant terminal.
Given same held voltage reference, the electrical differential equations
are identical because v_terminal−Rphysical*i=v_reference−Reffective*i.
The unobserved term is an existence witness, not assertion of actual VSI,
magnetic saturation, thermal resistance or other mechanism.

Use existing OEAL PMSM RHS and RK4, fixed mechanical500rpm, p=2, and
explicit synthetic psi=.05Wb (not inferred from ambiguous source K_E),
two current states initialized [-1,3] A, synthetic bounded dq references
around this operating point. Three complete 600×200µs branches, four RK4
substeps/tick; omitted-drop counterexample stops at first 5A current-vector
norm sample after70 ticks. This numerical guard is conservative against
ambiguous source 5A rating, not physical protection threshold. First
exceedance5.00332A retained. Total1970 periods / 7880 native substeps.
Max actual reference/sample terminal voltage10.005V, completed peak current
≤3.341A. No guarantee between ticks. Exact held affine matrix flow of
effective model independently matches native ≤1.29e−11A. Instantaneous
unobserved drop branch agrees ≤8.01e−16A; imposing drop only from old
sample changes trajectory by .002276A; omitting drop altogether causes
2.70915A discrepancy by guard stop, and is not silently continued.
No author RLS, PWM, voltage tracking, actual observer or independent
physical model reconstructed. This demonstrates effective resistance
identification ambiguity without terminal-voltage measurements; not
a general inability to identify motor parameters under richer data.

```sh
PYTHONPATH=src:. python -m benchmarks.classic_ichikawa_ipm_fig89 --source-pdf /authorized/paper.pdf --out /fresh/result.json
OEAL_ICHIKAWA_PDF=/authorized/paper.pdf PYTHONPATH=src:. python -m unittest discover -s tests -p test_classic_ichikawa_ipm_fig89.py
```

Source display needs optional PyMuPDF; actual reviewed display-center
native/math tests run without SciPy. No network, full scientific or
hardware acceptance.
