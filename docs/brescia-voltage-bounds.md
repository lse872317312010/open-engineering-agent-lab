# Brescia two-OC voltage-only bound (conditional source-indexed evidence)

Target DOI 10.1109/JESTPE.2023.3292526, IEEE JESTPE 2023 11(5)5195–5207,
CC BY 4.0 according to the institutional publication record. The exact
[Nottingham indexed journal p.5199](https://nottingham-repository.worktribe.com/OutputFile/43097959#page=5)
provides Eq15/16's separate parameter-mismatch and voltage-error terms;
[p.5200](https://nottingham-repository.worktribe.com/OutputFile/43097959#page=6)
specifies Eq29 ratio/relative error rejection and Table I nominal constants;
[p.5201](https://nottingham-repository.worktribe.com/OutputFile/43097959#page=7)
gives the actual source tuning .5 V, .9, 1.1, .25, and source temperature
and frequency model assumptions. The [p.5202](https://nottingham-repository.worktribe.com/OutputFile/43097959#page=8)
source describes degradation when voltage error is omitted.
This is a newly reviewed numerical/indexed-source gate, not newly acquired
original PDF bytes. Direct institutional requests previously failed; no
PDF download workaround, original images, source raw measurements, or code.
The current index remains available; exact authorized Library PDF search
gave no match. Previous 200 native periods/phase windows are not rerun.

With conditional same-model 20°C R=.67Ω, psi=.02682Wb, two pole pairs,
q corrected current negative, terminal-equivalent q voltage v=iR+w psi,
let r=i_a*w_b/(i_b*w_a) as the determinant ratio. The indexed Eq16
voltage-error contribution for R is (e_b−e_a*w_b/w_a)/(i_b*(1−r)).
For independent rectangular errors ±.5 V, its maximum absolute value is
.5*(1+abs(w_b/w_a))/abs(i_b*(1−r)). Flux's bound independently follows
by determinant expansion .5*(abs(i_a)+abs(i_b))/abs(i_a*w_b−i_b*w_a).
No assumption of Gaussian noise. Evaluate exactly all four box corners
using a separate linear solve. The .67Ω fixed value is a **nominal DC
room-temperature number substituted as constant corrected AC R**,
not the author's actual frequency/temperature-dependent resistance.
Actual lookup and measurement values are absent. Full Eq29 includes
mismatch majorant and estimated relative R threshold, not this simplified
component. Conditional threshold .25*.67=.1675Ω uses known nominal R;
the indexed Eq29's estimate/rough-value distinction is not resolved.

Predeclared synthetic operating point grid: 6/15/30 krpm × −3.5/−7/−14A,
all 72 ordered distinct pairs. Source has 55 actual OCs, not these nine.
68 full-rank, 4 exactly proportional; 68 ratio guard pass, but only 42
meet strict voltage-only relative R threshold. Omitting voltage uncertainty
would falsely admit 26 more relative to this **conditional** threshold.
Rank alone is not a certificate. For ratio exactly .9/1.1, strict
source inequality rejects; .899/1.101 pass ratio only, fail voltage bound.
At ratio1 no solution admitted. Same-model voltage error box corners
agree with Eq16 and independent solve; no actual source voltage waveform.

A separate added uncertainty stress holds main OC fixed and changes only
auxiliary R by ±10% of .67Ω and psi by ±.5mWb. These are synthetic values,
NOT source thermal/AC lookup or reported uncertainty. All four auxiliary
mismatch corners are checked. Voltage and mismatch independent box extrema
may combine, so the added worst bound is the sum of two maxima. Among 42
voltage-only admissions, 36 exceed the threshold under added stress:
not a sufficient actual author pair acceptance test.

Per main OC, the displayed selection minimizes the voltage-only bound
over ratio+threshold-admitted grid candidates; not original author optimizer
or full Eq29. Near-equal minima at 1e-14Ω arithmetic tolerance are retained;
the first listed tie is a deterministic display convention, not source choice.
No new native run, source-author algorithm acceptance, original figure
numerical match, or hardware claim.

```sh
PYTHONPATH=src:. python -m benchmarks.brescia_voltage_bounds --output /private/fresh.json
# same arguments plus --verify-only validates exact existing bytes
PYTHONPATH=src:. python -m unittest discover -s tests -p test_brescia_voltage_bounds.py
```
