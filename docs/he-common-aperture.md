# He shared sampling epoch nuisance parameter: conditional ZOH diagnostic

Existing DOI [10.3390/s26031072](https://www.mdpi.com/1424-8220/26/3/1072),
He et al., Sensors 26(3), 1072, CC BY 4.0. Official indexed text
Sec. 2.2 describes midpoint sampling, stacking the two equations with
d-axis injection for better rank; the source assumes compensated
control delay. Figure 10 also samples three-phase current, DC-link
voltage, rotor electrical position and speed. No numerical common ADC
aperture offset is given. Previous verified VOR PDF 3,526,564 bytes
SHA f0116f04b08066bb0f9ff0f844ec847cb3f33cb7b68a8c79c46ee2d2f843591e
is not locally available and **not reverified in this run** (publisher
binary request rejected). Do not interpret the prior digest as a new
source receipt. Existing literal Eq.5/6–7 discrepancies stay unresolved.

This is source-indexed conditional sensitivity, not a new replication
of the prior 4800 holds, FFRLS, inverter nonlinearity or author timing.
Use the exact existing corrected isotropic stationary-held-voltage ZOH,
native OEAL physical dq derivative and segmented RK4. Table4 nominal
R=.64 ohm, L=.0055 H, psi=.142 Wb, p=4, 4kHz PWM, ideal 3 Nm q-axis
reference; d injection amplitudes 0 or .5A, 10Hz conditional carryover
from the distinct Sec4.1 2000rpm/4Nm setting. No physical inverter bus or
measured voltage. Precomputed inverse nominal ZOH command is an oracle,
not causal feedback: the old/new voltage is applied only after its known
absolute PWM boundary. Four eight-period bursts at injection times
0, .025, .05, .075s reset to the nominal target at each origin, with an
initial native offset segment. 600 actual new native segments total,
including 24 initial offset segments (576 observation segments); no
continuous history between bursts.

Shared unknown positive sample offset d=delta/H, H=125us. Conditional
true d=.125 (15.625us), not inferred from the publication. Synchronous
dq observations use their actual rotor angle, while absolute stationary
voltage holds/rotor phase versus time are fixed independently. No
separate angle-based timestamp measurement is used as a residual; such
information could help identify actual timing independently. Each
sample is observed at t+delta, t+H+delta, t+T+delta. The first half
remains inside the old stationary voltage hold; the second uses
H-delta old then delta new, full interval T-delta old then delta new.
Negative offsets, different channel apertures, sample integration
aperture, jitter and unknown PWM epochs are unmodeled. Compare
the same measured start state with fixed voltage, known time versus
a single common timing nuisance parameter. No feed-forward current
or parameter trajectory replay. No hardware timing conclusions.

For the complex endpoint prediction X, use analytic chained derivatives
with respect to [log R,log L,log psi,d] (all dimensionless coordinates).
The time-shift column is H*(f_end-Phi*f_start), where the internal
PWM edge remains fixed, plus no encoder residual. Cross-check with
central finite differences and actual native segment integration.
The full and dual regressors have different row counts; columns are
not whitened and adjacent observations share sample noise in practice.
Conditioning depends on parameter units, sensitivity scale, known
clock, chosen trajectory and row weighting; SVD numerical ranks at
1e-8 and sensitivity at 1e-6 relative thresholds are **local**, not
global structural or practical identifiability or convergence proofs.

With zero injection the full-only known-time and shared offset rank2
persist. Dual known-time rank3 and shared offset rank4 in this finite
conditional example, but joint kappa 939548/72539/12290 for
500/1500/3000rpm, versus known-time 80711/41757/5020.
Injected dual rank4 and kappa 132.22/395.33/792.22; full-only joint
kappa 7935/7218/8670. Pretending the true offset is zero yields injected
dual local residual RMS .002397/.020587/.081497A. A minimum-norm local
tangent log-parameter shift, constructed from the timing column,
shows possible aliasing between timing and motor parameters, not a
fitted estimate or deployment setting. Nonlinear check at zero timing
only for full-rank known-time cases and max absolute log shift <=.2
(engineering guard, not source limit). All three zero-injection dual
and 3000rpm injected dual shifts are rejected; retain their oversized
tangent values and the uncorrected residual. No clipping. Report
local mismatch, not original numerical acceptance or independent
hardware evidence.

    PYTHONPATH=src:. python -m benchmarks.he_common_aperture --output /absolute/private/result.json
    PYTHONPATH=src:. python -m benchmarks.he_common_aperture --output /absolute/private/result.json --verify-only

Exact dependency pins enforced, fresh output outside checkout,
atomic publication. No source files are needed or loaded by this
conditional entry point. Prior exact-source gates are not relaxed.
