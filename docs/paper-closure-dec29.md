# Paper reproduction closure: source correction and classic pipeline

This is a scoped evidence index; not an acceptance of the complete papers. Fixed 24
and pre-2020 classic 36 cohorts remain distinct. An original source, generated
component, native plant/solver comparison, original numerical experiment, and
physical hardware result are separate gates. Prior artifacts and SHA identities
remain immutable.

## Fixed cohort: Lan et al., Eq. (11) source correction

DOI [10.3390/en18164306](https://doi.org/10.3390/en18164306). Publisher PDF
SHA-256 187b02d6bc51cc2673aee1e92a7e82674787e7cf6fde051478383c28b24a6cd1,
page 11, visually reviewed. The denominator in Eq. (11) is the product
`(1+x²)(1+epsilon²*x²)`. Earlier `benchmarks/round2_b.py` had explicitly
described its literal HTML interpretation as not visually PDF-confirmed. The
flattened HTML interpretation `1+epsilon²/x²` was a transcription mistake;
the printed equation agrees with the independently differentiated Eq. (10).
At x=100 and epsilon=0.94/1.08 the derivative is 1.4888451441597528e-5.
Thirty exact rational identity and finite-difference cases confirmed the
correct equation. This does not establish the measurement/filter details or
the paper's experimental accuracy. Retain the historical witness as a
record of the unconfirmed interpretation; do not rewrite its evidence hash.

## Classic paper pipeline

Source provenance checked individually. As of 2026-12-29, 16 exact PDFs and two
online full texts are available in private research storage; 18 originals remain
unavailable. Related sources are recorded separately. Source screening is a
per-paper gate, not a global barrier. The following are scoped reproducible
implementations; no full paper-level or hardware acceptance is claimed.

| Paper | Scope and independent witness | Remaining gate |
| --- | --- | --- |
| LuGre 1995 (10.1109/9.376053) | Table I, Eq. 1/3/4, Fig. 5/6: 45 scalar checks, 128 RHS comparisons; projected native mechanical load 25 s, two RK4 resolutions 814587 steps; independent Radau fine speed residual 1.662e-7 m/s. Generated normalized held-velocity component 3000 steps, peak force residual 2.84e-14 N. | Fig. 8/observer, original curve numerical criteria, measurement data. |
| Briz et al. 2000 (10.1109/28.845057) | Fig. 9, Table I conditional RL projection, generated complex PI, 48 cases with 0/1 added tick delay, 38400 total ticks in 2 RK4 resolutions; exact ZOH independent fine residual 8.709e-8 A. | Author PWM/measurement timing, true induction model and original experiments. |
| Wallscheid/Böcker (10.1109/TEC.2015.2473673) | Fig. 2 from Table I: four nodes, two boundaries; 16 fixed scheduling conditions, 9600 source 1-s Euler samples, direct edge energy balance and independent matrix exponential; RK4 residual 4.066e-7 K. | Exact reference coolant temperature, source loss LUT, partition coefficient scaling, original validation. Synthetic externally supplied losses, not author data. |
| Katz 2018 ([MIT](https://hdl.handle.net/1721.1/118671)) | Appendix C exact scalar RL and distinct old vs updated integrator timing. 48 cases 12000 native ticks, independent exact ZOH residual 3.01e-7 A; 3000 paired trajectories with equivalent linear new-state gains. | Actual PWM, clamp semantics and measured bandwidth, no deployed code defect claim. |

The current compiler deliberately does not implement arbitrary function calls,
mechanical dimensions or continuous solvers. Normalized states and explicitly
declared physical conversion factors plus deterministic feature adapters
were used for LuGre and the four-node thermal network. These are supported
discrete components, not a second general interpreter. The existing compiler
and historical source pins are unchanged. Thermal four-node geometry is not
silently substituted with the existing three-node joint thermal model.

The public repository must not contain downloaded paper PDFs, raw third-party
datasets or unreviewed author code. Only reviewed transcriptions, independent
implementations, scoped test fixtures and source identifiers belong here.

## Re-run the binding gate

The exact reviewed transcriptions and five specifications (Katz has two distinct
state orderings) are stored in `examples/paper/classic_*.md/json`. Use the
existing compiler and source manifest, either through the paper CLI or:

```bash
python -m benchmarks.classic_paper_components outputs/classic-paper-check
python -m unittest discover -s tests -p test_classic_paper_components.py
```

The bounded check verifies the source-anchored discrete components and negative
adapter inputs; the output directory must not exist. It does not rerun the
longer independent plant experiments indexed above. The native traces and
independent reference experiments are retained separately. No new solver,
external dependencies, imported originals or CI workflow are introduced.
