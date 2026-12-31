# Fang Table 2: numerical norm and held native FRF comparison

Fixed24 DOI 10.3390/en17112649, exact lawful CC BY 4.0 publisher
PDF 7,655,586 bytes, SHA256
99947b7365d43dd235a6b51851acd031b167ff2a7843716eeda329625149ebaf.
Source §3.2 Eqs.11–14 and §4.2 Table 2. Source reports P1/P2/P3
H∞ 2.2257/2.1986/3.518 and max pole radius .9235/.9913/.9712
under simultaneous twice inductance, tenfold resistance, twice flux
parameter errors. Eq14 itself has no R or flux entry. Source §5.1
R=1.6Ω, L=9mH, ψ=.006Wb and PWM update 10kHz. Actual Table2 electrical
speed, ratio orientation in the reported sweep, computation/actuation
angle mapping, and actual DC link are not reported. No fit to Table2 or
reuse of historical Fig11-derived speed proxy. The previous Fig9–13
step evidence is untouched.

Exact Eq14 alpha_m/alpha_c = Lc/Lm, ratio2 or reciprocal .5 to preserve
ambiguity. Three declared electrical speeds 0/500/1000 rad/s: 500 is a
historical engineering fixture, not established source rated speed.
Use all three published gain pairs without changing their units or values.
Compute literal transfer polynomial roots and independent Eq11–13
ideal Euler state-space characteristic and complex frequency response.
Across the signed unit circle (not just positive frequencies) refine
8193 samples with five local subdivisions. Separately enumerate numerical
unit-circle stationary roots of the squared rational magnitude using
conjugated reversed polynomials; independent peak candidate agreement
max9.69e−14. This is a numerical extrema check, not a formal H∞ proof,
and no unstable rational frequency maximum is called a stable H∞ norm.
Positive-frequency peak retained separately. Complex rotating d+jq
phasor gain is not solely a q-axis sinusoid transfer.

Physical comparison replaces Euler current update by actual stationary
voltage hold issued one tick earlier at previous rotor angle, including
R and PM back EMF. Two motor branches: source nominal R/ψ, or physical
R×10 and ψ×2 as separate deliberately conditional stress (not an identified
author parameter-error convention). Controller Lc/Lm remains declared.
Source model-free ESO has no explicit R/ψ input. Actual OEAL compiler
runs source Eq12–13, native RK4 integrates the fixed-speed electrical
plant; no mechanical or switching solver. The reference uses an independent
analytic complex stationary ZOH state transition. Begin with analytical DC
equilibrium plus exact rotating-tone response at amplitude .01A,
so this is a finite coherent steady-state response comparison, not startup
or transient settling. Record actual 256 periods, eight RK4 substeps per
period. Use nearest coherent bins to literal and physical maximum (may
coincide), plus 625Hz fixed tone. No peak-fit, gain retuning or source
frequency selection from author outcomes. Conditional 100V bus,
dummy pole-pair/inertia irrelevant in fixed electric-speed projection;
reject bus violation before applying the hold, no invented clipping model.
Trace SHA covers all input/state/held/output rows in canonical complex
little-endian form, no raw public trace.

18 distinct literal cases, each cross with two physical motor branches
36 cases; 102 distinct coherent tone runs all complete, 26,112 native
holds/208,896 RK4 steps. Max native current discrepancy 7.982e−10A,
complex gain discrepancy3.288e−8. No nominal Table2 literal full-circle
peak or radius rounds to its reported precision in the 18 source comparison
conditions (0/18 each), including the reciprocal ratio. This is unresolved
source condition/definition, not an author error. Independent Euler transfer
max5.184e−13, characteristic coefficient separate. P1 full-circle sampled
peak 2.8022–5.7097, radius .96159–.99149; P2 1.1628–4.4457,
.96889–.99345; P3 1.2529–3.0239, .96715–.98306.
Physical stress, positive half-circle and native frequency results retained
individually, no cross-cohort "best" selection.

Separate negatives: wrong projection at load rather than prior issue
angle, P1 ratio .5 500rad/s 625Hz, completes 256 actual holds,
gain .495666 vs matched .500942, held voltage difference .159749V.
0.5V low-bus engineering guard rejects before first hold; out-of-source
ratio8 physical P1 at1000rad/s gives radius1.13865 and preflight rejects.
The latter falsifies arbitrary-ratio stability, not source rated behavior.
Author raw source FRF, gain calculation procedure, exact speed and
independent hardware remain unknown. No formal scientific acceptance.

```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.fang_table2_frf \
 /authorized/exact.pdf --out /private/fresh.json
# same with --verify-only checks byte-identical exact existing aggregate
OEAL_FANG_FRF_PDF=/authorized/exact.pdf PYTHONPATH=src:. \
 python -m unittest discover -s tests -p test_fang_table2_frf.py
```

Output exact aggregate SHA 52a6448de36cac55b65fd66e9331ccd7eb23741914a1b5b4bf19b32febdb52da.
No author PDF, raw source data, source images or native raw traces distributed.
