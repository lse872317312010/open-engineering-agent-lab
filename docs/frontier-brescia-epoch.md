# Brescia et al.: reference epoch and identification conditioning (scoped)

[Nonintrusive Parameter Identification of IoT-Embedded Isotropic PMSM Drives](https://nottingham-repository.worktribe.com/output/22726607/nonintrusive-parameter-identification-of-iot-embedded-isotropic-pmsm-drives),
Elia Brescia, Paolo Roberto Massenio, Mauro Di Nardo, Giuseppe Leonardo Cascella,
Chris Gerada, Francesco Cupertino. IEEE JESTPE 11(5), 5195–5207 (Oct 2023);
published July 5, DOI 10.1109/JESTPE.2023.3292526, CC BY 4.0.
Exact institutional indexed [IEEE-version PDF text](https://nottingham-repository.worktribe.com/OutputFile/43097959),
also [Bari repository](https://iris.poliba.it/handle/11589/255520).
**Original PDF bytes unavailable:** normal direct public requests to both repositories
returned HTTP 403, and the Nottingham cloud browser could not observe past its security
verification; no bypass. This candidate pins the mathematical typed transcription, not
the original binary or graphic. No source raw logs, waveform digitization, or original
experiment replay is claimed.

Run:
```sh
PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 python -m benchmarks.frontier_brescia_epoch
PYTHONPATH=src:. python -m unittest discover -s tests -p test_frontier_brescia_epoch.py
```

## Source-bound component and negative control

Eq3 rotates the **previous issued dq reference** by negative effective angle
1.5 times the base-period electrical angle increment (Eq4). It is a corrected reference
rather than physical applied terminal voltage. Eq5a models the stationary d-axis at
id≈0; Eq7 drops the mean of the periodically varying Dd term; Eq8 fits its coefficient.
The source refers to [5] for Ddq: the usual amplitude-invariant three-phase current-sign
projection is an explicit diagnostic interpretation, compared against an independent
direct trigonometric calculation. Eq3 previous-state and Eq7 mean-input expressions use
OEAL's existing unit-aware compiler. Source rotation 13.5 electrical degrees at 30 krpm
mechanical, pole pairs=2, Ts=25 μs.

**Fig4 reading only:** source Fig4(b,c), at 30 krpm, describes iq≈−14 A and raw
d/q ranges around 70–80/160–170 V. A rounded illustrative token 70 V,165 V,−14 A yields
L=0.795775 mH without rotation, 0.940492 at half-period, 1.211674 at source 1.5 periods,
0.335901 reversed, 1.560615 double. The rough declared input box using iq −14.5 to −13.5 A
produces 1.157–1.385 mH for source rotation. These are conditional arithmetic ranges,
not measured confidence intervals. Table I nominal L=1.25 mH is comparative context.

A synthetic 2,048-origin phase scan uses the paper's simulation Vdead=−0.35 V.
At 30 krpm, 200 sampled base periods cover five electrical turns but only 20
distortion phases; scanned max mean voltage bias 11.6666 mV. 197 samples give
13.7489 mV. Hypothetical rated 80 krpm 150 samples have five distinct phases
and 46.6666 mV. These are finite scanned extrema, not global analytical bounds.
Synthetic coherent and noncoherent windows show sequential Eq7/8 bias and joint
fit recovery; decimating to every twentieth base period at 30 krpm (without
pretending the capture clock equals the base clock) yields one distortion phase
and rank 1, so Vdead is not identifiable. The unguarded Eq8 apparent value is
diagnostic only. Low current raises relative bias, zero current rejects.

## OEAL ideal native diagnostic

Table I Rdc0=.67 Ω, nominal L=1.25 mH, PM flux at 20°C 26.82 mWb,
2 pole pairs, 540 V link, 25 μs base period. The paper's actual AC resistance
and temperature parameter lookup are not recoverable from indexed text.
Use nominal 20°C resistance and flux as fixed **synthetic** parameters
at 30 krpm, iq=−14 A scenario, no mechanical dynamics. Placeholder inertia is
irrelevant. The ideal reconstructed stationary voltage hold is centered at
the measurement index, with a synthetic known sign-projection drop added to
the corrected reference to produce model terminal input. Explicit reference
indices/angles and actual measured theoretical midpoint dq current appear in
200 synthetic trace rows, not author samples. Native fixed-speed OEAL PMSM
projection uses 1,600 RK4 substeps; independent closed form isotropic stationary
hold agrees to 2.14e−9 A max. Maximum |id| .0611 A, iq departure .0507 A; this
checks the imperfect steady-state assumption, not a full closed loop.
Eq3 compiler error 2.85e−14 V, Eq7 error 0 H. Correct epoch joint estimates
1.252465 mH, −.352916 V; wrong sample index yields almost the same L but
−.088114 V, showing mean inductance alone cannot diagnose epochs. No rotation
.795890 mH, reversed .295334 mH, double 1.639829 mH for this distinct
native synthetic stream. Treating already effective terminal voltage as raw
reference and rotating again changes both L and Vdead. No rank-only output is
accepted for hardware/model admission.

## Two-OC rank and sign diagnostic

Eq5b/11a–b/12 imply positive speed*flux; the indexed Eq9 matrix displays minus
speed, but original glyph unavailable, so record alternate literal-minus
diagnostic without setting an author-error conclusion. Two distinct IDs
with proportional excitation (30krpm/−14A and 15krpm/−7A) are rank 1.
Well-conditioned synthetic 30krpm/−14 vs −7 yields R=.67Ω, flux=.02682Wb; the
literal minus-speed branch reverses flux sign. Near-collinear 15krpm/−7.001
A and +0.1 V offset is rank 2 but normalized condition 35,001 and negative
R/flux; output retained as nonphysical, not adopted. Neither branch proves
paper-specific parameter accuracy.

The source Section V-A 0.51% mean inductance error is **simulation**, not
experimental. Source Section VI uses experimental reference characterization
(20 steady-states, 55 extracted OCs), unavailable raw original logs. Exact
PDF, source Ddq referenced convention details, temperature/AC lookup, raw
reference epoch and physical terminal waveforms remain necessary for further
publication-level or hardware acceptance. No scientific acceptance asserted.
