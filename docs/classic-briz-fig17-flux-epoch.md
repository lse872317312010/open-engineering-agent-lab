# Briz Fig17 cancellation-port epoch, conditional dynamic extension

DOI 10.1109/28.845057. Author-uploaded indexed text §VII/Fig17
https://www.researchgate.net/publication/3170944_Analysis_and_design_of_current_regulators_using_complex_vectors
rechecked: approximate back-EMF cancellation uses a rotor flux estimate;
60 and 160Hz are initial synchronous frequencies, 200Hz tuned bandwidth.
Exact historical PDF SHA4a9eceec…aa10 not re-read this run. Prior authorized
Fig17 archive exact SHA474d921d…cf21, 3,872,298B; load only its hash-bound
README/results members, not its old reproduction code or traces.
Prior 40-branch RL proxy comparisons all miss the source visible-window
minimum. Preserve their original source-display intervals and caveats.
No rerun of Fig20/21 or old Fig17 cases.

Reuse corrected-dimension Eq10–11 perturbation model verified in prior
Fig21. Table II Rs'=.82Ω, Lσ=.0055H, Lm=.148H, Lr=.15H, Rr=.36Ω;
τr=.41667s. Exact fixed synchronous60/160Hz and zero slip taken only as
a conditional hypothesis; actual mechanical speed and rotor slip during
the original step, initial field flux, observer and clock unidentified.
All branches zero perturbation i and rotor flux, q request−25A at .010s,
0.1s total, 100µs synchronous-frame PI held old state, source waveform
amplitude/timebase conditional, no fitted parameter or source controller.

Let β=(Lm/Lr)(Rr/Lr−jωr). Then
Lσ i'=u−(Rs'+jωe Lσ)i+βλ,
λ'=(Lm/Lr)Rr i−(Rr/Lr+j(ωe−ωr))λ.
Compare three cases with identical PI reference/update epochs:
continuous cancellation oracle subtracts βλ(t);
sampled oracle subtracts βλ[k] throughout tick k (age0–Ts);
stale oracle subtracts βλ[k−1] throughout tick k (ageTs–2Ts),
initialized with zero perturbation history. These use ideal native flux
knowledge, not an estimator. Only cancellation-port age changes.
No PI delay, no extra slip sweeps or end-to-end observer modeling.
Same-state sign check: correct compensation cancels βλ, stale leaves
β(λ−λold), wrong sign doubles βλ. Wrong-sign checked algebraically only.

Four source settings (two controllers × two frequencies), three branches,
all tested with 4/8 integration subdivisions while keeping 100µs command
clock fixed (144,000 native RK4 steps). Independent 2×2 complex
eigen-based exact held-input state transition with its own evolved PI/flux.
Current parity ≤2.0e−9A at fine grid, refinement ≤3.0e−8A.
Only sampled residual voltage and total hypothetical voltage oracle peaks
reported; no PWM/bus/current/saturation/mechanical acceptance. Minima
over .01–.05s compared against preserved archived visible black ink
(not a source trajectory, source pixel support is nonunique).

At 60Hz classic, stale cancellation changes q vs instantaneous oracle by
at most .020215A, at 60Hz complex .037821A; 160Hz classic .093245A,
160Hz complex .103514A. Max stale cancellation residual <1.816V.
All twelve minima remain outside archived two-pixel display margins, so
this one-clock-age mechanism cannot explain the prior mismatch for these
declared cases. Not a bound for arbitrary unknown actual observer timing,
parameter error, speed variation, slip, actuator or source firmware.
Original Figure17 numeric/independent hardware gates unchanged.

Run operator-controlled stdout only (no source or raw trace emitted):

PYTHONPATH=src:. python -m benchmarks.classic_briz_fig17_flux_epoch --archive /absolute/private/previous.zip
