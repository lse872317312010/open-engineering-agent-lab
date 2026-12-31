# Sun VSINC: sample-frame transport vs actual phase-polarity transition

DOI 10.1109/TIE.2025.3552258, exact existing authorized PDF and prior
source-bound science runner/result pinned. This is an additive diagnostic
of the *conditional* prior inverter loss model; no author PWM/LPF timing
or measured switching voltage inferred. No raw traces, protected source
images, or full source acceptance. Reuse prior compiled Eq14/19/26/31/32
and native fixed-speed hold/spectrum; no duplicate baseline sweep.

For sample dq basis w and angles θ_s and θ_act, choose
w_transport = w exp(j(θ_s−θ_act)); its stationary vector equals
w exp(jθ_s) exactly. This transport preserves the sampled phase polarity
vector, **not** necessarily the true future phase polarity. It requires
only available sample/issued angle, not the future measured state.
After each accepted native interval, independently inspect phase-current
sign changes at next endpoint, compare sampled stationary, transported,
untransported and predicted-next vectors on the *same new trajectory*.
A perfect transport sign estimate can still be stale across a transition.
Actual-next basis is diagnostic only, never fed back. The old archived
geometry counters have a different trajectory; no inferred prior
transition counts or oracle hindsight controller.

Only two new branches 400rpm/10Nm, boundary angle, hypothetical physical
0.5V scalar, prior warmup 750+1500 sample window, 50Hz LPF/0.2 guard and
±2V cap conditional estimator, or scalar oracle0.5V with sampled basis
transport. Old scalar oracle is not actual cancellation. Same 100µs
control, 8 native RK4 substeps. Two noncoherent prefixes937/938 each
remain separate, metrics as prior. No mechanical loop; source load or
actual phase voltage unknown. Explicit guard on nonfinite accepted state.

Results: two complete 2250 holds each =4500 native holds/36000 substeps.
Stationary transport max numerical error≤1.26e−15, endpoint independent
reference≤7.15e−9A. VSINC50: 756 real phase-sign transitions (transport
mismatch756), 1494 frame-only mismatches in hypothetical untransported
vector; untransported total2250, predicted330 on *same new trajectory*.
Guard198, estimator clips351; dq RMS1.738907 A, THD2–20 31.699861%,
worse than old untransported VSINC50 1.435805 A/21.328943%.
Transported scalar oracle:432 real transitions,1818 rotation-only,
untransported2250, predicted233; dq RMS0.716127A, THD4.453781%
versus frozen sampled oracle .716831A/4.498064%. This small conditional
THD improvement leaves dq RMS worse than frozen ESO .302449A/6.592204%.
Both branches zero command cap/applied circle exceed; no 15A stop.
Transport solves stationary vector bookkeeping but does not repair the
conditional LPF scalar estimator or establish author algorithm behavior.

CLI stdout only aggregate JSON; operator directs it to a trusted local
file distinct from sources. Tests use exact source/prior/result pins.

```sh
PYTHONPATH=src:. python -m benchmarks.sun_vsinc_frame_transport \
 --pdf /authorized/source.pdf --previous /private/prior.json
OEAL_SUN_FRAME_PDF=/authorized/source.pdf OEAL_SUN_FRAME_PRIOR=/private/prior.json \
 OEAL_SUN_FRAME_RESULT=/private/frame-result.json PYTHONPATH=src:. \
 python -m unittest discover -s tests -p test_sun_vsinc_frame_transport.py -v
```

Transition counts refer to accepted simulated holds whose endpoint
phase-sign patterns differ. They are not measured switching events,
counts of individual phase changes, or all within-hold crossings.
